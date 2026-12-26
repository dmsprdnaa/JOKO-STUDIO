#!/usr/bin/env python3
"""
Slice, clean seams, normalize scales, and calibrate pivots for all 10 new
full-body modular reference sheets in GAME 2/assets/reference/ into
GAME 2/assets/sprites/player/parts/.

Also generates GAME 2/assets/sprites/player/modular_full_audit.png (4x nearest)
with magenta (+) hinge pivots and green (+) limb tip markers.
"""

from collections import deque
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
REF_DIR = ROOT / "assets" / "reference"
PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts"
AUDIT_PATH = ROOT / "assets" / "sprites" / "player" / "modular_full_audit.png"
META_PATH = PARTS_DIR / "parts_meta.json"

MODULAR_PIXEL_SIZE = 0.017
CHARCOAL_DARK = (0x26, 0x28, 0x2B, 255)
CHARCOAL_FAR = (0x1D, 0x1F, 0x21, 255)

# Uniform nearest-neighbor downscale factors calibrated so every sheet fits
# seamlessly with existing torso_sheet.png (29x34, waist ~22-25 px) & head_sheet.png (32x32)
# at identical world pixel size MODULAR_PIXEL_SIZE = 0.017 (zero mixels in 3D).
SCALES = {
    "upper_arm_full": 0.0255,
    "forearm_slim": 0.0255,
    "pelvis_base": 0.0475,
    "thigh_single": 0.0270,
    "shin_only": 0.0270,
    "boot_only": 0.0240,
    "shin_boot_clean": 0.0345,
    "neck_base": 0.0305,
    "legs_walk_S": 0.0555,
    "legs_walk_N": 0.0525,
}


def ensure_gdignore() -> None:
    gd = REF_DIR / ".gdignore"
    if not gd.exists():
        gd.write_text("", encoding="utf-8")


def extract_clean_rgba(path: Path, clear_inner_white: bool = False) -> np.ndarray:
    """Load JPEG, flood-fill outer white background -> alpha 0, strip 1px JPEG halo."""
    arr = np.array(Image.open(path).convert("RGBA"))
    h, w, _ = arr.shape
    bg = np.zeros((h, w), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    def is_bg(y: int, x: int) -> bool:
        r, g, b = int(arr[y, x, 0]), int(arr[y, x, 1]), int(arr[y, x, 2])
        return r > 224 and g > 224 and b > 224 and max(abs(r - g), abs(g - b), abs(r - b)) < 24

    for x in range(w):
        if is_bg(0, x):
            bg[0, x] = True
            q.append((0, x))
        if is_bg(h - 1, x) and not bg[h - 1, x]:
            bg[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg(y, 0) and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if is_bg(y, w - 1) and not bg[y, w - 1]:
            bg[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < h and 0 <= nx < w and not bg[ny, nx] and is_bg(ny, nx):
                bg[ny, nx] = True
                q.append((ny, nx))

    arr[bg, 3] = 0

    # Strip 1-2px bright JPEG anti-alias halo directly adjacent to transparent bg
    for _pass in range(2):
        alpha = arr[:, :, 3] > 0
        adj_bg = np.zeros((h, w), dtype=bool)
        adj_bg[1:, :] |= ~alpha[:-1, :]
        adj_bg[:-1, :] |= ~alpha[1:, :]
        adj_bg[:, 1:] |= ~alpha[:, :-1]
        adj_bg[:, :-1] |= ~alpha[:, 1:]
        r = arr[:, :, 0].astype(int)
        g = arr[:, :, 1].astype(int)
        b = arr[:, :, 2].astype(int)
        neutral = (np.maximum(np.maximum(np.abs(r - g), np.abs(g - b)), np.abs(r - b)) < 26)
        halo = alpha & adj_bg & (r > 180) & (g > 180) & (b > 180) & neutral
        arr[halo, 3] = 0

    if clear_inner_white:
        # Remove pure white enclosed gap between legs (neutral >=218) without touching colored art
        alpha = arr[:, :, 3] > 0
        r = arr[:, :, 0].astype(int)
        g = arr[:, :, 1].astype(int)
        b = arr[:, :, 2].astype(int)
        neutral = (np.maximum(np.maximum(np.abs(r - g), np.abs(g - b)), np.abs(r - b)) < 20)
        inner = alpha & (r >= 218) & (g >= 218) & (b >= 218) & neutral
        arr[inner, 3] = 0

    arr[arr[:, :, 3] < 128] = [0, 0, 0, 0]
    arr[arr[:, :, 3] >= 128, 3] = 255
    return arr


def find_col_patches(arr: np.ndarray, expected: int) -> list[np.ndarray]:
    """Find horizontal item spans and return tightly cropped patches."""
    fg = arr[:, :, 3] > 0
    cols = fg.any(axis=0)
    spans = []
    in_s, st = False, 0
    for x in range(arr.shape[1]):
        if cols[x] and not in_s:
            in_s, st = True, x
        elif not cols[x] and in_s:
            if x - st > 20:
                spans.append((st, x))
            in_s = False
    if in_s and arr.shape[1] - st > 20:
        spans.append((st, arr.shape[1]))
    assert len(spans) == expected, f"Expected {expected} columns, got {len(spans)}: {spans}"

    patches = []
    for x0, x1 in spans:
        sub_fg = fg[:, x0:x1]
        ys = np.where(sub_fg.any(axis=1))[0]
        y0, y1 = int(ys[0]), int(ys[-1]) + 1
        patches.append(arr[y0:y1, x0:x1].copy())
    return patches


def scale_patch_nearest(patch: np.ndarray, scale: float) -> np.ndarray:
    h, w = patch.shape[:2]
    tw = max(1, int(round(w * scale)))
    th = max(1, int(round(h * scale)))
    im = Image.fromarray(patch, "RGBA").resize((tw, th), Image.Resampling.NEAREST)
    arr = np.array(im)
    arr[arr[:, :, 3] < 128] = [0, 0, 0, 0]
    arr[arr[:, :, 3] >= 128, 3] = 255
    return arr


def trim_outer_transparent(patch: np.ndarray) -> np.ndarray:
    fg = patch[:, :, 3] > 0
    if not fg.any():
        return patch
    ys = np.where(fg.any(axis=1))[0]
    xs = np.where(fg.any(axis=0))[0]
    return patch[ys[0]:ys[-1] + 1, xs[0]:xs[-1] + 1].copy()


def is_dark_outline(px: np.ndarray, thresh: int = 58) -> bool:
    return int(px[3]) > 128 and int(max(px[:3])) < thresh


def recolor_horiz_edge_outline(
    patch: np.ndarray,
    rows_top: int = 0,
    rows_bot: int = 0,
    fill_col: tuple[int, int, int, int] | None = CHARCOAL_DARK,
    delete_instead: bool = False,
    thresh: int = 58,
) -> np.ndarray:
    """Recolor/remove 1px dark horizontal edge outlines while preserving left/right side outlines."""
    out = patch.copy()
    h, w = out.shape[:2]

    def process_row(y: int) -> None:
        if y < 0 or y >= h:
            return
        xs = [x for x in range(w) if out[y, x, 3] > 128]
        if len(xs) < 3:
            return
        # Preserve leftmost & rightmost silhouette pixels unless deleting entire dark rim
        target_xs = xs if delete_instead else xs[1:-1]
        for x in target_xs:
            if is_dark_outline(out[y, x], thresh):
                if delete_instead:
                    # Only clear top/bottom dark border if adjacent to empty air vertically
                    if y == 0 or y == h - 1 or out[y - 1, x, 3] == 0 or out[y + 1, x, 3] == 0:
                        out[y, x] = [0, 0, 0, 0]
                elif fill_col is not None:
                    out[y, x] = fill_col

    for ry in range(rows_top):
        process_row(ry)
    for ry in range(h - rows_bot, h):
        process_row(ry)
    return out


def strip_cap_skin_outline(patch: np.ndarray, top_rows: int = 0, bot_rows: int = 0) -> np.ndarray:
    """Replace 1px dark horizontal border on skin seam edges with nearest interior skin pixel."""
    out = patch.copy()
    h, w = out.shape[:2]

    def fill_from_interior(y: int, dy: int) -> None:
        xs = [x for x in range(w) if out[y, x, 3] > 128]
        if len(xs) < 3:
            return
        for x in xs[1:-1]:
            if is_dark_outline(out[y, x], 66):
                ny = y + dy
                if 0 <= ny < h and out[ny, x, 3] > 128 and not is_dark_outline(out[ny, x], 66):
                    out[y, x] = out[ny, x]
                else:
                    out[y, x] = [0xEB, 0xB4, 0x82, 255]

    for ry in range(top_rows):
        fill_from_interior(ry, 1)
    for ry in range(h - 1, h - 1 - bot_rows, -1):
        fill_from_interior(ry, -1)
    return out


def make_far_sheet(sheet: np.ndarray, far_cols: list[int] = [1, 2, 3], mult: float = 0.76) -> np.ndarray:
    out = sheet.copy()
    cell_w = out.shape[1] // 5
    for c in far_cols:
        sub = out[:, c * cell_w:(c + 1) * cell_w]
        mask = sub[:, :, 3] > 0
        for ch in range(3):
            vals = sub[:, :, ch].astype(float)
            vals[mask] = np.clip(np.round(vals[mask] * mult), 0, 255)
            sub[:, :, ch] = vals.astype(np.uint8)
    return out


def place_in_sheet(
    patches: list[np.ndarray],
    cell_w: int,
    cell_h: int,
    align_mode: str = "top",
    anchor_offsets_x: list[int] | None = None,
    pivot_y: int = 0,
) -> np.ndarray:
    """Pack patches into Nx1 sprite sheet with exact anchor alignment."""
    n = len(patches)
    sheet = np.zeros((cell_h, cell_w * n, 4), dtype=np.uint8)
    for i, p in enumerate(patches):
        ph, pw = p.shape[:2]
        assert pw <= cell_w and ph <= cell_h, f"Patch {pw}x{ph} exceeds cell {cell_w}x{cell_h} at col {i}"
        cx = cell_w // 2
        if anchor_offsets_x is not None:
            dx = cx - anchor_offsets_x[i]
        else:
            dx = (cell_w - pw) // 2
        if align_mode == "top":
            dy = pivot_y
        elif align_mode == "bottom":
            dy = cell_h - 1 - ph
        else:
            dy = (cell_h - ph) // 2
        dx = max(0, min(cell_w - pw, dx))
        dy = max(0, min(cell_h - ph, dy))
        sheet[dy:dy + ph, i * cell_w + dx:i * cell_w + dx + pw] = p
    return sheet


def godot_offset(cell_w: int, cell_h: int, piv_x: float, piv_y: float) -> list[float]:
    # In Godot Sprite3D, +offset.y moves sprite UP; image row 0 is top.
    return [round((cell_w * 0.5) - piv_x, 2), round(piv_y - (cell_h * 0.5), 2)]


def main() -> None:
    ensure_gdignore()
    PARTS_DIR.mkdir(parents=True, exist_ok=True)
    meta = json.loads(META_PATH.read_text(encoding="utf-8")) if META_PATH.exists() else {}

    audit_rows = []

    # 1. UPPER ARM FULL (5x1): sleeve + full bicep down to rounded elbow
    ua_raw = extract_clean_rgba(REF_DIR / "upper_arm_full.jpeg")
    ua_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["upper_arm_full"])) for p in find_col_patches(ua_raw, 5)]
    ua_patches = [strip_cap_skin_outline(p, top_rows=0, bot_rows=2) for p in ua_patches]
    ua_cw, ua_ch = 16, 24
    ua_piv = (8, 3) # Shoulder center 3px inside upper sleeve
    ua_sheet = place_in_sheet(ua_patches, ua_cw, ua_ch, align_mode="top", pivot_y=1)
    Image.fromarray(ua_sheet, "RGBA").save(PARTS_DIR / "upper_arm_sheet.png")
    Image.fromarray(make_far_sheet(ua_sheet, [1, 2, 3], 0.78), "RGBA").save(PARTS_DIR / "upper_arm_far_sheet.png")

    ua_angles, ua_far_angles, ua_lens = [], [], []
    ua_pivots, ua_tips = [], []
    for i, p in enumerate(ua_patches):
        ph, pw = p.shape[:2]
        dx0 = (ua_cw - pw) // 2
        dy0 = 1
        # Measure bicep tip (bottom 20% of patch center) and sleeve->elbow bone length
        bot_pts = [(dx0 + x, dy0 + y) for y in range(max(0, ph - 4), ph - 1) for x in range(pw) if p[y, x, 3] > 128]
        tx = sum(pt[0] for pt in bot_pts) / len(bot_pts)
        ty = sum(pt[1] for pt in bot_pts) / len(bot_pts)
        dx, dy = tx - ua_piv[0], ua_piv[1] - ty
        ang = round(math.degrees(math.atan2(dy, dx)), 2)
        ua_angles.append(ang)
        ua_far_angles.append(ang)
        ua_lens.append(round(math.hypot(dx, dy), 2))
        ua_pivots.append(ua_piv)
        ua_tips.append((tx, ty))
    meta["upper_arm"] = {
        "file": "upper_arm_sheet.png", "cell_w": ua_cw, "cell_h": ua_ch,
        "pivot_px": list(ua_piv), "godot_offset": godot_offset(ua_cw, ua_ch, *ua_piv),
        "bone_length_px": ua_lens, "rest_screen_deg": ua_angles, "scale": SCALES["upper_arm_full"],
    }
    audit_rows.append(("upper_arm", ua_sheet, ua_cw, ua_ch, ua_pivots, ua_tips))

    # 2. FOREARM SLIM (5x1): match upper_arm bicep width, measure exact elbow->fist axis per col
    fa_raw = extract_clean_rgba(REF_DIR / "forearm_slim.jpeg")
    fa_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["forearm_slim"])) for p in find_col_patches(fa_raw, 5)]
    fa_patches = [strip_cap_skin_outline(p, top_rows=2, bot_rows=0) for p in fa_patches]
    fa_cw, fa_ch = 16, 24
    # Center top elbow crease horizontally in cell so pivot stays centered on x=8, y=3
    fa_top_cxs = []
    for p in fa_patches:
        pts_x = [x for y in range(min(3, p.shape[0])) for x in range(p.shape[1]) if p[y, x, 3] > 128]
        fa_top_cxs.append(int(round(sum(pts_x) / len(pts_x))))
    fa_piv = (8, 3)
    fa_sheet = place_in_sheet(fa_patches, fa_cw, fa_ch, align_mode="top", anchor_offsets_x=fa_top_cxs, pivot_y=1)
    Image.fromarray(fa_sheet, "RGBA").save(PARTS_DIR / "forearm_sheet.png")
    Image.fromarray(make_far_sheet(fa_sheet, [1, 2, 3], 0.78), "RGBA").save(PARTS_DIR / "forearm_far_sheet.png")

    fa_angles, fa_lens, fa_pivots, fa_tips = [], [], [], []
    for i in range(5):
        cell = fa_sheet[:, i * fa_cw:(i + 1) * fa_cw]
        ys = np.where((cell[:, :, 3] > 0).any(axis=1))[0]
        y_bot = int(ys[-1])
        # Fist center is 2.5px above bottom edge of fist
        fy = max(fa_piv[1] + 5, y_bot - 2.5)
        fxs = [x for y in range(int(fy) - 1, min(fa_ch, int(fy) + 2)) for x in range(fa_cw) if cell[y, x, 3] > 128]
        fx = sum(fxs) / len(fxs)
        dx, dy = fx - fa_piv[0], fa_piv[1] - fy
        fa_angles.append(round(math.degrees(math.atan2(dy, dx)), 2))
        fa_lens.append(round(math.hypot(dx, dy), 2))
        fa_pivots.append(fa_piv)
        fa_tips.append((fx, fy))
    meta["forearm"] = {
        "file": "forearm_sheet.png", "cell_w": fa_cw, "cell_h": fa_ch,
        "pivot_px": list(fa_piv), "godot_offset": godot_offset(fa_cw, fa_ch, *fa_piv),
        "bone_length_px": fa_lens, "rest_screen_deg": fa_angles, "scale": SCALES["forearm_slim"],
    }
    audit_rows.append(("forearm", fa_sheet, fa_cw, fa_ch, fa_pivots, fa_tips))

    # 3. PELVIS BASE (5x1): recolor 1px top waist & bottom thigh dark outlines -> #26282B
    pv_raw = extract_clean_rgba(REF_DIR / "pelvis_base.jpeg", clear_inner_white=True)
    pv_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["pelvis_base"])) for p in find_col_patches(pv_raw, 5)]
    pv_patches = [recolor_horiz_edge_outline(p, rows_top=2, rows_bot=2, fill_col=CHARCOAL_DARK, thresh=60) for p in pv_patches]
    pv_cw, pv_ch = 28, 22
    pv_piv = (14, 7) # Waist/hip hinge inside shorts
    pv_sheet = place_in_sheet(pv_patches, pv_cw, pv_ch, align_mode="top", pivot_y=1)
    Image.fromarray(pv_sheet, "RGBA").save(PARTS_DIR / "pelvis_sheet.png")
    pelvis_widths = [p.shape[1] for p in pv_patches]
    meta["pelvis"] = {
        "file": "pelvis_sheet.png", "cell_w": pv_cw, "cell_h": pv_ch,
        "pivot_px": list(pv_piv), "godot_offset": godot_offset(pv_cw, pv_ch, *pv_piv),
        "widths_px": pelvis_widths, "scale": SCALES["pelvis_base"],
    }
    audit_rows.append(("pelvis", pv_sheet, pv_cw, pv_ch, [pv_piv] * 5, [(14, p.shape[0] - 2) for p in pv_patches]))

    # 4. THIGH SINGLE (5x1): clean top/bottom edges
    th_raw = extract_clean_rgba(REF_DIR / "thigh_single.jpeg")
    th_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["thigh_single"])) for p in find_col_patches(th_raw, 5)]
    th_patches = [recolor_horiz_edge_outline(p, rows_top=1, rows_bot=2, fill_col=CHARCOAL_DARK, thresh=56) for p in th_patches]
    th_cw, th_ch = 16, 24
    th_piv = (8, 4) # Hip center
    th_sheet = place_in_sheet(th_patches, th_cw, th_ch, align_mode="top", pivot_y=1)
    Image.fromarray(th_sheet, "RGBA").save(PARTS_DIR / "thigh_sheet.png")
    Image.fromarray(make_far_sheet(th_sheet, [1, 2, 3], 0.76), "RGBA").save(PARTS_DIR / "thigh_far_sheet.png")
    th_tips = [(8, min(th_ch - 2, p.shape[0] - 1)) for p in th_patches]
    meta["thigh"] = {
        "file": "thigh_sheet.png", "cell_w": th_cw, "cell_h": th_ch,
        "pivot_px": list(th_piv), "godot_offset": godot_offset(th_cw, th_ch, *th_piv),
        "scale": SCALES["thigh_single"],
    }
    audit_rows.append(("thigh", th_sheet, th_cw, th_ch, [th_piv] * 5, th_tips))

    # 5. NECK BASE (5x1): clean ellipse top + dark collar base
    nk_raw = extract_clean_rgba(REF_DIR / "neck_base.jpeg")
    nk_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["neck_base"])) for p in find_col_patches(nk_raw, 5)]
    nk_cw, nk_ch = 18, 18
    nk_piv = (9, 13) # Collar base sitting just inside torso neck opening
    nk_sheet = place_in_sheet(nk_patches, nk_cw, nk_ch, align_mode="top", pivot_y=1)
    Image.fromarray(nk_sheet, "RGBA").save(PARTS_DIR / "neck_sheet.png")
    meta["neck"] = {
        "file": "neck_sheet.png", "cell_w": nk_cw, "cell_h": nk_ch,
        "pivot_px": list(nk_piv), "godot_offset": godot_offset(nk_cw, nk_ch, *nk_piv),
        "scale": SCALES["neck_base"],
    }
    audit_rows.append(("neck", nk_sheet, nk_cw, nk_ch, [nk_piv] * 5, [(9, 3)] * 5))

    # 6. SHIN ONLY (5x1): recolor 1px dark outline at bottom ankle & top knee -> #26282B
    sh_raw = extract_clean_rgba(REF_DIR / "shin_only.jpeg")
    sh_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["shin_only"])) for p in find_col_patches(sh_raw, 5)]
    sh_patches = [recolor_horiz_edge_outline(p, rows_top=2, rows_bot=2, fill_col=CHARCOAL_DARK, thresh=60) for p in sh_patches]
    sh_cw, sh_ch = 16, 24
    sh_piv = (8, 4) # Knee hinge
    sh_sheet = place_in_sheet(sh_patches, sh_cw, sh_ch, align_mode="top", pivot_y=1)
    Image.fromarray(sh_sheet, "RGBA").save(PARTS_DIR / "shin_only_sheet.png")
    Image.fromarray(make_far_sheet(sh_sheet, [1, 2, 3], 0.76), "RGBA").save(PARTS_DIR / "shin_only_far_sheet.png")
    sh_tips = [(8, min(sh_ch - 2, p.shape[0] - 1)) for p in sh_patches]
    meta["shin_only"] = {
        "file": "shin_only_sheet.png", "cell_w": sh_cw, "cell_h": sh_ch,
        "pivot_px": list(sh_piv), "godot_offset": godot_offset(sh_cw, sh_ch, *sh_piv),
        "scale": SCALES["shin_only"],
    }
    audit_rows.append(("shin_only", sh_sheet, sh_cw, sh_ch, [sh_piv] * 5, sh_tips))

    # 7. BOOT ONLY (5x1): E faces right; pivot strictly at center of top ankle collar opening!
    bt_raw = extract_clean_rgba(REF_DIR / "boot_only.jpeg")
    bt_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["boot_only"])) for p in find_col_patches(bt_raw, 5)]
    bt_cw, bt_ch = 24, 18
    bt_ankle_cxs = []
    for p in bt_patches:
        pts_x = [x for y in range(min(3, p.shape[0])) for x in range(p.shape[1]) if p[y, x, 3] > 128]
        bt_ankle_cxs.append(int(round(sum(pts_x) / len(pts_x))))
    bt_piv = (12, 3) # top ankle collar center -> allows symmetric flip_h & smooth heel-to-toe roll!
    bt_sheet = place_in_sheet(bt_patches, bt_cw, bt_ch, align_mode="top", anchor_offsets_x=bt_ankle_cxs, pivot_y=1)
    Image.fromarray(bt_sheet, "RGBA").save(PARTS_DIR / "boot_sheet.png")
    Image.fromarray(make_far_sheet(bt_sheet, [1, 2, 3], 0.76), "RGBA").save(PARTS_DIR / "boot_far_sheet.png")
    bt_sole_rows = []
    for i in range(5):
        cell = bt_sheet[:, i * bt_cw:(i + 1) * bt_cw]
        ys = np.where((cell[:, :, 3] > 0).any(axis=1))[0]
        bt_sole_rows.append(int(ys[-1]))
    meta["boot"] = {
        "file": "boot_sheet.png", "cell_w": bt_cw, "cell_h": bt_ch,
        "pivot_px": list(bt_piv), "godot_offset": godot_offset(bt_cw, bt_ch, *bt_piv),
        "sole_px_below_ankle": [round((r - bt_piv[1]) + 0.5, 2) for r in bt_sole_rows],
        "scale": SCALES["boot_only"],
    }
    audit_rows.append(("boot_only", bt_sheet, bt_cw, bt_ch, [bt_piv] * 5, [(12, r) for r in bt_sole_rows]))

    # 8. SHIN_BOOT_CLEAN (5x1 fallback)
    sb_raw = extract_clean_rgba(REF_DIR / "shin_boot_clean.jpeg")
    sb_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["shin_boot_clean"])) for p in find_col_patches(sb_raw, 5)]
    sb_patches = [recolor_horiz_edge_outline(p, rows_top=2, rows_bot=0, fill_col=CHARCOAL_DARK, thresh=56) for p in sb_patches]
    sb_cw, sb_ch = 20, 30
    sb_piv = (10, 4)
    sb_sheet = place_in_sheet(sb_patches, sb_cw, sb_ch, align_mode="top", pivot_y=1)
    Image.fromarray(sb_sheet, "RGBA").save(PARTS_DIR / "shin_boot_sheet.png")
    Image.fromarray(make_far_sheet(sb_sheet, [1, 2, 3], 0.76), "RGBA").save(PARTS_DIR / "shin_boot_far_sheet.png")
    meta["shin_boot"] = {
        "file": "shin_boot_sheet.png", "cell_w": sb_cw, "cell_h": sb_ch,
        "pivot_px": list(sb_piv), "godot_offset": godot_offset(sb_cw, sb_ch, *sb_piv),
        "scale": SCALES["shin_boot_clean"],
    }
    audit_rows.append(("shin_boot_clean", sb_sheet, sb_cw, sb_ch, [sb_piv] * 5, [(10, p.shape[0] - 1) for p in sb_patches]))

    # 9. LEGS_WALK_S (4x1): remove 1px dark top waist outline, match hip width with pelvis S
    ws_raw = extract_clean_rgba(REF_DIR / "legs_walk_S.jpeg", clear_inner_white=True)
    ws_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["legs_walk_S"])) for p in find_col_patches(ws_raw, 4)]
    ws_patches = [recolor_horiz_edge_outline(p, rows_top=2, rows_bot=0, delete_instead=True, thresh=60) for p in ws_patches]
    ws_patches = [trim_outer_transparent(p) for p in ws_patches]
    ws_cw, ws_ch = 28, 48
    ws_piv = (14, 6) # Waist/HipPivot aligned seamlessly with PelvisSprite
    ws_sheet = place_in_sheet(ws_patches, ws_cw, ws_ch, align_mode="top", pivot_y=1)
    Image.fromarray(ws_sheet, "RGBA").save(PARTS_DIR / "legs_walk_S_sheet.png")
    meta["legs_walk_S"] = {
        "file": "legs_walk_S_sheet.png", "cell_w": ws_cw, "cell_h": ws_ch,
        "pivot_px": list(ws_piv), "godot_offset": godot_offset(ws_cw, ws_ch, *ws_piv),
        "widths_px": [p.shape[1] for p in ws_patches],
        "heights_px": [p.shape[0] for p in ws_patches],
        "scale": SCALES["legs_walk_S"],
    }
    audit_rows.append(("legs_walk_S", ws_sheet, ws_cw, ws_ch, [ws_piv] * 4, [(14, p.shape[0] - 1) for p in ws_patches]))

    # 10. LEGS_WALK_N (4x1): remove 1px dark top waist outline, match hip width with pelvis N, playback=[0, 3, 1, 2]
    wn_raw = extract_clean_rgba(REF_DIR / "legs_walk_N.jpeg", clear_inner_white=True)
    wn_patches = [trim_outer_transparent(scale_patch_nearest(p, SCALES["legs_walk_N"])) for p in find_col_patches(wn_raw, 4)]
    wn_patches = [recolor_horiz_edge_outline(p, rows_top=2, rows_bot=0, delete_instead=True, thresh=60) for p in wn_patches]
    wn_patches = [trim_outer_transparent(p) for p in wn_patches]
    wn_cw, wn_ch = 28, 50
    wn_piv = (14, 6)
    wn_sheet = place_in_sheet(wn_patches, wn_cw, wn_ch, align_mode="top", pivot_y=1)
    Image.fromarray(wn_sheet, "RGBA").save(PARTS_DIR / "legs_walk_N_sheet.png")
    meta["legs_walk_N"] = {
        "file": "legs_walk_N_sheet.png", "cell_w": wn_cw, "cell_h": wn_ch,
        "pivot_px": list(wn_piv), "godot_offset": godot_offset(wn_cw, wn_ch, *wn_piv),
        "playback_order": [0, 3, 1, 2],
        "widths_px": [p.shape[1] for p in wn_patches],
        "heights_px": [p.shape[0] for p in wn_patches],
        "scale": SCALES["legs_walk_N"],
    }
    audit_rows.append(("legs_walk_N", wn_sheet, wn_cw, wn_ch, [wn_piv] * 4, [(14, p.shape[0] - 1) for p in wn_patches]))

    META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Build 4x nearest-neighbor audit sheet with magenta (+) pivots & green (+) tip markers
    zoom = 4
    pad = 8
    label_w = 135
    max_w = max(sh.shape[1] * zoom for _, sh, _, _, _, _ in audit_rows)
    total_h = sum(ch * zoom + pad for _, _, _, ch, _, _ in audit_rows) + pad
    canvas = Image.new("RGBA", (label_w + max_w + pad * 2, total_h), (28, 30, 36, 255))
    draw = ImageDraw.Draw(canvas)

    cur_y = pad
    for name, sh, cw, ch, pivs, tips in audit_rows:
        draw.text((8, cur_y + 4), f"{name}\n{cw}x{ch}", fill=(240, 220, 140, 255))
        up = Image.fromarray(sh, "RGBA").resize((sh.shape[1] * zoom, sh.shape[0] * zoom), Image.Resampling.NEAREST)
        canvas.paste(up, (label_w, cur_y), up)
        n_cols = sh.shape[1] // cw
        for c in range(n_cols):
            bx = label_w + c * cw * zoom
            draw.rectangle((bx, cur_y, bx + cw * zoom - 1, cur_y + ch * zoom - 1), outline=(65, 70, 82, 255))
            px, py = pivs[c]
            mx, my = int(round(bx + px * zoom)), int(round(cur_y + py * zoom))
            draw.line((mx - 5, my, mx + 5, my), fill=(255, 0, 255, 255), width=2)
            draw.line((mx, my - 5, mx, my + 5), fill=(255, 0, 255, 255), width=2)
            tx, ty = tips[c]
            gx, gy = int(round(bx + tx * zoom)), int(round(cur_y + ty * zoom))
            draw.line((gx - 4, gy, gx + 4, gy), fill=(40, 255, 90, 255), width=2)
            draw.line((gx, gy - 4, gx, gy + 4), fill=(40, 255, 90, 255), width=2)
        cur_y += ch * zoom + pad

    canvas.save(AUDIT_PATH)
    print("Saved modular_full_audit.png:", canvas.size)
    print("UPPER_ARM_DEG:", ua_angles, "LEN_PX:", ua_lens)
    print("FOREARM_DEG:", fa_angles, "LEN_PX:", fa_lens)
    print("PELVIS_W:", pelvis_widths, "WALK_S_W:", meta["legs_walk_S"]["widths_px"], "WALK_N_W:", meta["legs_walk_N"]["widths_px"])
    print("BOOT_SOLE_PX:", meta["boot"]["sole_px_below_ankle"])


if __name__ == "__main__":
    main()
