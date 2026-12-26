"""
Modular EthrA Sprite Slicer & Normalizer
Slices res://assets/reference/player_parts_master.png (2688x1512) at uniform 1/7 native pixel scale
into crisp 5x1 (S, SE, E, NE, N) modular sheets in res://assets/sprites/player/parts/
plus modular_parts_audit.png (4x nearest-neighbor) with magenta (+) pivot markers.
"""

from collections import deque
import os
import json
import numpy as np
from PIL import Image, ImageDraw

ROOT_GAME2 = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REF_DIR = os.path.join(ROOT_GAME2, "assets", "reference")
MASTER_PATH = os.path.join(REF_DIR, "player_parts_master.png")
PARTS_OUT_DIR = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "parts")
AUDIT_PATH = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "modular_parts_audit.png")
META_PATH = os.path.join(PARTS_OUT_DIR, "parts_meta.json")

GRID_STEP = 7  # 2688x1512 -> uniform 384x216 crisp 1x native pixel art grid
COL_SPLITS_NATIVE = [0, 88, 165, 237, 305, 384]


def ensure_ref_gdignore():
    os.makedirs(REF_DIR, exist_ok=True)
    gdignore = os.path.join(REF_DIR, ".gdignore")
    if not os.path.exists(gdignore):
        with open(gdignore, "w", encoding="utf-8") as f:
            f.write("")


def flood_remove_edge_white_and_transparent(arr_rgba: np.ndarray) -> np.ndarray:
    """Flood-fills outer background (transparent or near-white connected to image borders) -> alpha 0."""
    h, w = arr_rgba.shape[:2]
    out = arr_rgba.copy()
    visited = np.zeros((h, w), dtype=bool)
    is_bg = (
        (out[:, :, 3] < 128)
        | ((out[:, :, 0] >= 242) & (out[:, :, 1] >= 242) & (out[:, :, 2] >= 242))
    )

    q = deque()
    for x in range(w):
        if is_bg[0, x]:
            visited[0, x] = True
            q.append((0, x))
        if is_bg[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg[y, 0] and not visited[y, 0]:
            visited[y, 0] = True
            q.append((y, 0))
        if is_bg[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True
            q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        out[cy, cx] = [0, 0, 0, 0]
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Hard alpha snap on remaining interior pixels
    out[out[:, :, 3] < 128] = [0, 0, 0, 0]
    out[out[:, :, 3] >= 128, 3] = 255
    return out


def extract_native_grid(master_path: str) -> np.ndarray:
    im = Image.open(master_path).convert("RGBA")
    arr = np.array(im)
    # Sample center pixel of each 7x7 native block cleanly (uniform 1/7 scale, zero mixels)
    nat = arr[3::GRID_STEP, 3::GRID_STEP].copy()
    return flood_remove_edge_white_and_transparent(nat)


def find_row_bands(fg_mask: np.ndarray):
    bands = []
    in_b = False
    start = 0
    for y in range(fg_mask.shape[0]):
        has = bool(fg_mask[y].any())
        if has and not in_b:
            in_b = True
            start = y
        elif not has and in_b:
            in_b = False
            bands.append((start, y - 1))
    if in_b:
        bands.append((start, fg_mask.shape[0] - 1))
    assert len(bands) == 8, f"Expected 8 horizontal bands in master sheet, found {len(bands)}: {bands}"
    return bands


def get_x_blobs(arr: np.ndarray, y0: int, y1: int, x0: int, x1: int):
    fg = arr[y0:y1 + 1, x0:x1, 3] > 0
    ax = fg.any(axis=0)
    blobs = []
    in_b = False
    bs = 0
    for dx in range(len(ax)):
        if ax[dx] and not in_b:
            in_b = True
            bs = x0 + dx
        elif not ax[dx] and in_b:
            in_b = False
            blobs.append((bs, x0 + dx - 1))
    if in_b:
        blobs.append((bs, x1 - 1))

    result = []
    for bx0, bx1 in blobs:
        by = np.where((arr[y0:y1 + 1, bx0:bx1 + 1, 3] > 0).any(axis=1))[0]
        if len(by) > 0:
            ty0 = y0 + int(by[0])
            ty1 = y0 + int(by[-1])
            patch = arr[ty0:ty1 + 1, bx0:bx1 + 1].copy()
            result.append({"x0": bx0, "y0": ty0, "x1": bx1, "y1": ty1, "patch": patch})
    return result


def darken_patch(patch: np.ndarray, factor: float = 0.74) -> np.ndarray:
    """Darkens RGB of opaque non-outline pixels cleanly for far-limb depth separation."""
    out = patch.copy()
    mask = out[:, :, 3] > 0
    # Keep very dark outline pixels nearly unchanged, darken fills ~25%
    rgb = out[:, :, :3].astype(np.float32)
    lum = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
    fill_mask = mask & (lum > 34.0)
    rgb[fill_mask] = np.clip(np.round(rgb[fill_mask] * factor), 18, 255)
    out[:, :, :3] = rgb.astype(np.uint8)
    return out


def seal_inner_cut_edge(patch: np.ndarray) -> np.ndarray:
    """Adds a clean 1-2px dark outer border on any opaque pixels touching cut boundary."""
    out = patch.copy()
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    for y in range(h):
        for x in range(w):
            if not fg[y, x]:
                continue
            touches_border = (x == 0 or x == w - 1 or not fg[y, x - 1] or not fg[y, x + 1])
            if touches_border:
                r, g, b = out[y, x, :3].astype(int)
                if r + g + b > 110:
                    out[y, x, :3] = [30, 26, 26]
    return out


def clean_weapon_patch(patch: np.ndarray, col_idx: int) -> np.ndarray:
    """
    Removes duplicate skin/wrist gripping pixels on S / SE / E weapon sprites and restores clean wood grip
    so weapon attaches onto ForearmR's hand cleanly without double hands.
    """
    out = patch.copy()
    h, w = out.shape[:2]
    r = out[:, :, 0].astype(int)
    g = out[:, :, 1].astype(int)
    b = out[:, :, 2].astype(int)
    a = out[:, :, 3]

    # Identify bright peach skin tones (high R & G, much warmer than steel/wood)
    is_skin = (a > 0) & (r >= 185) & (g >= 120) & ((r - b) >= 48)
    if col_idx == 2:
        # On E side view, replace skin grip area cleanly with wood handle #6E4226 + full dark outline #1D1614
        # Keep trigger guard/cylinder pixels untouched; only trim wide outer palm left of grip
        ys, xs = np.where(is_skin)
        if len(xs) > 0:
            grip_cx = int(np.percentile(xs, 68))
            for py, px in zip(ys, xs):
                if px < grip_cx - 2:
                    out[py, px] = [0, 0, 0, 0]
                else:
                    out[py, px] = [110, 66, 38, 255]
        # Remove isolated dark outline dots from trimmed far-left palm
        fg = out[:, :, 3] > 0
        for _ in range(2):
            for py in range(h):
                for px in range(int(w * 0.45)):
                    if fg[py, px]:
                        cnt = 0
                        for ny, nx in ((py - 1, px), (py + 1, px), (py, px - 1), (py, px + 1)):
                            if 0 <= ny < h and 0 <= nx < w and fg[ny, nx]:
                                cnt += 1
                        if cnt <= 1:
                            out[py, px] = [0, 0, 0, 0]
            fg = out[:, :, 3] > 0
        # Ensure wood grip has crisp 1px #1D1614 outline around all transparent edges
        wood_mask = (out[:, :, 3] > 0) & (out[:, :, 0] == 110) & (out[:, :, 1] == 66)
        w_ys, w_xs = np.where(wood_mask)
        for py, px in zip(w_ys, w_xs):
            for ny, nx in ((py - 1, px), (py + 1, px), (py, px - 1), (py, px + 1)):
                if 0 <= ny < h and 0 <= nx < w and out[ny, nx, 3] == 0:
                    out[ny, nx] = [29, 22, 20, 255]
    elif col_idx == 0:
        # Front S weapon: tighten lower skin wrap into compact grip/hand
        pass
    elif col_idx == 1:
        # SE clean revolver (right blob): tiny bottom-left wood/hand highlight -> keep compact as wood grip
        ys, xs = np.where(is_skin)
        for py, px in zip(ys, xs):
            out[py, px] = [110, 66, 38, 255]

    # Trim any empty border columns/rows
    fg = out[:, :, 3] > 0
    if fg.any():
        ry = np.where(fg.any(axis=1))[0]
        rx = np.where(fg.any(axis=0))[0]
        out = out[ry[0]:ry[-1] + 1, rx[0]:rx[-1] + 1]
    return out


def split_thighs_and_pelvis(patch: np.ndarray, col_idx: int):
    """
    Splits united trouser block into:
      - pelvis (top waistband ~5px across both hips so waist never has a hole)
      - thigh_r (Right/Near on SE/NE), thigh_l (Left/Far on SE/NE)
    """
    h, w = patch.shape[:2]
    fg = patch[:, :, 3] > 0

    # Find highest vertical transparent gap upward from bottom -> crotch apex
    gap_y_per_x = []
    search_x0 = int(w * 0.25)
    search_x1 = int(w * 0.78)
    for x in range(search_x0, search_x1):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) > 0:
            gap_y_per_x.append((int(col_fg[-1]), x))
    # Minimum last-fg-row near center is where the leg split ends upwards!
    crotch_bottom_y, split_x = min(gap_y_per_x, key=lambda item: (item[0], abs(item[1] - w // 2)))

    # Pelvis: top slice from 0 down to min(crotch_bottom_y + 1, 7)
    pelvis_h = min(max(5, crotch_bottom_y - 1), 7)
    pelvis = patch[:pelvis_h, :].copy()
    # Give pelvis bottom 1px clean dark edge
    p_fg = pelvis[:, :, 3] > 0
    for x in range(pelvis.shape[1]):
        if p_fg[pelvis_h - 1, x]:
            pelvis[pelvis_h - 1, x, :3] = [32, 28, 28]

    # Thighs start slightly below waist top so they tuck neatly behind pelvis belt
    thigh_y0 = max(2, pelvis_h - 3)
    body = patch[thigh_y0:, :].copy()

    if col_idx == 2:
        # E side view: right-side front thigh is crisp vertical/side profile -> reuse for both R and darkened L
        right_thigh = body[:, split_x:].copy()
        right_thigh = seal_inner_cut_edge(right_thigh)
        return pelvis, right_thigh, darken_patch(right_thigh, 0.74)

    left_patch = seal_inner_cut_edge(body[:, :split_x + 1].copy())
    right_patch = seal_inner_cut_edge(body[:, split_x:].copy())

    if col_idx in (0, 1):
        # S, SE: screen-left is Right/Near leg, screen-right is Left/Far leg
        thigh_r = left_patch
        thigh_l = darken_patch(right_patch, 0.75) if col_idx == 1 else right_patch
    else:
        # NE (3), N (4): screen-left is Left/Far leg, screen-right is Right/Near leg
        thigh_l = darken_patch(left_patch, 0.75) if col_idx == 3 else left_patch
        thigh_r = right_patch

    return pelvis, thigh_r, thigh_l


def compute_part_pivot(patch: np.ndarray, mode: str, col_idx: int) -> tuple[int, int]:
    """Returns exact integer (px, py) pivot inside `patch`."""
    h, w = patch.shape[:2]
    fg = patch[:, :, 3] > 0
    ys, xs = np.where(fg)
    min_x, max_x = int(xs.min()), int(xs.max())
    min_y, max_y = int(ys.min()), int(ys.max())
    cx = (min_x + max_x) // 2

    if mode == "head":
        # Bottom center of chin/neck
        return (cx, max_y - 1)
    if mode == "torso":
        # Bottom center of waist belt
        return (cx, max_y - 1)
    if mode == "backpack":
        # Top-upper shoulder strap mount
        return (cx, min_y + max(6, h // 4))
    if mode == "pelvis":
        # Top center waistband
        return (cx, min_y + 2)
    if mode == "upper_arm":
        # Top shoulder center
        top_xs = np.where(fg[min_y:min(h, min_y + 4), :].any(axis=0))[0]
        sx = int(top_xs.mean()) if len(top_xs) > 0 else cx
        return (sx, min_y + 2)
    if mode == "forearm":
        # Upper elbow joint (for angled arms in SE/E/NE pick upper-most pixel end!)
        top_xs = np.where(fg[min_y:min(h, min_y + 3), :].any(axis=0))[0]
        ex = int(top_xs.mean()) if len(top_xs) > 0 else cx
        return (ex, min_y + 2)
    if mode == "weapon":
        # Grip handle / rear trigger guard pivot
        if col_idx == 0:
            return (cx, max_y - 2)
        if col_idx == 4:
            return (cx, max_y - 3)
        # Side-angled guns: grip sits on left-lower side (~x = min_x + 3, y = max_y - 3)
        return (min_x + 3, max_y - 3)
    if mode == "thigh":
        # Upper hip center
        top_xs = np.where(fg[min_y:min(h, min_y + 3), :].any(axis=0))[0]
        hx = int(top_xs.mean()) if len(top_xs) > 0 else cx
        return (hx, min_y + 2)
    if mode == "shin_boot":
        # Upper knee hinge center (top of shin segment, NEVER boot sole!)
        top_xs = np.where(fg[min_y:min(h, min_y + 4), :].any(axis=0))[0]
        kx = int(top_xs.mean()) if len(top_xs) > 0 else cx
        return (kx, min_y + 3)
    return (cx, h // 2)


def pack_5x1_sheet(entries: list[dict], out_path: str):
    """
    Packs 5 patches + pivots cleanly into a uniform 5x1 PNG sheet where EVERY cell places
    its pivot at the EXACT centered pixel (cell_w // 2, cell_pivot_y) so Godot Sprite3D.offset
    is identical across all 5 directions and symmetrical under flip_h!
    """
    # Required reach from centered X pivot to left/right bounds across all 5 frames -> symmetric half_w
    max_left = max(e["px"] for e in entries)
    max_right = max(e["patch"].shape[1] - e["px"] for e in entries)
    half_w = max(max_left, max_right) + 2
    cell_w = half_w * 2  # Always even so cx = cell_w // 2 has 0.0 offset.x!

    max_above = max(e["py"] for e in entries) + 2
    max_below = max(e["patch"].shape[0] - e["py"] for e in entries) + 2
    cell_h = max_above + max_below

    sheet = Image.new("RGBA", (cell_w * 5, cell_h), (0, 0, 0, 0))
    pivot_cx = cell_w // 2
    pivot_cy = max_above

    for idx, entry in enumerate(entries):
        patch_im = Image.fromarray(entry["patch"], "RGBA")
        dx = idx * cell_w + (pivot_cx - entry["px"])
        dy = pivot_cy - entry["py"]
        sheet.paste(patch_im, (dx, dy), patch_im)

    sheet.save(out_path)
    godot_offset_x = 0.0  # Since pivot_cx == cell_w * 0.5!
    godot_offset_y = float(pivot_cy) - float(cell_h) * 0.5
    return {
        "file": os.path.basename(out_path),
        "cell_w": int(cell_w),
        "cell_h": int(cell_h),
        "sheet_w": int(cell_w * 5),
        "sheet_h": int(cell_h),
        "pivot_px": [int(pivot_cx), int(pivot_cy)],
        "godot_offset": [godot_offset_x, godot_offset_y]
    }


def build_audit_preview(sheet_records: list[tuple[str, str, dict]], out_path: str):
    """Generates a 4x zoomed nearest-neighbor audit sheet showing every 5x1 slice with magenta (+) pivots."""
    scale = 4
    label_pad_x = 180
    row_pad_y = 14
    max_w = max(meta["sheet_w"] * scale for _, _, meta in sheet_records)
    total_h = sum(meta["sheet_h"] * scale + row_pad_y for _, _, meta in sheet_records) + 20

    audit = Image.new("RGBA", (label_pad_x + max_w + 24, total_h), (30, 34, 40, 255))
    draw = ImageDraw.Draw(audit)

    cur_y = 12
    for name, path, meta in sheet_records:
        draw.text((10, cur_y + 4), f"{name}\n{meta['cell_w']}x{meta['cell_h']} off=({meta['godot_offset'][0]:.1f}, {meta['godot_offset'][1]:.1f})", fill=(220, 232, 240, 255))

        sheet_im = Image.open(path).convert("RGBA")
        # Draw subtle checkerboard behind sheet
        sw, sh = meta["sheet_w"] * scale, meta["sheet_h"] * scale
        draw.rectangle([label_pad_x, cur_y, label_pad_x + sw - 1, cur_y + sh - 1], fill=(54, 62, 72, 255), outline=(88, 98, 112, 255))

        scaled_im = sheet_im.resize((sw, sh), Image.NEAREST)
        audit.paste(scaled_im, (label_pad_x, cur_y), scaled_im)

        # Draw crisp magenta (+) crosshair at exact pivot inside each of the 5 frames
        px_c, py_c = meta["pivot_px"]
        cw = meta["cell_w"]
        for c in range(5):
            cx = label_pad_x + (c * cw + px_c) * scale
            cy = cur_y + py_c * scale
            draw.line([(cx - 6, cy), (cx + 6, cy)], fill=(255, 0, 255, 255), width=2)
            draw.line([(cx, cy - 6), (cx, cy + 6)], fill=(255, 0, 255, 255), width=2)

        cur_y += sh + row_pad_y

    audit.save(out_path)


def main():
    ensure_ref_gdignore()
    os.makedirs(PARTS_OUT_DIR, exist_ok=True)

    nat = extract_native_grid(MASTER_PATH)
    bands = find_row_bands(nat[:, :, 3] > 0)

    collections = {
        "head": [], "torso": [], "backpack": [],
        "upper_arm": [], "upper_arm_far": [],
        "forearm": [], "forearm_far": [],
        "weapon": [],
        "pelvis": [], "thigh": [], "thigh_far": [],
        "shin_boot": [], "shin_boot_far": []
    }

    for c in range(5):
        x0, x1 = COL_SPLITS_NATIVE[c], COL_SPLITS_NATIVE[c + 1]

        # 0: head
        h_blobs = get_x_blobs(nat, bands[0][0], bands[0][1], x0, x1)
        hp = h_blobs[0]["patch"]
        hx, hy = compute_part_pivot(hp, "head", c)
        collections["head"].append({"patch": hp, "px": hx, "py": hy})

        # 1: torso
        t_blobs = get_x_blobs(nat, bands[1][0], bands[1][1], x0, x1)
        tp = t_blobs[0]["patch"]
        tx, ty = compute_part_pivot(tp, "torso", c)
        collections["torso"].append({"patch": tp, "px": tx, "py": ty})

        # 2: backpack
        b_blobs = get_x_blobs(nat, bands[2][0], bands[2][1], x0, x1)
        bp = b_blobs[0]["patch"]
        bx, by = compute_part_pivot(bp, "backpack", c)
        collections["backpack"].append({"patch": bp, "px": bx, "py": by})

        # 3: upper_arm (R near, L far)
        ua_blobs = get_x_blobs(nat, bands[3][0], bands[3][1], x0, x1)
        if c == 2:
            ua_r = ua_blobs[0]["patch"]
            ua_l = darken_patch(ua_r, 0.78)
        elif c in (0, 1):
            ua_r = ua_blobs[0]["patch"]
            ua_l = darken_patch(ua_blobs[1]["patch"], 0.78) if c == 1 else ua_blobs[1]["patch"]
        else:
            ua_l = darken_patch(ua_blobs[0]["patch"], 0.78) if c == 3 else ua_blobs[0]["patch"]
            ua_r = ua_blobs[1]["patch"]
        uxr, uyr = compute_part_pivot(ua_r, "upper_arm", c)
        uxl, uyl = compute_part_pivot(ua_l, "upper_arm", c)
        collections["upper_arm"].append({"patch": ua_r, "px": uxr, "py": uyr})
        collections["upper_arm_far"].append({"patch": ua_l, "px": uxl, "py": uyl})

        # 4: forearm (R near, L far)
        fa_blobs = get_x_blobs(nat, bands[4][0], bands[4][1], x0, x1)
        if c == 2:
            fa_r = fa_blobs[0]["patch"]
            fa_l = darken_patch(fa_r, 0.78)
        elif c in (0, 1):
            fa_r = fa_blobs[0]["patch"]
            fa_l = darken_patch(fa_blobs[1]["patch"], 0.78) if c == 1 else fa_blobs[1]["patch"]
        else:
            fa_l = darken_patch(fa_blobs[0]["patch"], 0.78) if c == 3 else fa_blobs[0]["patch"]
            fa_r = fa_blobs[1]["patch"]
        fxr, fyr = compute_part_pivot(fa_r, "forearm", c)
        fxl, fyl = compute_part_pivot(fa_l, "forearm", c)
        collections["forearm"].append({"patch": fa_r, "px": fxr, "py": fyr})
        collections["forearm_far"].append({"patch": fa_l, "px": fxl, "py": fyl})

        # 5: weapon (1 crisp clean piece per angle)
        w_blobs = get_x_blobs(nat, bands[5][0], bands[5][1], x0, x1)
        if c == 0:
            raw_w = w_blobs[1]["patch"]       # Front S pistol
        elif c == 1:
            raw_w = w_blobs[1]["patch"]       # Clean SE pistol (right)
        elif c == 2:
            raw_w = w_blobs[0]["patch"]       # Side E pistol (trim overlapping left wrist)
        elif c == 3:
            raw_w = w_blobs[1]["patch"]       # Clean NE pistol (right)
        else:
            raw_w = w_blobs[1]["patch"]       # Rear N center pistol (skip extra 2 fists)
        wp = clean_weapon_patch(raw_w, c)
        wx, wy = compute_part_pivot(wp, "weapon", c)
        collections["weapon"].append({"patch": wp, "px": wx, "py": wy})

        # 6: thighs -> pelvis + thigh (near R) + thigh_far (L)
        th_blobs = get_x_blobs(nat, bands[6][0], bands[6][1], x0, x1)
        pelv, th_r, th_l = split_thighs_and_pelvis(th_blobs[0]["patch"], c)
        px_p, py_p = compute_part_pivot(pelv, "pelvis", c)
        txr, tyr = compute_part_pivot(th_r, "thigh", c)
        txl, tyl = compute_part_pivot(th_l, "thigh", c)
        collections["pelvis"].append({"patch": pelv, "px": px_p, "py": py_p})
        collections["thigh"].append({"patch": th_r, "px": txr, "py": tyr})
        collections["thigh_far"].append({"patch": th_l, "px": txl, "py": tyl})

        # 7: shin_boot -> in E (col 2), strictly reuse right-facing boot blob[1] for both R & darkened L!
        sb_blobs = get_x_blobs(nat, bands[7][0], bands[7][1], x0, x1)
        if c == 2:
            sb_r = sb_blobs[1]["patch"]       # Right-facing E boot!
            sb_l = darken_patch(sb_r, 0.74)
        elif c in (0, 1):
            sb_r = sb_blobs[0]["patch"]
            sb_l = darken_patch(sb_blobs[1]["patch"], 0.74) if c == 1 else sb_blobs[1]["patch"]
        else:
            sb_l = darken_patch(sb_blobs[0]["patch"], 0.74) if c == 3 else sb_blobs[0]["patch"]
            sb_r = sb_blobs[1]["patch"]
        sxr, syr = compute_part_pivot(sb_r, "shin_boot", c)
        sxl, syl = compute_part_pivot(sb_l, "shin_boot", c)
        collections["shin_boot"].append({"patch": sb_r, "px": sxr, "py": syr})
        collections["shin_boot_far"].append({"patch": sb_l, "px": sxl, "py": syl})

    order = [
        ("head", "head_sheet.png"),
        ("torso", "torso_sheet.png"),
        ("backpack", "backpack_sheet.png"),
        ("pelvis", "pelvis_sheet.png"),
        ("upper_arm", "upper_arm_sheet.png"),
        ("upper_arm_far", "upper_arm_far_sheet.png"),
        ("forearm", "forearm_sheet.png"),
        ("forearm_far", "forearm_far_sheet.png"),
        ("weapon", "weapon_sheet.png"),
        ("thigh", "thigh_sheet.png"),
        ("thigh_far", "thigh_far_sheet.png"),
        ("shin_boot", "shin_boot_sheet.png"),
        ("shin_boot_far", "shin_boot_far_sheet.png")
    ]

    meta_out = {}
    audit_records = []
    for key, fname in order:
        out_path = os.path.join(PARTS_OUT_DIR, fname)
        meta = pack_5x1_sheet(collections[key], out_path)
        meta_out[key] = meta
        audit_records.append((key, out_path, meta))
        print(f"SAVED {fname}: cell={meta['cell_w']}x{meta['cell_h']} sheet={meta['sheet_w']}x{meta['sheet_h']} pivot={meta['pivot_px']} offset={meta['godot_offset']}")

    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta_out, f, indent=2)

    build_audit_preview(audit_records, AUDIT_PATH)
    print(f"AUDIT_SAVED -> {AUDIT_PATH}")


if __name__ == "__main__":
    main()
