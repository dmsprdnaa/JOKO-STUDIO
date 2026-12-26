#!/usr/bin/env python3
"""
Slice clean modular Forearm (5x1) and Weapon (5x1) sheets from
GAME 2/assets/reference/player_arms_weapon_fix.jpeg using one uniform
nearest-neighbor scale factor matched to upper_arm_sheet.png.

Outputs:
  - GAME 2/assets/sprites/player/parts/forearm_sheet.png (5x1, Lossless Nearest)
  - GAME 2/assets/sprites/player/parts/forearm_far_sheet.png (5x1, col 1..3 darkened ~22%)
  - GAME 2/assets/sprites/player/parts/weapon_sheet.png (5x1, Lossless Nearest)
  - GAME 2/assets/sprites/player/parts/parts_meta.json (updated offsets, rest angles & muzzle offsets)
  - GAME 2/assets/sprites/player/parts_fix_audit.png (4x zoom with magenta pivot + green tip markers)
"""

from collections import deque
import json
import math
from pathlib import Path
from PIL import Image, ImageDraw
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
REF_PATH = ROOT / "assets" / "reference" / "player_arms_weapon_fix.jpeg"
PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts"
AUDIT_PATH = ROOT / "assets" / "sprites" / "player" / "parts_fix_audit.png"
META_PATH = PARTS_DIR / "parts_meta.json"

# Source art is drawn cleanly on a 256x144 pixel grid upscaled 10.5x to 2688x1512.
NATIVE_W = 256
NATIVE_H = 144
SRC_BLOCK = 10.5

# One uniform scale from native 256x144 to Godot part pixel scale:
# Forearm width: ~16 px * 0.48 = ~8 px (matches upper_arm_sheet width 9..11 px)
# Weapon E width: ~46 px * 0.48 = ~22 px (matches hand & tactical revolver scale)
UNIFORM_SCALE = 0.48
MODULAR_PIXEL_SIZE = 0.017

CELL_W_FOREARM = 24
CELL_H_FOREARM = 24
PIVOT_FOREARM = (12, 3) # top-center elbow crease

CELL_W_WEAPON = 44
CELL_H_WEAPON = 24
PIVOT_WEAPON = (22, 16) # center of wooden grip (symmetric +/-22 px for flip_h)

ANGLE_LABELS = ["S (0)", "SE (45)", "E (90)", "NE (135)", "N (180)"]


def extract_native_clean(path: Path) -> np.ndarray:
    img = Image.open(path).convert("RGBA")
    src = np.array(img)
    narr = np.zeros((NATIVE_H, NATIVE_W, 4), dtype=np.uint8)
    for y in range(NATIVE_H):
        sy = min(img.height - 1, int(round((y + 0.5) * SRC_BLOCK)))
        for x in range(NATIVE_W):
            sx = min(img.width - 1, int(round((x + 0.5) * SRC_BLOCK)))
            narr[y, x] = src[sy, sx]

    # Flood-fill pure/near-white background starting strictly from borders
    bg = np.zeros((NATIVE_H, NATIVE_W), dtype=bool)
    q: deque[tuple[int, int]] = deque()

    def is_bg(y: int, x: int) -> bool:
        r, g, b = int(narr[y, x, 0]), int(narr[y, x, 1]), int(narr[y, x, 2])
        return r > 218 and g > 218 and b > 218 and max(abs(r - g), abs(g - b), abs(r - b)) < 28

    for x in range(NATIVE_W):
        if is_bg(0, x):
            bg[0, x] = True
            q.append((0, x))
        if is_bg(NATIVE_H - 1, x):
            bg[NATIVE_H - 1, x] = True
            q.append((NATIVE_H - 1, x))
    for y in range(NATIVE_H):
        if is_bg(y, 0) and not bg[y, 0]:
            bg[y, 0] = True
            q.append((y, 0))
        if is_bg(y, NATIVE_W - 1) and not bg[y, NATIVE_W - 1]:
            bg[y, NATIVE_W - 1] = True
            q.append((y, NATIVE_W - 1))

    while q:
        cy, cx = q.popleft()
        for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ny, nx = cy + dy, cx + dx
            if 0 <= ny < NATIVE_H and 0 <= nx < NATIVE_W and not bg[ny, nx] and is_bg(ny, nx):
                bg[ny, nx] = True
                q.append((ny, nx))

    narr[bg, 3] = 0

    # Strip any 1px JPEG fringe next to bg that is bright gray-white outside dark outline
    fringe = np.zeros((NATIVE_H, NATIVE_W), dtype=bool)
    for y in range(1, NATIVE_H - 1):
        for x in range(1, NATIVE_W - 1):
            if narr[y, x, 3] == 0:
                continue
            adj_bg = bg[y - 1, x] or bg[y + 1, x] or bg[y, x - 1] or bg[y, x + 1]
            if adj_bg:
                r, g, b = int(narr[y, x, 0]), int(narr[y, x, 1]), int(narr[y, x, 2])
                if r > 175 and g > 175 and b > 175 and max(abs(r - g), abs(g - b), abs(r - b)) < 22:
                    fringe[y, x] = True
    narr[fringe, 3] = 0

    # Also clear isolated near-white enclosed holes (e.g. inside revolver trigger guard)
    r_n = narr[:, :, 0].astype(int)
    g_n = narr[:, :, 1].astype(int)
    b_n = narr[:, :, 2].astype(int)
    inner_white = (narr[:, :, 3] > 0) & (r_n > 224) & (g_n > 224) & (b_n > 224) & (np.maximum(np.maximum(np.abs(r_n - g_n), np.abs(g_n - b_n)), np.abs(r_n - b_n)) < 20)
    # Only clear inside weapon band y >= 85 so light highlights on skin/armor remain untouched
    inner_white[:85, :] = False
    narr[inner_white, 3] = 0
    return narr


def nearest_scale_patch(patch: np.ndarray, scale: float) -> np.ndarray:
    """Nearest-neighbor scaling keeping binary alpha and sharp edges."""
    sh, sw, _ = patch.shape
    tw = max(1, int(round(sw * scale)))
    th = max(1, int(round(sh * scale)))
    pil = Image.fromarray(patch, "RGBA").resize((tw, th), Image.NEAREST)
    out = np.array(pil)
    # Lock hard binary alpha
    out[:, :, 3] = np.where(out[:, :, 3] >= 128, 255, 0).astype(np.uint8)
    return out


def crop_tight(arr: np.ndarray) -> tuple[np.ndarray, int, int]:
    ys, xs = np.where(arr[:, :, 3] > 0)
    y0, y1 = int(ys.min()), int(ys.max()) + 1
    x0, x1 = int(xs.min()), int(xs.max()) + 1
    return arr[y0:y1, x0:x1], x0, y0


def darken_far_cell(cell: np.ndarray, factor: float = 0.78) -> np.ndarray:
    out = cell.copy()
    mask = out[:, :, 3] > 0
    for ch in range(3):
        vals = out[:, :, ch].astype(np.float32) * factor
        out[:, :, ch] = np.where(mask, np.clip(np.round(vals), 0, 255), 0).astype(np.uint8)
    return out


def paste_at_pivot(sheet: np.ndarray, cell_idx: int, cell_w: int, patch: np.ndarray,
                   patch_px: float, patch_py: float, dst_piv: tuple[int, int]) -> tuple[int, int]:
    ph, pw, _ = patch.shape
    ox = cell_idx * cell_w + dst_piv[0] - int(round(patch_px))
    oy = dst_piv[1] - int(round(patch_py))
    sh, sw, _ = sheet.shape
    for py in range(ph):
        sy = oy + py
        if not (0 <= sy < sh):
            continue
        for px in range(pw):
            if patch[py, px, 3] == 0:
                continue
            sx = ox + px
            if cell_idx * cell_w <= sx < (cell_idx + 1) * cell_w:
                sheet[sy, sx] = patch[py, px]
    return ox, oy


def build_sheets() -> None:
    narr = extract_native_clean(REF_PATH)
    PARTS_DIR.mkdir(parents=True, exist_ok=True)

    col_w = NATIVE_W / 5.0
    forearm_sheet = np.zeros((CELL_H_FOREARM, CELL_W_FOREARM * 5, 4), dtype=np.uint8)
    forearm_far_sheet = np.zeros_like(forearm_sheet)
    weapon_sheet = np.zeros((CELL_H_WEAPON, CELL_W_WEAPON * 5, 4), dtype=np.uint8)

    forearm_rest_angles_deg: list[float] = []
    forearm_rest_offsets_from_down_deg: list[float] = []
    forearm_lengths_px: list[float] = []
    forearm_fist_rel_px: list[list[float]] = []

    weapon_muzzle_rel_px: list[list[float]] = []
    weapon_muzzle_rel_m: list[list[float]] = []

    # -------------------------------------------------------------------------
    # ROW 1 -> forearm_sheet.png (slice elbow crease y_nat=35..71 -> 18 px high)
    # -------------------------------------------------------------------------
    ELBOW_TOP_Y = 35
    ARM_BOT_Y = 73
    for c in range(5):
        x0 = int(round(c * col_w))
        x1 = int(round((c + 1) * col_w))
        raw_patch = narr[ELBOW_TOP_Y:ARM_BOT_Y, x0:x1]
        tight, tx0, ty0 = crop_tight(raw_patch)
        scaled = nearest_scale_patch(tight, UNIFORM_SCALE)
        sh_p, sw_p, _ = scaled.shape

        ys, xs = np.where(scaled[:, :, 3] > 0)
        # Elbow pivot at top-center (rows 0..3 inside forearm skin top)
        top_m = ys <= 3
        elb_x = float(xs[top_m].mean()) if np.any(top_m) else sw_p * 0.5
        elb_y = 2.0

        # Fist center at bottom 4 rows of fist
        fist_m = (ys >= ys.max() - 3) & (ys <= ys.max() - 1)
        fist_x = float(xs[fist_m].mean()) if np.any(fist_m) else sw_p * 0.5
        fist_y = float(ys[fist_m].mean()) if np.any(fist_m) else float(ys.max() - 2)

        dx_scr = fist_x - elb_x
        dy_scr = -(fist_y - elb_y) # +Y up in Godot screen coords
        rest_deg = math.degrees(math.atan2(dy_scr, dx_scr))
        offset_from_down = rest_deg - (-90.0)
        dist_px = math.hypot(fist_x - elb_x, fist_y - elb_y)

        forearm_rest_angles_deg.append(round(rest_deg, 2))
        forearm_rest_offsets_from_down_deg.append(round(offset_from_down, 2))
        forearm_lengths_px.append(round(dist_px, 2))
        forearm_fist_rel_px.append([round(fist_x - elb_x, 2), round(fist_y - elb_y, 2)])

        paste_at_pivot(forearm_sheet, c, CELL_W_FOREARM, scaled, elb_x, elb_y, PIVOT_FOREARM)
        cell_slice = forearm_sheet[:, c * CELL_W_FOREARM:(c + 1) * CELL_W_FOREARM]
        if c in (1, 2, 3):
            forearm_far_sheet[:, c * CELL_W_FOREARM:(c + 1) * CELL_W_FOREARM] = darken_far_cell(cell_slice, 0.78)
        else:
            forearm_far_sheet[:, c * CELL_W_FOREARM:(c + 1) * CELL_W_FOREARM] = cell_slice

    # -------------------------------------------------------------------------
    # ROW 2 -> weapon_sheet.png (plain revolvers without hands, grip pivot)
    # -------------------------------------------------------------------------
    WEAP_TOP_Y = 90
    WEAP_BOT_Y = 136
    for c in range(5):
        x0 = int(round(c * col_w))
        x1 = int(round((c + 1) * col_w))
        raw_patch = narr[WEAP_TOP_Y:WEAP_BOT_Y, x0:x1]
        tight, _, _ = crop_tight(raw_patch)
        scaled = nearest_scale_patch(tight, UNIFORM_SCALE)
        sh_p, sw_p, _ = scaled.shape

        ys, xs = np.where(scaled[:, :, 3] > 0)
        r = scaled[:, :, 0].astype(int)
        g = scaled[:, :, 1].astype(int)
        b = scaled[:, :, 2].astype(int)
        a = scaled[:, :, 3]
        wood = (a > 0) & (r > g + 12) & (r > b + 24) & (r > 65)
        wys, wxs = np.where(wood)
        if len(wxs) > 0:
            gx = float(wxs.mean())
            gy = float(wys.mean())
        else:
            gx = float(xs.mean())
            gy = float(ys.max() - 3)

        if c in (1, 2, 3):
            # Horizontal barrel facing right -> muzzle is rightmost barrel pixels
            mx = float(xs.max())
            top_barrel = ys[xs >= mx - 1]
            # Upper barrel bore (exclude lower trigger frame if any)
            mx_y = float(np.median(top_barrel)) if len(top_barrel) else gy - 5.0
        elif c == 0:
            # S front view: bore opening near upper center
            mx = gx
            mx_y = float(ys.min() + 3)
        else:
            # N rear view: front sight / cylinder top
            mx = gx
            mx_y = float(ys.min() + 2)

        weapon_muzzle_rel_px.append([round(mx - gx, 2), round(-(mx_y - gy), 2)])
        weapon_muzzle_rel_m.append([
            round((mx - gx) * MODULAR_PIXEL_SIZE, 3),
            round(-(mx_y - gy) * MODULAR_PIXEL_SIZE, 3),
        ])

        paste_at_pivot(weapon_sheet, c, CELL_W_WEAPON, scaled, gx, gy, PIVOT_WEAPON)

    Image.fromarray(forearm_sheet, "RGBA").save(PARTS_DIR / "forearm_sheet.png")
    Image.fromarray(forearm_far_sheet, "RGBA").save(PARTS_DIR / "forearm_far_sheet.png")
    Image.fromarray(weapon_sheet, "RGBA").save(PARTS_DIR / "weapon_sheet.png")

    # Update parts_meta.json cleanly preserving all other body part entries
    meta: dict = {}
    if META_PATH.exists():
        meta = json.loads(META_PATH.read_text(encoding="utf-8"))

    fa_off_y = -(CELL_H_FOREARM * 0.5 - PIVOT_FOREARM[1])
    wp_off_y = -(CELL_H_WEAPON * 0.5 - PIVOT_WEAPON[1])
    meta["forearm"] = {
        "file": "forearm_sheet.png",
        "cell_w": CELL_W_FOREARM,
        "cell_h": CELL_H_FOREARM,
        "sheet_w": CELL_W_FOREARM * 5,
        "sheet_h": CELL_H_FOREARM,
        "pivot_px": list(PIVOT_FOREARM),
        "godot_offset": [0.0, round(fa_off_y, 2)],
        "scale_from_native": UNIFORM_SCALE,
        "rest_screen_deg": forearm_rest_angles_deg,
        "rest_offset_from_down_deg": forearm_rest_offsets_from_down_deg,
        "bone_length_px": forearm_lengths_px,
        "fist_rel_px": forearm_fist_rel_px,
    }
    meta["forearm_far"] = {
        **meta["forearm"],
        "file": "forearm_far_sheet.png",
    }
    meta["weapon"] = {
        "file": "weapon_sheet.png",
        "cell_w": CELL_W_WEAPON,
        "cell_h": CELL_H_WEAPON,
        "sheet_w": CELL_W_WEAPON * 5,
        "sheet_h": CELL_H_WEAPON,
        "pivot_px": list(PIVOT_WEAPON),
        "godot_offset": [0.0, round(wp_off_y, 2)],
        "scale_from_native": UNIFORM_SCALE,
        "muzzle_rel_px": weapon_muzzle_rel_px,
        "muzzle_rel_m": weapon_muzzle_rel_m,
    }
    META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # -------------------------------------------------------------------------
    # Generate 4x nearest-neighbor audit sheet (parts_fix_audit.png)
    # Magenta (+) = pivot (elbow / grip), Green dot = fist / muzzle
    # -------------------------------------------------------------------------
    ZOOM = 4
    PAD = 18
    ROW1_W = CELL_W_FOREARM * 5 * ZOOM
    ROW1_H = CELL_H_FOREARM * ZOOM
    ROW2_W = CELL_W_WEAPON * 5 * ZOOM
    ROW2_H = CELL_H_WEAPON * ZOOM
    AW = max(ROW1_W, ROW2_W) + PAD * 2
    AH = ROW1_H + ROW2_H + 92

    canvas = Image.new("RGBA", (AW, AH), (28, 32, 38, 255))
    draw = ImageDraw.Draw(canvas)

    # Row 1: Forearms
    y_r1 = 28
    fa_zoom = Image.fromarray(forearm_sheet, "RGBA").resize((ROW1_W, ROW1_H), Image.NEAREST)
    draw.rectangle([PAD - 1, y_r1 - 1, PAD + ROW1_W, y_r1 + ROW1_H], outline=(70, 78, 90, 255))
    canvas.paste(fa_zoom, (PAD, y_r1), fa_zoom)
    for c in range(5):
        cx = PAD + c * CELL_W_FOREARM * ZOOM
        if c > 0:
            draw.line([(cx, y_r1), (cx, y_r1 + ROW1_H)], fill=(65, 72, 82, 255), width=1)
        px = cx + PIVOT_FOREARM[0] * ZOOM + ZOOM // 2
        py = y_r1 + PIVOT_FOREARM[1] * ZOOM + ZOOM // 2
        # Green fist center
        fx = px + int(round(forearm_fist_rel_px[c][0] * ZOOM))
        fy = py + int(round(forearm_fist_rel_px[c][1] * ZOOM))
        draw.line([(px, py), (fx, fy)], fill=(90, 220, 130, 160), width=1)
        draw.ellipse([fx - 3, fy - 3, fx + 3, fy + 3], fill=(40, 255, 90, 255))
        # Magenta elbow pivot +
        draw.line([(px - 5, py), (px + 5, py)], fill=(255, 40, 220, 255), width=2)
        draw.line([(px, py - 5), (px, py + 5)], fill=(255, 40, 220, 255), width=2)
        draw.text((cx + 4, 8), f"{ANGLE_LABELS[c]} {forearm_rest_offsets_from_down_deg[c]:+.1f}d", fill=(215, 222, 230, 255))

    # Row 2: Weapons
    y_r2 = y_r1 + ROW1_H + 34
    wp_zoom = Image.fromarray(weapon_sheet, "RGBA").resize((ROW2_W, ROW2_H), Image.NEAREST)
    draw.rectangle([PAD - 1, y_r2 - 1, PAD + ROW2_W, y_r2 + ROW2_H], outline=(70, 78, 90, 255))
    canvas.paste(wp_zoom, (PAD, y_r2), wp_zoom)
    for c in range(5):
        cx = PAD + c * CELL_W_WEAPON * ZOOM
        if c > 0:
            draw.line([(cx, y_r2), (cx, y_r2 + ROW2_H)], fill=(65, 72, 82, 255), width=1)
        px = cx + PIVOT_WEAPON[0] * ZOOM + ZOOM // 2
        py = y_r2 + PIVOT_WEAPON[1] * ZOOM + ZOOM // 2
        mx = px + int(round(weapon_muzzle_rel_px[c][0] * ZOOM))
        my = py - int(round(weapon_muzzle_rel_px[c][1] * ZOOM))
        draw.ellipse([mx - 3, my - 3, mx + 3, my + 3], fill=(40, 255, 90, 255))
        draw.line([(px - 5, py), (px + 5, py)], fill=(255, 40, 220, 255), width=2)
        draw.line([(px, py - 5), (px, py + 5)], fill=(255, 40, 220, 255), width=2)
        draw.text((cx + 4, y_r2 - 16), f"{ANGLE_LABELS[c]} grip", fill=(215, 222, 230, 255))

    canvas.save(AUDIT_PATH)
    print(f"SLICE_OK scale={UNIFORM_SCALE} (src={1.0/(SRC_BLOCK/UNIFORM_SCALE):.5f})")
    print(f"FOREARM sheet={CELL_W_FOREARM*5}x{CELL_H_FOREARM} offset_y={fa_off_y:.2f} lengths_px={forearm_lengths_px} rest_offset_deg={forearm_rest_offsets_from_down_deg}")
    print(f"WEAPON  sheet={CELL_W_WEAPON*5}x{CELL_H_WEAPON} offset_y={wp_off_y:.2f} muzzle_rel_px={weapon_muzzle_rel_px}")


if __name__ == "__main__":
    build_sheets()
