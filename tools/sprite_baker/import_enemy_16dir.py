#!/usr/bin/env python3
"""
Generic 16-DIR Modular Enemy Sprite Sheet Baker (Team CLI).
Usage:
    python import_enemy_16dir.py --enemy trident_ghoul [--mode armed_biped] [--scale 1.0]

Reads staging sheets from:
    res://assets/sprites/enemies/<enemy>/draft_16dir/<part>_9_ai_source.{png,jpeg,jpg}
Outputs crisp lossless pixel-art sheets (`9 cols x 1 row`) + weapon sprite to:
    res://assets/sprites/enemies/<enemy>/parts_16dir/<part>_9_sheet.png
and a 4x zoom audit sheet to:
    res://assets/sprites/enemies/<enemy>/draft_16dir/<enemy>_9angle_final.png
"""

import argparse
import json
import shutil
from collections import Counter, deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
ENEMIES_ASSET_ROOT = ROOT / "assets" / "sprites" / "enemies"
COL_LABELS_9 = ["S", "SSE", "SE", "ESE", "E", "ENE", "NE", "NNE", "N"]

# Native pixel specs calibrated to Player16 (MODULAR_PIXEL_SIZE = 0.017, standing ~1.48 m).
PART_SPECS_ARMED_BIPED = {
    "head":     {"cell": (34, 34), "target_h": 28, "anchor": "bottom", "far_copy": False},
    "torso":    {"cell": (46, 40), "target_h": 35, "anchor": "bottom", "far_copy": False},
    "pelvis":   {"cell": (36, 30), "target_h": 23, "anchor": "top",    "far_copy": False},
    "pauldron": {"cell": (40, 34), "target_h": 28, "anchor": "bottom", "far_copy": False},
    "arms":     {"cell": (44, 38), "target_h": 32, "anchor": "top",    "far_copy": True},
    "legs":     {"cell": (42, 38), "target_h": 34, "anchor": "bottom", "far_copy": False},
}

PART_SPECS_BIPED = {
    "head":      {"cell": (36, 36), "target_h": 28, "anchor": "bottom", "far_copy": False},
    "torso":     {"cell": (38, 36), "target_h": 28, "anchor": "bottom", "far_copy": False},
    "pelvis":    {"cell": (34, 24), "target_h": 18, "anchor": "bottom", "far_copy": False},
    "upper_arm": {"cell": (28, 28), "target_h": 18, "anchor": "top",    "far_copy": True},
    "forearm":   {"cell": (28, 28), "target_h": 18, "anchor": "top",    "far_copy": True},
    "thigh":     {"cell": (28, 28), "target_h": 18, "anchor": "top",    "far_copy": True},
    "shin_foot": {"cell": (28, 28), "target_h": 18, "anchor": "top",    "far_copy": True},
}


def find_source_file(draft_dir: Path, stem: str) -> Path | None:
    for ext in (".png", ".jpeg", ".jpg", ".webp"):
        p = draft_dir / f"{stem}{ext}"
        if p.exists():
            return p
    return None


def ensure_staging_dir(draft_dir: Path) -> None:
    draft_dir.mkdir(parents=True, exist_ok=True)
    gdignore = draft_dir / ".gdignore"
    if not gdignore.exists():
        gdignore.write_text("", encoding="utf-8")


def edge_remove_background_safe(arr: np.ndarray) -> tuple[np.ndarray, bool]:
    """
    Remove outer canvas background using 4-edge connected flood-fill.
    Supports BOTH bright white PNG backgrounds and near-black JPEG backgrounds (~#101110)
    WITHOUT damaging pure black ink outlines (lum <= 9).
    Returns `(rgba_cleaned, is_dark_bg)`.
    """
    out = arr.copy()
    h, w, _ = out.shape
    a = out[:, :, 3]
    low_a = a < 128
    out[low_a] = (0, 0, 0, 0)

    rgb = out[:, :, :3].astype(np.int32)
    border_px = np.vstack([rgb[0, :], rgb[h - 1, :], rgb[:, 0], rgb[:, w - 1]])
    border_med = np.median(border_px, axis=0)
    border_lum = float(np.mean(border_med))
    is_dark_bg = border_lum <= 42.0

    if is_dark_bg:
        diff = np.max(np.abs(rgb - border_med[None, None, :]), axis=2)
        lum = np.mean(rgb, axis=2)
        # Strictly exclude pure black ink outlines (lum <= 9.0)!
        is_bg_cand = (~low_a) & (diff <= 11) & (lum >= 9.5) & (np.max(rgb, axis=2) <= 30)
    else:
        is_bg_cand = (~low_a) & (rgb[:, :, 0] >= 236) & (rgb[:, :, 1] >= 236) & (rgb[:, :, 2] >= 236)

    bg_cand = low_a | is_bg_cand
    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if bg_cand[0, x] and not visited[0, x]:
            visited[0, x] = True; q.append((0, x))
        if bg_cand[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True; q.append((h - 1, x))
    for y in range(h):
        if bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True; q.append((y, 0))
        if bg_cand[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True; q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        out[cy, cx] = (0, 0, 0, 0)
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))

    # Clear enclosed interior holes matching exact canvas border color (never pure black outline!)
    if is_dark_bg:
        rem_op = out[:, :, 3] >= 128
        rem_rgb = out[:, :, :3].astype(np.int32)
        hole_cand = rem_op & (np.max(np.abs(rem_rgb - border_med[None, None, :]), axis=2) <= 4) & (np.mean(rem_rgb, axis=2) >= 12.0)
        h_vis = np.zeros((h, w), dtype=bool)
        for yy, xx in zip(*np.where(hole_cand)):
            if h_vis[yy, xx]:
                continue
            hq = deque([(int(yy), int(xx))])
            h_vis[yy, xx] = True
            comp = []
            while hq:
                cy, cx = hq.popleft()
                comp.append((cy, cx))
                for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                    if 0 <= ny < h and 0 <= nx < w and not h_vis[ny, nx] and hole_cand[ny, nx]:
                        h_vis[ny, nx] = True
                        hq.append((ny, nx))
            if len(comp) >= 85:
                for py, px in comp:
                    out[py, px] = (0, 0, 0, 0)

    return out, is_dark_bg


def segment_sheet_by_bands_and_labels(arr: np.ndarray) -> tuple[list[tuple[int, int, int, int]], int]:
    """
    Discard upper gold title & `S..N` row labels cleanly by separating vertical density bands.
    Uses `S..N` label cluster X-centers (when present) so 2-arm poses (`S`/`N`) never split apart
    and tight wide torsos never merge. Returns `(9 boxes, residual_gold_text_px)`.
    """
    h, w, _ = arr.shape
    opaque = arr[:, :, 3] >= 128
    row_counts = np.sum(opaque, axis=1)
    nz_rows = np.where(row_counts > 20)[0]
    if len(nz_rows) == 0:
        raise RuntimeError("Sheet has zero opaque foreground rows.")

    rgaps = np.where(np.diff(nz_rows) > 12)[0]
    bands = []
    prev = 0
    for g in list(rgaps) + [len(nz_rows) - 1]:
        y0, y1 = int(nz_rows[prev]), int(nz_rows[g])
        bands.append((y0, y1, y1 - y0 + 1))
        prev = g + 1

    # Tallest band is strictly the 9 sprites row
    spr_band = max(bands, key=lambda b: b[2])
    y0, y1, _ = spr_band

    # Clear stray gold label pixels near top border of sprite band if any
    b_slice = arr[y0 : y1 + 1, :]
    b_rgb = b_slice[:, :, :3].astype(np.int32)
    b_op = b_slice[:, :, 3] >= 128
    gold_mask = b_op & (b_rgb[:, :, 0] >= 175) & (b_rgb[:, :, 1] >= 120) & (b_rgb[:, :, 2] <= 70)
    if np.any(gold_mask):
        g_rows = np.where(np.sum(gold_mask, axis=1) > 0)[0]
        for ry in g_rows:
            if ry < 18:
                arr[y0 + ry, gold_mask[ry]] = (0, 0, 0, 0)

    # Locate the `S..N` label band just above spr_band
    label_centers: list[int] = []
    above_bands = [b for b in bands if b[1] < y0 and b[0] > 200]
    if above_bands:
        ly0, ly1, _ = above_bands[-1]
        l_sub = arr[ly0 : ly1 + 1, :]
        l_rgb = l_sub[:, :, :3].astype(np.int32)
        l_op = l_sub[:, :, 3] >= 128
        l_gold = l_op & (l_rgb[:, :, 0] >= 130) & (l_rgb[:, :, 1] >= 85) & (l_rgb[:, :, 2] <= 75)
        col_l = np.sum(l_gold, axis=0) > 0
        nzx = np.where(col_l)[0]
        if len(nzx) > 0:
            lgaps = np.where(np.diff(nzx) > 35)[0]
            l_prev = 0
            for g in list(lgaps) + [len(nzx) - 1]:
                label_centers.append(int((nzx[l_prev] + nzx[g]) // 2))
                l_prev = g + 1

    opaque = arr[:, :, 3] >= 128
    boxes: list[tuple[int, int, int, int]] = []
    if len(label_centers) == 9:
        bounds = [0] + [int((label_centers[i] + label_centers[i + 1]) // 2) for i in range(8)] + [w - 1]
        for i in range(9):
            bx0, bx1 = bounds[i], bounds[i + 1]
            sub = opaque[y0 : y1 + 1, bx0 : bx1 + 1]
            ys, xs = np.where(sub)
            if len(xs) == 0:
                raise RuntimeError(f"Empty sprite slice in column {i}")
            boxes.append((bx0 + int(xs.min()), y0 + int(ys.min()), bx0 + int(xs.max()), y0 + int(ys.max())))
    else:
        col_counts = np.sum(opaque[y0 : y1 + 1, :], axis=0)
        nz_cols = np.where(col_counts > 0)[0]
        xgaps = np.where(np.diff(nz_cols) > 22)[0]
        prev = 0
        for g in list(xgaps) + [len(nz_cols) - 1]:
            x0, x1 = int(nz_cols[prev]), int(nz_cols[g])
            sub = opaque[y0 : y1 + 1, x0 : x1 + 1]
            ys, xs = np.where(sub)
            if len(xs) > 0:
                boxes.append((x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()), y0 + int(ys.max())))
            prev = g + 1

    if len(boxes) != 9:
        raise RuntimeError(f"Expected 9 sprites across sheet, found {len(boxes)} (labels={len(label_centers)})")

    gold_rem = 0
    for (bx0, by0, bx1, by1) in boxes:
        sub = arr[by0 : by1 + 1, bx0 : bx1 + 1]
        s_rgb = sub[:, :, :3].astype(np.int32)
        s_op = sub[:, :, 3] >= 128
        gm = s_op & (s_rgb[:, :, 0] >= 185) & (s_rgb[:, :, 1] >= 135) & (s_rgb[:, :, 2] <= 65)
        gold_rem += int(np.sum(gm))
    return boxes, gold_rem


def trim_pelvis_femur_legs(crop: np.ndarray) -> np.ndarray:
    """
    Strip lower exposed pale thigh-bone shafts protruding below the tattered waist loincloth
    in pelvis_9_ai_source so Pelvis renders purely as torn waist cloth + hip rim over Legs (zero double legs!).
    """
    out = crop.copy()
    h, w, _ = out.shape
    op = out[:, :, 3] >= 128
    rgb = out[:, :, :3].astype(np.int32)
    cut_y = int(round(h * 0.42))
    # Lower zone: keep neutral dark tattered cloth + enclosed black outline; drop warm pale bone femurs
    lower_op = op[cut_y:, :]
    lower_rgb = rgb[cut_y:, :, :]
    is_warm_bone = lower_op & ((lower_rgb[:, :, 0] - lower_rgb[:, :, 2]) >= 8) & (np.mean(lower_rgb, axis=2) >= 48.0)
    out[cut_y:, :][is_warm_bone] = (0, 0, 0, 0)

    # Prune ALL black outline pixels in the lower zone that are >1px away from kept cloth core or outside cloth X range
    mask = out[:, :, 3] >= 128
    lum = np.mean(out[:, :, :3].astype(np.float32), axis=2)
    cloth_core = mask & (lum >= 24.0)
    # Keep only horizontal X span containing the central loincloth in the lower zone (with small 4px margin)
    ys_c, xs_c = np.where(cloth_core[cut_y:, :])
    if len(xs_c) > 0:
        cx_min = max(0, int(np.percentile(xs_c, 2)) - 4)
        cx_max = min(w - 1, int(np.percentile(xs_c, 98)) + 4)
        out[cut_y:, :cx_min] = (0, 0, 0, 0)
        out[cut_y:, cx_max + 1:] = (0, 0, 0, 0)
        cloth_core[cut_y:, :cx_min] = False
        cloth_core[cut_y:, cx_max + 1:] = False

    near_cloth = cloth_core.copy()
    for dy in range(-2, 3):
        for dx in range(-2, 3):
            if dy == 0 and dx == 0:
                continue
            shifted = np.zeros_like(cloth_core)
            sy0 = max(0, -dy); sy1 = h - max(0, dy)
            sx0 = max(0, -dx); sx1 = w - max(0, dx)
            dy0 = max(0, dy); dy1 = h - max(0, -dy)
            dx0 = max(0, dx); dx1 = w - max(0, -dx)
            shifted[dy0:dy1, dx0:dx1] = cloth_core[sy0:sy1, sx0:sx1]
            near_cloth |= shifted
    out[cut_y:, :][(out[cut_y:, :, 3] >= 128) & (~near_cloth[cut_y:, :])] = (0, 0, 0, 0)

    final_mask = out[:, :, 3] >= 128
    ys, xs = np.where(final_mask)
    if len(xs) > 0:
        out = out[int(ys.min()):int(ys.max()) + 1, int(xs.min()):int(xs.max()) + 1]
    return out


def sample_mode_grid(crop: np.ndarray, target_w: int | None = None, target_h: int | None = None) -> np.ndarray:
    """
    Grid-locked dominant-mode sampling (anti-blur, binary alpha 0/255) that preserves crisp black outlines!
    If a sampling cell has >=28% near-black ink outline pixels (lum <= 14), snap pixel to ink outline so outlines stay unbroken.
    """
    ch, cw, _ = crop.shape
    if target_h is not None:
        scale = float(target_h) / max(1.0, float(ch))
        gh = target_h
        gw = max(6, int(round(cw * scale)))
    elif target_w is not None:
        scale = float(target_w) / max(1.0, float(cw))
        gw = target_w
        gh = max(6, int(round(ch * scale)))
    else:
        raise ValueError("Provide target_w or target_h")

    out = np.zeros((gh, gw, 4), dtype=np.uint8)
    for gy in range(gh):
        fy0 = gy * ch / gh
        fy1 = (gy + 1) * ch / gh
        iy0 = min(ch - 1, max(0, int(round(fy0 + 0.16 * (fy1 - fy0)))))
        iy1 = min(ch, max(iy0 + 1, int(round(fy1 - 0.16 * (fy1 - fy0)))))
        for gx in range(gw):
            fx0 = gx * cw / gw
            fx1 = (gx + 1) * cw / gw
            ix0 = min(cw - 1, max(0, int(round(fx0 + 0.16 * (fx1 - fx0)))))
            ix1 = min(cw, max(ix0 + 1, int(round(fx1 - 0.16 * (fx1 - fx0)))))

            blk = crop[iy0:iy1, ix0:ix1]
            op_mask = blk[:, :, 3] >= 128
            if float(np.mean(op_mask)) < 0.36:
                continue
            opaque_rgb = blk[op_mask][:, :3]
            if len(opaque_rgb) == 0:
                continue
            ink_mask = np.mean(opaque_rgb, axis=1) <= 18.0
            if float(np.mean(ink_mask)) >= 0.28:
                out[gy, gx] = (10, 10, 11, 255)
                continue
            binned = (opaque_rgb // 8) * 8
            counts = Counter(map(tuple, binned.tolist()))
            dom_bin = counts.most_common(1)[0][0]
            match = opaque_rgb[np.all(binned == dom_bin, axis=1)]
            avg_rgb = np.round(np.mean(match, axis=0)).astype(np.uint8)
            out[gy, gx] = (int(avg_rgb[0]), int(avg_rgb[1]), int(avg_rgb[2]), 255)
    return out


def remove_isolated_dust(grid: np.ndarray, min_comp_px: int = 3) -> np.ndarray:
    h, w, _ = grid.shape
    mask = grid[:, :, 3] > 0
    visited = np.zeros((h, w), dtype=bool)
    comps = []
    for y in range(h):
        for x in range(w):
            if mask[y, x] and not visited[y, x]:
                q = deque([(y, x)])
                visited[y, x] = True
                pts = []
                while q:
                    cy, cx = q.popleft()
                    pts.append((cy, cx))
                    for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
                        if 0 <= ny < h and 0 <= nx < w and mask[ny, nx] and not visited[ny, nx]:
                            visited[ny, nx] = True
                            q.append((ny, nx))
                comps.append(pts)
    if not comps:
        return grid
    keep_thresh = min(min_comp_px, max(len(c) for c in comps))
    out = np.zeros_like(grid)
    for c in comps:
        if len(c) >= keep_thresh:
            for py, px in c:
                out[py, px] = grid[py, px]
    return out


def extract_palette(grids: list[np.ndarray], max_colors: int = 30) -> np.ndarray:
    samples = []
    for g in grids:
        op = g[g[:, :, 3] >= 128][:, :3]
        if len(op) > 0:
            samples.append(op)
    if not samples:
        return np.array([[10, 10, 11]], dtype=np.uint8)
    all_rgb = np.vstack(samples)
    strip = Image.fromarray(all_rgb.reshape(1, -1, 3), mode="RGB")
    q = strip.quantize(colors=max_colors - 1, method=Image.Quantize.MEDIANCUT)
    raw_pal = np.array(q.getpalette()[: (max_colors - 1) * 3], dtype=np.uint8).reshape(-1, 3)
    # Lock pure black ink outline explicitly into palette
    ink = np.array([[10, 10, 11]], dtype=np.uint8)
    return np.vstack([ink, raw_pal])


def quantize_cell(grid: np.ndarray, palette: np.ndarray) -> np.ndarray:
    out = grid.copy()
    mask = out[:, :, 3] >= 128
    out[~mask] = (0, 0, 0, 0)
    out[mask, 3] = 255
    if np.any(mask):
        pts = out[mask][:, :3].astype(np.float32)
        ink = np.mean(pts, axis=1) <= 18.0
        pal_f = palette.astype(np.float32)
        dists = np.sum((pts[:, None, :] - pal_f[None, :, :]) ** 2, axis=2)
        nearest = palette[np.argmin(dists, axis=1)]
        nearest[ink] = palette[0]
        out[mask, :3] = nearest
    return out


def darken_cell(grid: np.ndarray, factor: float = 0.74) -> np.ndarray:
    out = grid.copy()
    mask = out[:, :, 3] >= 128
    if np.any(mask):
        rgb = out[mask, :3].astype(np.float32)
        lum = np.mean(rgb, axis=1)
        is_ink = lum <= 18.0
        dark = np.clip(np.round(rgb * factor), 10, 255).astype(np.uint8)
        dark[is_ink] = out[mask, :3][is_ink]
        out[mask, :3] = dark
    return out


def pack_into_cell(sprite: np.ndarray, cw: int, ch: int, anchor: str) -> tuple[np.ndarray, dict]:
    sh, sw, _ = sprite.shape
    if sw > cw:
        trim = sw - cw
        sprite = sprite[:, trim // 2 : trim // 2 + cw]
        sw = cw
    if sh > ch:
        trim = sh - ch
        sprite = sprite[trim // 2 : trim // 2 + ch, :]
        sh = ch

    cell = np.zeros((ch, cw, 4), dtype=np.uint8)
    x0 = (cw - sw) // 2
    if anchor == "top":
        y0 = 1 if (ch - sh) >= 2 else 0
    elif anchor == "bottom":
        y0 = max(0, ch - sh - 1)
    else:
        y0 = (ch - sh) // 2

    cell[y0 : y0 + sh, x0 : x0 + sw] = sprite
    ys, xs = np.where(cell[:, :, 3] > 0)
    bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) > 0 else [0, 0, 0, 0]
    return cell, {"w": sw, "h": sh, "bbox": bbox}


def bake_weapon_sprite(src_path: Path, target_w: int, palette: np.ndarray) -> tuple[np.ndarray, dict] | None:
    arr, _ = edge_remove_background_safe(np.array(Image.open(src_path).convert("RGBA")))
    op = arr[:, :, 3] >= 128
    row_counts = np.sum(op, axis=1)
    nz = np.where(row_counts > 25)[0]
    if len(nz) == 0:
        return None
    rgaps = np.where(np.diff(nz) > 15)[0]
    bands = []
    prev = 0
    for g in list(rgaps) + [len(nz) - 1]:
        y0, y1 = int(nz[prev]), int(nz[g])
        bands.append((y0, y1, y1 - y0 + 1))
        prev = g + 1
    y0, y1, _ = max(bands, key=lambda b: b[2])
    ys, xs = np.where(op[y0 : y1 + 1, :])
    crop = arr[y0 + int(ys.min()) : y0 + int(ys.max()) + 1, int(xs.min()) : int(xs.max()) + 1]
    nat = sample_mode_grid(crop, target_w=target_w)
    nat = remove_isolated_dust(nat, min_comp_px=3)
    q_nat = quantize_cell(nat, palette)
    # Pad cleanly by 2px so filter/edge never clips
    sh, sw, _ = q_nat.shape
    cw = sw + 4
    ch = sh + 4
    cell = np.zeros((ch, cw, 4), dtype=np.uint8)
    cell[2 : 2 + sh, 2 : 2 + sw] = q_nat
    grip_px = [int(round(cw * 0.44)), int(round(ch * 0.50))]
    tip_px = [cw - 3, int(round(ch * 0.50))]
    return cell, {"cell_w": cw, "cell_h": ch, "grip_px": grip_px, "tip_px": tip_px}


def build_audit_sheet(
    enemy_name: str,
    part_sheets: dict[str, list[np.ndarray]],
    weapon_arr: np.ndarray | None,
    out_path: Path,
    zoom: int = 4,
) -> None:
    row_order = [p for p in ["head", "torso", "pauldron", "pelvis", "arms", "legs", "upper_arm", "forearm", "thigh", "shin_foot"] if p in part_sheets]
    cols = 9
    pad = 10
    header_h = 28
    row_heights = [part_sheets[p][0].shape[0] * zoom + 22 for p in row_order]
    cell_ws = [part_sheets[p][0].shape[1] * zoom for p in row_order]
    col_w = max(cell_ws) + 12
    label_w = 110
    weap_h = (weapon_arr.shape[0] * zoom + 26) if weapon_arr is not None else 0

    total_w = max(label_w + cols * col_w + pad * 2, (label_w + weapon_arr.shape[1] * zoom + pad * 2) if weapon_arr is not None else 0)
    total_h = header_h + sum(row_heights) + weap_h + pad * 2
    canvas = Image.new("RGBA", (total_w, total_h), (24, 26, 32, 255))
    draw = ImageDraw.Draw(canvas)

    draw.text((pad, 6), f"{enemy_name.upper()} 16-DIR FINAL AUDIT ({zoom}x NEAREST)", fill=(235, 240, 232, 255))
    for ci, lbl in enumerate(COL_LABELS_9):
        cx = label_w + ci * col_w + col_w // 2 - 8
        draw.text((cx, 6), lbl, fill=(195, 225, 165, 255))

    y_cur = header_h + pad
    for ri, part in enumerate(row_order):
        rh = row_heights[ri]
        draw.text((pad, y_cur + rh // 2 - 8), part, fill=(220, 224, 230, 255))
        for ci in range(cols):
            arr = part_sheets[part][ci]
            sh, sw, _ = arr.shape
            im = Image.fromarray(arr, mode="RGBA").resize((sw * zoom, sh * zoom), Image.Resampling.NEAREST)
            dx = label_w + ci * col_w + (col_w - sw * zoom) // 2
            dy = y_cur + (rh - 18 - sh * zoom) // 2
            draw.rectangle([dx - 1, dy - 1, dx + sw * zoom, dy + sh * zoom], outline=(58, 62, 72, 255), fill=(44, 48, 56, 255))
            canvas.alpha_composite(im, (dx, dy))
        y_cur += rh

    if weapon_arr is not None:
        wh, ww, _ = weapon_arr.shape
        wim = Image.fromarray(weapon_arr, mode="RGBA").resize((ww * zoom, wh * zoom), Image.Resampling.NEAREST)
        draw.text((pad, y_cur + (wh * zoom) // 2 - 6), "trident", fill=(220, 224, 230, 255))
        draw.rectangle([label_w - 1, y_cur - 1, label_w + ww * zoom, y_cur + wh * zoom], outline=(58, 62, 72, 255), fill=(44, 48, 56, 255))
        canvas.alpha_composite(wim, (label_w, y_cur))

    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path)


def bake_enemy(enemy_name: str, mode: str, global_scale: float) -> None:
    enemy_dir = ENEMIES_ASSET_ROOT / enemy_name
    draft_dir = enemy_dir / "draft_16dir"
    parts_dir = enemy_dir / "parts_16dir"
    ensure_staging_dir(draft_dir)
    parts_dir.mkdir(parents=True, exist_ok=True)

    specs = PART_SPECS_ARMED_BIPED if mode == "armed_biped" else PART_SPECS_BIPED
    part_names = list(specs.keys())

    sampled_per_part: dict[str, list[np.ndarray]] = {}
    all_samples: list[np.ndarray] = []
    total_gold_rem = 0

    for part in part_names:
        src_path = find_source_file(draft_dir, f"{part}_9_ai_source")
        if src_path is None:
            print(f"[SKIP] Missing optional source: {part}_9_ai_source.*")
            continue
        arr, is_dark = edge_remove_background_safe(np.array(Image.open(src_path).convert("RGBA")))
        boxes, g_rem = segment_sheet_by_bands_and_labels(arr)
        total_gold_rem += g_rem

        target_h = max(8, int(round(specs[part]["target_h"] * global_scale)))
        cols_nat = []
        for (x0, y0, x1, y1) in boxes:
            crop = arr[y0 : y1 + 1, x0 : x1 + 1]
            if part == "pelvis" and mode == "armed_biped":
                crop = trim_pelvis_femur_legs(crop)
            nat = sample_mode_grid(crop, target_h=target_h)
            nat = remove_isolated_dust(nat, min_comp_px=3)
            cols_nat.append(nat)
            all_samples.append(nat)
        sampled_per_part[part] = cols_nat
        print(f"[{part:10s}] dark_bg={is_dark} seg=9 h={target_h} gold_rem={g_rem} widths={[c.shape[1] for c in cols_nat]}")

    palette = extract_palette(all_samples, max_colors=32)
    print(f"[PALETTE] unified {len(palette)} colors for {enemy_name} (gold_rem_total={total_gold_rem})")

    part_sheets: dict[str, list[np.ndarray]] = {}
    meta: dict = {"enemy": enemy_name, "mode": mode, "scale": global_scale, "parts": {}, "weapon": {}}

    for part, nat_cols in sampled_per_part.items():
        cw, ch = specs[part]["cell"]
        cw = int(round(cw * global_scale))
        ch = int(round(ch * global_scale))
        anchor = specs[part]["anchor"]
        packed_cols = []
        far_cols = []
        part_meta = {"cell_w": cw, "cell_h": ch, "anchor": anchor, "cols": []}

        for idx, nat in enumerate(nat_cols):
            q_nat = quantize_cell(nat, palette)
            cell, info = pack_into_cell(q_nat, cw, ch, anchor)
            packed_cols.append(cell)
            part_meta["cols"].append({"label": COL_LABELS_9[idx], **info})
            if specs[part].get("far_copy", False):
                far_cols.append(darken_cell(cell, 0.74))

        sheet_arr = np.hstack(packed_cols)
        out_png = parts_dir / f"{part}_9_sheet.png"
        Image.fromarray(sheet_arr, mode="RGBA").save(out_png)
        part_sheets[part] = packed_cols
        meta["parts"][part] = part_meta
        print(f"  Saved {out_png.name} ({sheet_arr.shape[1]}x{sheet_arr.shape[0]}, cell {cw}x{ch})")

        if far_cols:
            far_arr = np.hstack(far_cols)
            far_png = parts_dir / f"{part}_far_9_sheet.png"
            Image.fromarray(far_arr, mode="RGBA").save(far_png)
            print(f"  Saved {far_png.name} ({far_arr.shape[1]}x{far_arr.shape[0]})")

    weapon_arr = None
    trident_src = find_source_file(draft_dir, "trident_ai_source")
    if trident_src is not None:
        baked_w = bake_weapon_sprite(trident_src, int(round(88 * global_scale)), palette)
        if baked_w is not None:
            weapon_arr, w_meta = baked_w
            w_png = parts_dir / "trident_sprite.png"
            Image.fromarray(weapon_arr, mode="RGBA").save(w_png)
            meta["weapon"] = w_meta
            print(f"  Saved {w_png.name} ({weapon_arr.shape[1]}x{weapon_arr.shape[0]})")

    meta_path = parts_dir / "enemy_rig_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    audit_path = draft_dir / f"{enemy_name}_9angle_final.png"
    build_audit_sheet(enemy_name, part_sheets, weapon_arr, audit_path, zoom=4)
    print(f"[AUDIT] Rendered 4x audit sheet: {audit_path}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generic 16-DIR Enemy Sprite Sheet Baker")
    parser.add_argument("--enemy", required=True, help="Enemy folder name under res://assets/sprites/enemies/")
    parser.add_argument("--mode", choices=["armed_biped", "biped"], default="armed_biped")
    parser.add_argument("--scale", type=float, default=1.0)
    args = parser.parse_args()
    bake_enemy(args.enemy, args.mode, args.scale)


if __name__ == "__main__":
    main()
