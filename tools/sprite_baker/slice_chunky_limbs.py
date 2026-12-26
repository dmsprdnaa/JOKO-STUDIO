"""
Chunky EthrA Limb Slicer & Anti-Mixel Normalizer
Slices 4 chunky reference sheets in res://assets/reference/:
  - arms_chunky_sheet.jpeg (5x2)       -> upper_arm_sheet.png, forearm_sheet.png (+ _far)
  - pelvis_thigh_chunky_sheet.jpeg (5x2)-> pelvis_sheet.png, thigh_sheet.png (+ _far)
  - shin_boot_chunky_sheet.jpeg (5x2)   -> shin_only_sheet.png, boot_sheet.png (+ _far)
  - legs_walk_SN_chunky_sheet.jpeg (4x2)-> legs_walk_S_sheet.png, legs_walk_N_sheet.png

Every scale factor is calibrated against torso_sheet.png waist width & player_parts_master.png
chunky proportions (~32-36% leg ratio, uniform pixel density at world pixel_size=0.017m, 0 mixels).
Exports res://assets/sprites/player/chunky_parts_audit.png (4x zoom) with magenta (+) pivots & green (+) tips.
"""

from collections import deque
import json
import math
import os
import numpy as np
from PIL import Image, ImageDraw

ROOT_GAME2 = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
REF_DIR = os.path.join(ROOT_GAME2, "assets", "reference")
PARTS_OUT_DIR = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "parts")
AUDIT_PATH = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "chunky_parts_audit.png")
META_PATH = os.path.join(PARTS_OUT_DIR, "parts_meta.json")

COL_PANTS_SEAM = np.array([38, 40, 43, 255], dtype=np.uint8)       # #26282B
COL_UARM_SEAM = np.array([217, 155, 108, 255], dtype=np.uint8)     # #D99B6C
COL_FARM_SEAM = np.array([229, 172, 126, 255], dtype=np.uint8)     # #E5AC7E

# Calibrated downscale factors against torso_sheet.png (~27px hip/waist, armhole ~11px) & legs_walk ~35-36px total leg height
SCALES = {
    "upper_arm": 0.052,     # -> 10-12 x 19 px (matches torso armhole & master ~10px width)
    "forearm": 0.052,       # -> 8-9 x 19 px
    "pelvis": 0.096,        # -> 26,25,19,25,27 x 18 px (exact match to torso waist & legs_walk_S/N)
    "thigh": 0.072,         # -> 10-11 x 17 px (matches legs_walk_S thigh width ~10.5px)
    "shin_only": 0.054,     # -> 9-10 x 13 px (heavy 21px block ref -> unified chunky pixel size)
    "boot": 0.054,          # -> 9-12 x 10 px (sole matches ~9.5-10px in legs_walk_S)
    "legs_walk_S": 0.071,   # -> 27 x 36 px (~35% total leg height)
    "legs_walk_N": 0.071,   # -> 27 x 37 px (symmetric alternating [0, 1, 2, 3])
}


def ensure_ref_gdignore():
    os.makedirs(REF_DIR, exist_ok=True)
    gd = os.path.join(REF_DIR, ".gdignore")
    if not os.path.exists(gd):
        with open(gd, "w", encoding="utf-8") as f:
            f.write("")


def flood_remove_outer_white(arr_rgb: np.ndarray, thresh: int = 238) -> np.ndarray:
    """Flood-fills outer background (#FFFFFF / near-white connected to borders) -> transparent."""
    h, w = arr_rgb.shape[:2]
    out = np.dstack([arr_rgb, np.full((h, w), 255, dtype=np.uint8)])
    is_bg = (arr_rgb[:, :, 0] >= thresh) & (arr_rgb[:, :, 1] >= thresh) & (arr_rgb[:, :, 2] >= thresh)
    vis = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if is_bg[0, x]:
            vis[0, x] = True
            q.append((0, x))
        if is_bg[h - 1, x] and not vis[h - 1, x]:
            vis[h - 1, x] = True
            q.append((h - 1, x))
    for y in range(h):
        if is_bg[y, 0] and not vis[y, 0]:
            vis[y, 0] = True
            q.append((y, 0))
        if is_bg[y, w - 1] and not vis[y, w - 1]:
            vis[y, w - 1] = True
            q.append((y, w - 1))
    while q:
        cy, cx = q.popleft()
        out[cy, cx] = [0, 0, 0, 0]
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not vis[ny, nx] and is_bg[ny, nx]:
                vis[ny, nx] = True
                q.append((ny, nx))
    return out


def remove_detached_specks(arr: np.ndarray, min_pixels: int = 12) -> np.ndarray:
    """Keep only main connected body of each part, removing stray corner JPEG compression specks."""
    h, w = arr.shape[:2]
    fg = arr[:, :, 3] > 0
    vis = np.zeros((h, w), dtype=bool)
    comps = []
    for y in range(h):
        for x in range(w):
            if fg[y, x] and not vis[y, x]:
                q = deque([(y, x)])
                vis[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for dy in (-1, 0, 1):
                        for dx in (-1, 0, 1):
                            if dy == 0 and dx == 0:
                                continue
                            ny, nx = cy + dy, cx + dx
                            if 0 <= ny < h and 0 <= nx < w and fg[ny, nx] and not vis[ny, nx]:
                                vis[ny, nx] = True
                                q.append((ny, nx))
                comps.append(pts)
    if not comps:
        return arr
    out = arr.copy()
    largest_len = max(len(c) for c in comps)
    keep_thresh = max(min_pixels, int(largest_len * 0.15))
    for pts in comps:
        if len(pts) < keep_thresh:
            for cy, cx in pts:
                out[cy, cx] = [0, 0, 0, 0]
    return out


def strip_jpeg_white_fringe(arr: np.ndarray) -> np.ndarray:
    """Removes outer pale JPEG anti-alias halo pixels touching transparent bg."""
    out = remove_detached_specks(arr)
    h, w = out.shape[:2]
    for _ in range(2):
        fg = out[:, :, 3] > 0
        to_clear = []
        for y in range(h):
            for x in range(w):
                if not fg[y, x]:
                    continue
                r, g, b = int(out[y, x, 0]), int(out[y, x, 1]), int(out[y, x, 2])
                mx, mn = max(r, g, b), min(r, g, b)
                if r >= 135 and g >= 135 and b >= 135 and (mx - mn) < 24:
                    adj_bg = False
                    for ny, nx in ((y - 1, x), (y + 1, x), (y, x - 1), (y, x + 1)):
                        if not (0 <= ny < h and 0 <= nx < w) or not fg[ny, nx]:
                            adj_bg = True
                            break
                    if adj_bg:
                        to_clear.append((y, x))
        if not to_clear:
            break
        for y, x in to_clear:
            out[y, x] = [0, 0, 0, 0]
    return remove_detached_specks(out)


def extract_scaled_cells(filename: str, ncols: int, nrows: int, row_scales: list[float]) -> list[list[np.ndarray]]:
    path = os.path.join(REF_DIR, filename)
    im = Image.open(path).convert("RGB")
    arr = np.array(im)
    cw = im.width // ncols
    ch = im.height // nrows
    rows_out = []
    for r in range(nrows):
        sc = row_scales[r]
        cols_out = []
        for c in range(ncols):
            raw_cell = arr[r * ch:(r + 1) * ch, c * cw:(c + 1) * cw]
            rgba = flood_remove_outer_white(raw_cell, thresh=236)
            fg = rgba[:, :, 3] > 0
            ys, xs = np.where(fg)
            cropped = rgba[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
            nh = max(1, int(round(cropped.shape[0] * sc)))
            nw = max(1, int(round(cropped.shape[1] * sc)))
            resized = Image.fromarray(cropped, "RGBA").resize((nw, nh), Image.NEAREST)
            r_arr = np.array(resized)
            r_arr[r_arr[:, :, 3] < 128] = [0, 0, 0, 0]
            r_arr[r_arr[:, :, 3] >= 128, 3] = 255
            r_arr = strip_jpeg_white_fringe(r_arr)
            # Tight re-crop
            fg2 = r_arr[:, :, 3] > 0
            ys2, xs2 = np.where(fg2)
            r_arr = r_arr[int(ys2.min()):int(ys2.max()) + 1, int(xs2.min()):int(xs2.max()) + 1]
            cols_out.append(r_arr)
        rows_out.append(cols_out)
    return rows_out


def is_dark_outline(rgb: np.ndarray, lum_thresh: float = 54.0) -> np.ndarray:
    lum = rgb[:, :, 0].astype(float) * 0.299 + rgb[:, :, 1].astype(float) * 0.587 + rgb[:, :, 2].astype(float) * 0.114
    return lum < lum_thresh


def recolor_upper_arm_bottom_seam(patch: np.ndarray) -> np.ndarray:
    """Recolor bottom edge dark outline of the skin elbow dome to #D99B6C (leave sleeve outlines intact)."""
    out = patch.copy()
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    dark = is_dark_outline(out[:, :, :3], 70.0) & fg
    for x in range(w):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) == 0:
            continue
        bot_y = int(col_fg[-1])
        # Recolor bottom outline pixels on bottom elbow skin curve (bottom ~30% of sprite height)
        for dy in range(3):
            y = bot_y - dy
            if y >= int(h * 0.68) and fg[y, x] and dark[y, x]:
                # Verify it's actually skin-dome area (check warm neighbor above)
                has_warm = False
                for sy in range(max(0, y - 4), y):
                    if fg[sy, x] and int(out[sy, x, 0]) > int(out[sy, x, 2]) + 25:
                        has_warm = True
                        break
                if has_warm or (y >= h - 2):
                    out[y, x] = COL_UARM_SEAM
    return out


def recolor_forearm_top_seam(patch: np.ndarray) -> np.ndarray:
    """Recolor 1px dark outline at top elbow skin dome of forearm to #E5AC7E."""
    out = patch.copy()
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    dark = is_dark_outline(out[:, :, :3], 72.0) & fg
    for x in range(w):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) == 0:
            continue
        top_y = int(col_fg[0])
        for dy in range(2):
            y = top_y + dy
            if y <= int(h * 0.34) and fg[y, x] and dark[y, x]:
                out[y, x] = COL_FARM_SEAM
    return out


def recolor_top_waist_outline(patch: np.ndarray, col: np.ndarray = COL_PANTS_SEAM) -> np.ndarray:
    """Recolor top 1-2px rim outline along waist to trousers charcoal #26282B."""
    out = patch.copy()
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    dark = is_dark_outline(out[:, :, :3], 42.0) & fg
    for x in range(w):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) == 0:
            continue
        top_y = int(col_fg[0])
        for dy in range(2):
            y = top_y + dy
            if y < min(h, top_y + 2) and y <= 4 and fg[y, x] and dark[y, x]:
                out[y, x] = col
    return out


def recolor_pelvis_seams(patch: np.ndarray) -> np.ndarray:
    """Recolor top waist rim & bottom thigh-socket curve to #26282B (keep vertical side outlines)."""
    out = recolor_top_waist_outline(patch, COL_PANTS_SEAM)
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    dark = is_dark_outline(out[:, :, :3], 42.0) & fg
    for x in range(1, w - 1):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) == 0:
            continue
        bot_y = int(col_fg[-1])
        if bot_y >= h // 2:
            for dy in range(2):
                y = bot_y - dy
                if y >= 0 and fg[y, x] and dark[y, x]:
                    # Keep outer leftmost/rightmost hip silhouette borders darker
                    if 2 <= x <= w - 3:
                        out[y, x] = COL_PANTS_SEAM
    return out


def recolor_horizontal_ends_pants(patch: np.ndarray) -> np.ndarray:
    """Recolor top & bottom horizontal outlines to #26282B, leaving left/right vertical outlines intact."""
    out = patch.copy()
    h, w = out.shape[:2]
    fg = out[:, :, 3] > 0
    dark = is_dark_outline(out[:, :, :3], 44.0) & fg
    for x in range(w):
        col_fg = np.where(fg[:, x])[0]
        if len(col_fg) == 0:
            continue
        top_y, bot_y = int(col_fg[0]), int(col_fg[-1])
        # Avoid recoloring outer side edges (keep left/right outlines!)
        has_left = (x > 0) and fg[top_y, x - 1]
        has_right = (x < w - 1) and fg[top_y, x + 1]
        if has_left and has_right:
            for dy in range(2):
                if top_y + dy < h and dark[top_y + dy, x]:
                    out[top_y + dy, x] = COL_PANTS_SEAM
        has_left_b = (x > 0) and fg[bot_y, x - 1]
        has_right_b = (x < w - 1) and fg[bot_y, x + 1]
        if has_left_b and has_right_b:
            for dy in range(2):
                if bot_y - dy >= 0 and dark[bot_y - dy, x]:
                    out[bot_y - dy, x] = COL_PANTS_SEAM
    return out


def darken_patch(patch: np.ndarray, factor: float = 0.74) -> np.ndarray:
    out = patch.copy()
    fg = out[:, :, 3] > 0
    rgb = out[:, :, :3].astype(np.float32)
    lum = rgb[:, :, 0] * 0.299 + rgb[:, :, 1] * 0.587 + rgb[:, :, 2] * 0.114
    fill_mask = fg & (lum > 34.0)
    rgb[fill_mask] = np.clip(np.round(rgb[fill_mask] * factor), 18, 255)
    out[:, :, :3] = rgb.astype(np.uint8)
    return out


def measure_limb_axis(patch: np.ndarray, top_frac: float, bot_frac: float, col_idx: int, is_forearm: bool = False):
    """Measure pixel center near top joint, pixel center near tip/fist, length px, and screen deg."""
    h, w = patch.shape[:2]
    fg = patch[:, :, 3] > 0
    y_top = min(h - 1, max(0, int(round(h * top_frac))))
    y_bot = min(h - 1, max(0, int(round(h * bot_frac))))

    # Find horizontal midpoint at y_top and y_bot
    xs_top = np.where(fg[max(0, y_top - 1):min(h, y_top + 2), :])[1]
    xs_bot = np.where(fg[max(0, y_bot - 1):min(h, y_bot + 2), :])[1]
    px = float(np.mean(xs_top)) if len(xs_top) else w * 0.5
    tx = float(np.mean(xs_bot)) if len(xs_bot) else w * 0.5

    if is_forearm and col_idx in (1, 2, 3):
        # Fist center excluding protruding thumb on right edge: slightly inward ~0.6px on SE/E
        ys_fist = np.where(fg[int(h * 0.65):, :])[0] + int(h * 0.65)
        if len(ys_fist):
            y_bot = int(round(np.mean(ys_fist)))
            row_xs = np.where(fg[y_bot, :])[0]
            if len(row_xs):
                tx = float(row_xs.min() + (row_xs.max() - row_xs.min()) * 0.48)

    dx = tx - px
    dy_down = float(y_bot - y_top)  # positive downward in image
    length_px = math.hypot(dx, dy_down)
    # Screen coordinates: +X right, +Y UP -> dy_up = -dy_down
    screen_deg = math.degrees(math.atan2(-dy_down, dx))
    return (round(px), y_top), (round(tx), y_bot), round(length_px, 2), round(screen_deg, 2)


def measure_boot_pivot_tip(patch: np.ndarray):
    """Set pivot at center of top ankle collar opening (~2px below rim) so shin tucks cleanly inside boot."""
    h, w = patch.shape[:2]
    fg = patch[:, :, 3] > 0
    # Top 3 rows collar opening center
    top_xs = np.where(fg[0:min(h, 4), :])[1]
    px = int(round(np.mean(top_xs))) if len(top_xs) else w // 2
    py = 2  # ~2px inside collar rim so shin tucks 2px inside!
    # Bottom sole line
    ys = np.where(fg)[0]
    bot_y = int(ys.max())
    sole_xs = np.where(fg[bot_y, :])[0]
    tx = int(round(np.mean(sole_xs))) if len(sole_xs) else px
    sole_px = float(bot_y - py)
    return (px, py), (tx, bot_y), round(sole_px, 2)


def pack_uniform_sheet(patches_and_pivots, cell_w: int, cell_h: int, pivot_xy: tuple[int, int]):
    n = len(patches_and_pivots)
    sheet = np.zeros((cell_h, cell_w * n, 4), dtype=np.uint8)
    px_t, py_t = pivot_xy
    tips = []
    for i, (patch, p_local, tip_local) in enumerate(patches_and_pivots):
        ph, pw = patch.shape[:2]
        ox = i * cell_w + (px_t - p_local[0])
        oy = py_t - p_local[1]
        for y in range(ph):
            for x in range(pw):
                if patch[y, x, 3] > 0:
                    dx, dy = ox + x, oy + y
                    if 0 <= dy < cell_h and i * cell_w <= dx < (i + 1) * cell_w:
                        sheet[dy, dx] = patch[y, x]
        tips.append((px_t + (tip_local[0] - p_local[0]), py_t + (tip_local[1] - p_local[1])))
    return sheet, tips


def save_sheet(arr: np.ndarray, filename: str) -> str:
    os.makedirs(PARTS_OUT_DIR, exist_ok=True)
    path = os.path.join(PARTS_OUT_DIR, filename)
    Image.fromarray(arr, "RGBA").save(path)
    return path


def draw_cross(draw: ImageDraw.ImageDraw, cx: int, cy: int, color: tuple, arm: int = 4):
    draw.line([(cx - arm, cy), (cx + arm, cy)], fill=color, width=1)
    draw.line([(cx, cy - arm), (cx, cy + arm)], fill=color, width=1)


def main():
    ensure_ref_gdignore()

    # 1. Extract all 4 chunky sheets with calibrated scales
    arms_rows = extract_scaled_cells("arms_chunky_sheet.jpeg", 5, 2, [SCALES["upper_arm"], SCALES["forearm"]])
    pt_rows = extract_scaled_cells("pelvis_thigh_chunky_sheet.jpeg", 5, 2, [SCALES["pelvis"], SCALES["thigh"]])
    sb_rows = extract_scaled_cells("shin_boot_chunky_sheet.jpeg", 5, 2, [SCALES["shin_only"], SCALES["boot"]])
    walk_rows = extract_scaled_cells("legs_walk_SN_chunky_sheet.jpeg", 4, 2, [SCALES["legs_walk_S"], SCALES["legs_walk_N"]])

    # 2. Clean seams + collect pivots & tips
    uarm_items, farm_items, pelvis_items, thigh_items, shin_items, boot_items = [], [], [], [], [], []
    uarm_lens, uarm_degs, farm_lens, farm_degs, boot_sole_px = [], [], [], [], []
    thigh_lens, shin_lens = [], []

    for c in range(5):
        ua = recolor_upper_arm_bottom_seam(arms_rows[0][c])
        p_ua, t_ua, l_ua, deg_ua = measure_limb_axis(ua, 0.22, 0.84, c, False)
        uarm_items.append((ua, p_ua, t_ua))
        uarm_lens.append(l_ua); uarm_degs.append(deg_ua)

        fa = recolor_forearm_top_seam(arms_rows[1][c])
        p_fa, t_fa, l_fa, deg_fa = measure_limb_axis(fa, 0.16, 0.82, c, True)
        farm_items.append((fa, p_fa, t_fa))
        farm_lens.append(l_fa); farm_degs.append(deg_fa)

        pel = recolor_pelvis_seams(pt_rows[0][c])
        p_pel, t_pel, _, _ = measure_limb_axis(pel, 0.30, 0.85, c, False)
        pelvis_items.append((pel, p_pel, t_pel))

        th = recolor_horizontal_ends_pants(pt_rows[1][c])
        p_th, t_th, l_th, _ = measure_limb_axis(th, 0.20, 0.86, c, False)
        thigh_items.append((th, p_th, t_th))
        thigh_lens.append(l_th)

        sh = recolor_horizontal_ends_pants(sb_rows[0][c])
        p_sh, t_sh, l_sh, _ = measure_limb_axis(sh, 0.18, 0.88, c, False)
        shin_items.append((sh, p_sh, t_sh))
        shin_lens.append(l_sh)

        bt = sb_rows[1][c]
        p_bt, t_bt, l_bt = measure_boot_pivot_tip(bt)
        boot_items.append((bt, p_bt, t_bt))
        boot_sole_px.append(l_bt)

    # Walk S & Walk N (4 frames each, top waist seam recolored, ground sole aligned to standing frame)
    walk_s_items, walk_n_items = [], []
    # Reference baseline waist-to-sole height from standing modular combo (pelvis + thigh + shin + boot):
    # pelvis top = 5px above hip; bottom = hip - 11(thigh) - 10(shin) - 8(boot) = hip - 29 => 34-36px tall!
    for c in range(4):
        ws = recolor_top_waist_outline(walk_rows[0][c], COL_PANTS_SEAM)
        # Pivot at hip center (~6px below top waist rim)
        wsh, wsw = ws.shape[:2]
        top_fg = np.where((ws[:, :, 3] > 0).any(axis=1))[0]
        y_waist = int(top_fg[0])
        ys_ws = np.where(ws[:, :, 3] > 0)[0]
        walk_s_items.append((ws, (wsw // 2, y_waist + 6), (wsw // 2, int(ys_ws.max()))))

        wn = recolor_top_waist_outline(walk_rows[1][c], COL_PANTS_SEAM)
        wnh, wnw = wn.shape[:2]
        ys_wn = np.where(wn[:, :, 3] > 0)[0]
        y_waist_n = int(ys_wn[0])
        walk_n_items.append((wn, (wnw // 2, y_waist_n + 6), (wnw // 2, int(ys_wn.max()))))

    # 3. Pack sheets with symmetric Godot Sprite3D offset=(0, cell_h/2 - py) -> clean half-pixel integers
    specs = {
        "upper_arm":  (uarm_items,  16, 22, (8, 4)),    # offset (0, -7)
        "forearm":    (farm_items,  14, 22, (7, 3)),    # offset (0, -8)
        "pelvis":     (pelvis_items, 30, 20, (15, 6)),  # offset (0, -4)
        "thigh":      (thigh_items, 14, 20, (7, 3)),    # offset (0, -7)
        "shin_only":  (shin_items,  14, 16, (7, 3)),    # offset (0, -5)
        "boot":       (boot_items,  16, 14, (8, 3)),    # offset (0, -4)
        "legs_walk_S": (walk_s_items, 30, 40, (15, 6)), # offset (0, -14)
        "legs_walk_N": (walk_n_items, 30, 42, (15, 6)), # offset (0, -15)
    }

    sheets = {}
    tips_map = {}
    for name, (items, cw, ch, piv) in specs.items():
        sh, tips = pack_uniform_sheet(items, cw, ch, piv)
        sheets[name] = sh
        tips_map[name] = tips
        save_sheet(sh, f"{name}_sheet.png")
        if name in ("upper_arm", "forearm", "thigh", "shin_only", "boot"):
            save_sheet(darken_patch(sh, 0.74), f"{name}_far_sheet.png")

    # 4. Measure pixel dimensions of all active parts vs torso_sheet.png for metadata & report
    existing_parts = {}
    for fn, nc in [("head_sheet.png", 5), ("torso_sheet.png", 5), ("backpack_sheet.png", 5), ("weapon_sheet.png", 5)]:
        im = Image.open(os.path.join(PARTS_OUT_DIR, fn)).convert("RGBA")
        existing_parts[fn] = np.array(im)

    def bbox_dims(sh: np.ndarray, ncols: int):
        cw = sh.shape[1] // ncols
        out = []
        for i in range(ncols):
            sub = sh[:, i * cw:(i + 1) * cw]
            ys, xs = np.where(sub[:, :, 3] > 0)
            out.append((int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)))
        return out

    dims_report = {
        "torso_sheet": bbox_dims(existing_parts["torso_sheet.png"], 5),
        "head_sheet": bbox_dims(existing_parts["head_sheet.png"], 5),
        "backpack_sheet": bbox_dims(existing_parts["backpack_sheet.png"], 5),
        "weapon_sheet": bbox_dims(existing_parts["weapon_sheet.png"], 5),
        "upper_arm_sheet": bbox_dims(sheets["upper_arm"], 5),
        "forearm_sheet": bbox_dims(sheets["forearm"], 5),
        "pelvis_sheet": bbox_dims(sheets["pelvis"], 5),
        "thigh_sheet": bbox_dims(sheets["thigh"], 5),
        "shin_only_sheet": bbox_dims(sheets["shin_only"], 5),
        "boot_sheet": bbox_dims(sheets["boot"], 5),
        "legs_walk_S_sheet": bbox_dims(sheets["legs_walk_S"], 4),
        "legs_walk_N_sheet": bbox_dims(sheets["legs_walk_N"], 4),
    }

    # 5. Build chunky_parts_audit.png (4x zoom) with head/torso/backpack alongside new parts + assembled preview!
    ZOOM = 4
    rows_to_draw = [
        ("head (existing)", existing_parts["head_sheet.png"], 5, None, None),
        ("torso (existing)", existing_parts["torso_sheet.png"], 5, None, None),
        ("backpack (existing)", existing_parts["backpack_sheet.png"], 5, None, None),
        ("upper_arm (0.052)", sheets["upper_arm"], 5, (8, 4), tips_map["upper_arm"]),
        ("forearm (0.052)", sheets["forearm"], 5, (7, 3), tips_map["forearm"]),
        ("pelvis (0.096)", sheets["pelvis"], 5, (15, 6), tips_map["pelvis"]),
        ("thigh (0.072)", sheets["thigh"], 5, (7, 3), tips_map["thigh"]),
        ("shin_only (0.054)", sheets["shin_only"], 5, (7, 3), tips_map["shin_only"]),
        ("boot (0.054)", sheets["boot"], 5, (8, 3), tips_map["boot"]),
        ("legs_walk_S (0.071)", sheets["legs_walk_S"], 4, (15, 6), tips_map["legs_walk_S"]),
        ("legs_walk_N (0.071)", sheets["legs_walk_N"], 4, (15, 6), tips_map["legs_walk_N"]),
    ]

    # Assembled preview strip (S, SE, E, NE, N + S Walk) in native 1x canvas before 4x scaling
    asm_w, asm_h = 260, 108
    asm = Image.new("RGBA", (asm_w, asm_h), (28, 30, 36, 255))
    # Stack S(0), SE(1), E(2), NE(3), N(4) modular + WalkS[0]
    def paste_centered(dst: Image.Image, sheet_arr: np.ndarray, ncols: int, col: int, px_piv: int, py_piv: int, tx: int, ty: int):
        cw = sheet_arr.shape[1] // ncols
        sub = sheet_arr[:, col * cw:(col + 1) * cw]
        im_c = Image.fromarray(sub, "RGBA")
        dst.alpha_composite(im_c, (tx - px_piv, ty - py_piv))

    t_sh = existing_parts["torso_sheet.png"]
    h_sh = existing_parts["head_sheet.png"]
    b_sh = existing_parts["backpack_sheet.png"]
    for idx in range(5):
        cx = 22 + idx * 42
        base_hip_y = 66
        # Backpack behind torso for S/SE/E, in front for NE/N
        if idx in (0, 1, 2):
            paste_centered(asm, b_sh, 5, idx, 17, 25, cx + (-4 if idx == 2 else 0), base_hip_y - 2)
        # Far/back legs -> pelvis -> torso -> head
        dx_hip = 6 if idx in (0, 4) else (3 if idx in (1, 3) else 0)
        # Left & right legs
        for sgn in (-1, 1):
            hx = cx + sgn * dx_hip
            paste_centered(asm, sheets["boot"], 5, idx, 8, 3, hx, base_hip_y + 22)
            paste_centered(asm, sheets["shin_only"], 5, idx, 7, 3, hx, base_hip_y + 13)
            paste_centered(asm, sheets["thigh"], 5, idx, 7, 3, hx, base_hip_y + 1)
        paste_centered(asm, sheets["pelvis"], 5, idx, 15, 6, cx, base_hip_y)
        paste_centered(asm, t_sh, 5, idx, 18, 35, cx, base_hip_y - 2)
        paste_centered(asm, h_sh, 5, idx, 20, 32, cx, base_hip_y - 31)
        if idx in (3, 4):
            paste_centered(asm, b_sh, 5, idx, 17, 25, cx, base_hip_y - 2)
        # Near arm preview at E/SE/S
        shx = cx + (10 if idx in (0, 4) else 0)
        paste_centered(asm, sheets["upper_arm"], 5, idx, 8, 4, shx, base_hip_y - 28)
        paste_centered(asm, sheets["forearm"], 5, idx, 7, 3, shx, base_hip_y - 16)

    # 6th slot: Torso + Head + Walk S frame 0 side-by-side comparison!
    cx_w = 22 + 5 * 42
    paste_centered(asm, sheets["legs_walk_S"], 4, 0, 15, 6, cx_w, 66)
    paste_centered(asm, t_sh, 5, 0, 18, 35, cx_w, 64)
    paste_centered(asm, h_sh, 5, 0, 20, 32, cx_w, 34)

    max_w_px = max(max(sh.shape[1] for _, sh, _, _, _ in rows_to_draw), asm_w)
    label_w = 190
    pad_y = 10
    total_h = sum(sh.shape[0] * ZOOM + pad_y for _, sh, _, _, _ in rows_to_draw) + asm_h * ZOOM + 40
    canvas = Image.new("RGBA", (label_w + max_w_px * ZOOM + 24, total_h), (26, 28, 34, 255))
    draw = ImageDraw.Draw(canvas)

    cur_y = 10
    for label, sh, nc, piv, tips in rows_to_draw:
        sh_im = Image.fromarray(sh, "RGBA").resize((sh.shape[1] * ZOOM, sh.shape[0] * ZOOM), Image.NEAREST)
        canvas.alpha_composite(sh_im, (label_w, cur_y))
        cw = sh.shape[1] // nc
        ch = sh.shape[0]
        draw.text((10, cur_y + 4), f"{label}\n{cw}x{ch} ({nc}x1)", fill=(235, 240, 245))
        for i in range(nc):
            x0 = label_w + i * cw * ZOOM
            draw.rectangle([x0, cur_y, x0 + cw * ZOOM - 1, cur_y + ch * ZOOM - 1], outline=(70, 75, 90, 180))
            if piv is not None:
                px_c = x0 + piv[0] * ZOOM + ZOOM // 2
                py_c = cur_y + piv[1] * ZOOM + ZOOM // 2
                draw_cross(draw, px_c, py_c, (255, 60, 220, 255), arm=5)
            if tips is not None:
                tx_c = label_w + (i * cw + tips[i][0]) * ZOOM + ZOOM // 2
                ty_c = cur_y + tips[i][1] * ZOOM + ZOOM // 2
                draw_cross(draw, tx_c, ty_c, (60, 255, 110, 255), arm=5)
        cur_y += ch * ZOOM + pad_y

    draw.text((10, cur_y + 10), "ASSEMBLED 1:1\nCHUNKY CHECK\nS SE E NE N WalkS", fill=(255, 235, 120))
    asm_up = asm.resize((asm_w * ZOOM, asm_h * ZOOM), Image.NEAREST)
    canvas.alpha_composite(asm_up, (label_w, cur_y))
    canvas.save(AUDIT_PATH)

    meta = {
        "scales": SCALES,
        "world_pixel_size_m": 0.017,
        "walk_n_order": [0, 1, 2, 3],
        "upper_arm_len_px": uarm_lens,
        "upper_arm_screen_deg": uarm_degs,
        "forearm_len_px": farm_lens,
        "forearm_screen_deg": farm_degs,
        "thigh_len_px": thigh_lens,
        "shin_len_px": shin_lens,
        "boot_sole_px": boot_sole_px,
        "dims_px": dims_report,
        "specs": {k: {"cell": [v[1], v[2]], "pivot": v[3], "godot_offset": [0.0, v[3][1] - v[2] * 0.5]} for k, v in specs.items()},
    }
    with open(META_PATH, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    print("SAVED_AUDIT:", AUDIT_PATH)
    print("UPPER_ARM_LEN_PX:", uarm_lens, "AVG:", round(float(np.mean(uarm_lens)), 2))
    print("UPPER_ARM_DEG:", uarm_degs)
    print("FOREARM_LEN_PX:", farm_lens, "AVG:", round(float(np.mean(farm_lens)), 2))
    print("FOREARM_DEG:", farm_degs)
    print("THIGH_LEN_PX:", thigh_lens, "SHIN_LEN_PX:", shin_lens, "BOOT_SOLE_PX:", boot_sole_px)
    print("DIMS_REPORT:")
    for k, v in dims_report.items():
        print(f"  {k}: {v}")


if __name__ == "__main__":
    main()
