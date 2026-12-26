#!/usr/bin/env python3
"""
Isolated Re-Bake for SpineBrute `torso_9_sheet.png` ONLY.
Reads `res://assets/sprites/enemies/spine_brute/draft_16dir/torso_9_ai_source.png`,
preserves crisp ink outlines & white dorsal spines with zero yellow label leakage,
quantizes to the exact 31-color SpineBrute torso master palette, and packs into
`918x68` (`9 cols x 102x68`) at `res://assets/sprites/enemies/spine_brute/parts_16dir/torso_9_sheet.png`.

Strictly leaves all other 5 parts (`head`, `upper_arm`, `forearm`, `thigh`, `shin_foot`) untouched.
"""

from collections import Counter, deque
from pathlib import Path
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[2]
SB_ROOT = ROOT / "assets" / "sprites" / "enemies" / "spine_brute"
SRC_PATH = SB_ROOT / "draft_16dir" / "torso_9_ai_source.png"
OUT_PATH = SB_ROOT / "parts_16dir" / "torso_9_sheet.png"

CELL_W = 102
CELL_H = 68
UNIFORM_SCALE = 0.148  # Keeps all 9 cols <= 90x66 inside 102x68 matching limb density (~46px limbs)

# Exact 31-color SpineBrute torso palette extracted from the approved parts_16dir sheet
TORSO_MASTER_PALETTE = np.array([
    [10, 10, 12],     # Ink outline
    [81, 21, 23], [84, 24, 25], [96, 44, 41], [109, 57, 53], [124, 76, 70],
    [79, 76, 64], [85, 85, 72], [90, 87, 74], [91, 91, 77], [95, 94, 79],
    [99, 98, 83], [100, 100, 84], [105, 102, 86], [108, 106, 90], [111, 108, 92],
    [116, 114, 97], [119, 116, 99], [124, 120, 102], [127, 124, 106], [132, 128, 110],
    [139, 134, 116], [143, 139, 121], [150, 145, 127], [154, 149, 133], [155, 151, 133],
    [159, 154, 136], [165, 160, 141], [178, 170, 151], [199, 191, 173], [180, 142, 104],
], dtype=np.uint8)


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


def sample_mode_grid_uniform(crop: np.ndarray, scale: float) -> np.ndarray:
    ch, cw, _ = crop.shape
    gw = max(6, int(round(cw * scale)))
    gh = max(6, int(round(ch * scale)))
    out = np.zeros((gh, gw, 4), dtype=np.uint8)
    for gy in range(gh):
        fy0 = gy * ch / gh
        fy1 = (gy + 1) * ch / gh
        iy0 = min(ch - 1, max(0, int(round(fy0 + 0.14 * (fy1 - fy0)))))
        iy1 = min(ch, max(iy0 + 1, int(round(fy1 - 0.14 * (fy1 - fy0)))))
        for gx in range(gw):
            fx0 = gx * cw / gw
            fx1 = (gx + 1) * cw / gw
            ix0 = min(cw - 1, max(0, int(round(fx0 + 0.14 * (fx1 - fx0)))))
            ix1 = min(cw, max(ix0 + 1, int(round(fx1 - 0.14 * (fx1 - fx0)))))

            blk = crop[iy0:iy1, ix0:ix1]
            op_mask = blk[:, :, 3] >= 128
            if float(np.mean(op_mask)) < 0.34:
                continue
            opaque_rgb = blk[op_mask][:, :3]
            if len(opaque_rgb) == 0:
                continue
            # Preserve dark ink outline
            ink_mask = np.mean(opaque_rgb, axis=1) <= 20.0
            if float(np.mean(ink_mask)) >= 0.25:
                out[gy, gx] = (10, 10, 12, 255)
                continue
            # Preserve bright dorsal spine bone tips so narrow white tips aren't drowned out
            bone_mask = (np.mean(opaque_rgb, axis=1) >= 155.0) & (opaque_rgb[:, 0] >= 155)
            if float(np.mean(bone_mask)) >= 0.35:
                avg_b = np.round(np.mean(opaque_rgb[bone_mask], axis=0)).astype(np.uint8)
                out[gy, gx] = (int(avg_b[0]), int(avg_b[1]), int(avg_b[2]), 255)
                continue

            binned = (opaque_rgb // 8) * 8
            counts = Counter(map(tuple, binned.tolist()))
            dom_bin = counts.most_common(1)[0][0]
            match = opaque_rgb[np.all(binned == dom_bin, axis=1)]
            avg_rgb = np.round(np.mean(match, axis=0)).astype(np.uint8)
            out[gy, gx] = (int(avg_rgb[0]), int(avg_rgb[1]), int(avg_rgb[2]), 255)
    return out


def quantize_cell(grid: np.ndarray, palette: np.ndarray) -> np.ndarray:
    out = grid.copy()
    mask = out[:, :, 3] >= 128
    out[~mask] = (0, 0, 0, 0)
    out[mask, 3] = 255
    if np.any(mask):
        pts = out[mask][:, :3].astype(np.float32)
        ink = np.mean(pts, axis=1) <= 20.0
        pal_f = palette.astype(np.float32)
        dists = np.sum((pts[:, None, :] - pal_f[None, :, :]) ** 2, axis=2)
        nearest = palette[np.argmin(dists, axis=1)]
        nearest[ink] = palette[0]
        out[mask, :3] = nearest
    return out


def main() -> None:
    arr = np.array(Image.open(SRC_PATH).convert("RGBA"))
    h, w, _ = arr.shape
    op = arr[:, :, 3] >= 128
    row_counts = np.sum(op, axis=1)
    nz_rows = np.where(row_counts > 20)[0]
    rgaps = np.where(np.diff(nz_rows) > 12)[0]
    bands = []
    prev = 0
    for g in list(rgaps) + [len(nz_rows) - 1]:
        y0, y1 = int(nz_rows[prev]), int(nz_rows[g])
        bands.append((y0, y1, y1 - y0 + 1))
        prev = g + 1
    # Largest band = the 9 torso sprites (excludes yellow S..N labels above)
    y0, y1, _ = max(bands, key=lambda b: b[2])

    sub_op = op[y0 : y1 + 1, :]
    nz_cols = np.where(np.sum(sub_op, axis=0) > 0)[0]
    xgaps = np.where(np.diff(nz_cols) > 20)[0]
    boxes = []
    prev = 0
    for g in list(xgaps) + [len(nz_cols) - 1]:
        x0, x1 = int(nz_cols[prev]), int(nz_cols[g])
        ys, xs = np.where(sub_op[:, x0 : x1 + 1])
        if len(xs) > 0:
            boxes.append((x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()), y0 + int(ys.max())))
        prev = g + 1
    if len(boxes) != 9:
        raise RuntimeError(f"Expected 9 torso columns, found {len(boxes)}")

    packed = []
    gold_rem = 0
    for ci, (bx0, by0, bx1, by1) in enumerate(boxes):
        crop = arr[by0 : by1 + 1, bx0 : bx1 + 1].copy()
        crop[crop[:, :, 3] < 128] = (0, 0, 0, 0)
        nat = sample_mode_grid_uniform(crop, UNIFORM_SCALE)
        nat = remove_isolated_dust(nat, min_comp_px=3)
        q_nat = quantize_cell(nat, TORSO_MASTER_PALETTE)
        sh, sw, _ = q_nat.shape
        if sw > CELL_W or sh > CELL_H:
            raise RuntimeError(f"Baked col {ci} ({sw}x{sh}) exceeds cell {CELL_W}x{CELL_H}")
        cell = np.zeros((CELL_H, CELL_W, 4), dtype=np.uint8)
        cx0 = (CELL_W - sw) // 2
        cy0 = (CELL_H - sh) // 2
        cell[cy0 : cy0 + sh, cx0 : cx0 + sw] = q_nat
        packed.append(cell)

        c_rgb = cell[:, :, :3].astype(np.int32)
        c_op = cell[:, :, 3] >= 128
        gold_rem += int(np.sum(c_op & (c_rgb[:, :, 0] >= 185) & (c_rgb[:, :, 1] >= 135) & (c_rgb[:, :, 2] <= 65)))
        print(f"  col {ci}: src=({bx1-bx0+1}x{by1-by0+1}) -> baked=({sw}x{sh}) placed=({cx0},{cy0})")

    sheet = np.hstack(packed)
    Image.fromarray(sheet, mode="RGBA").save(OUT_PATH)
    print(f"[REBAKE] Saved {OUT_PATH} ({sheet.shape[1]}x{sheet.shape[0]}), gold_rem={gold_rem}")


if __name__ == "__main__":
    main()
