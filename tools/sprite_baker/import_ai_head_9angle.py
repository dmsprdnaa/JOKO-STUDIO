import shutil
from collections import Counter, deque
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, PARTS_DIR, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir
from polish_pass4_16dir import PARTS_16_DIR, export_parts_final_sheet
from build_lower_weapon_9angle import (
    load_cols, save_sheet, extract_palette, quantize_to_palette,
    bbox_info, apply_binary_outline, build_fullbody_gif
)
from master_consistency_pass16 import export_head_rebuilt_check
import build_rig_meta_16dir


def edge_floodfill_remove_bg(arr: np.ndarray) -> np.ndarray:
    """
    Remove outer white/near-white or already-transparent background via BFS flood-fill from outer borders.
    Never removes bright interior pixels inside the outline!
    """
    out = arr.copy()
    h, w, _ = out.shape
    a = out[:, :, 3]
    rgb = out[:, :, :3].astype(np.int32)
    is_bg_cand = (a < 128) | ((rgb[:, :, 0] >= 235) & (rgb[:, :, 1] >= 235) & (rgb[:, :, 2] >= 235))

    visited = np.zeros((h, w), dtype=bool)
    q = deque()
    for x in range(w):
        if is_bg_cand[0, x]:
            visited[0, x] = True; q.append((0, x))
        if is_bg_cand[h - 1, x] and not visited[h - 1, x]:
            visited[h - 1, x] = True; q.append((h - 1, x))
    for y in range(h):
        if is_bg_cand[y, 0] and not visited[y, 0]:
            visited[y, 0] = True; q.append((y, 0))
        if is_bg_cand[y, w - 1] and not visited[y, w - 1]:
            visited[y, w - 1] = True; q.append((y, w - 1))

    while q:
        cy, cx = q.popleft()
        out[cy, cx] = (0, 0, 0, 0)
        for ny, nx in ((cy - 1, cx), (cy + 1, cx), (cy, cx - 1), (cy, cx + 1)):
            if 0 <= ny < h and 0 <= nx < w and not visited[ny, nx] and is_bg_cand[ny, nx]:
                visited[ny, nx] = True
                q.append((ny, nx))
    return out


def find_head_band_and_9_objects(arr: np.ndarray) -> list[tuple[int, int, int, int]]:
    """Separate upper yellow label row cleanly via horizontal projection, then segment exact 9 head boxes."""
    opaque = arr[:, :, 3] >= 128
    row_counts = np.sum(opaque, axis=1)
    nz_rows = np.where(row_counts > 0)[0]
    gaps = np.where(np.diff(nz_rows) > 8)[0]

    bands = []
    prev = 0
    for g in list(gaps) + [len(nz_rows) - 1]:
        y0, y1 = int(nz_rows[prev]), int(nz_rows[g])
        bands.append((y0, y1, y1 - y0 + 1))
        prev = g + 1

    # Pick the tallest band (head row) cleanly separated from any top text row
    head_y0, head_y1, _ = max(bands, key=lambda b: b[2])
    print(f"Detected horizontal bands: {bands} -> selected head band y={head_y0}..{head_y1}")

    col_counts = np.sum(opaque[head_y0 : head_y1 + 1, :], axis=0)
    nz_cols = np.where(col_counts > 0)[0]
    xgaps = np.where(np.diff(nz_cols) > 4)[0]

    boxes = []
    prev = 0
    for g in list(xgaps) + [len(nz_cols) - 1]:
        x0, x1 = int(nz_cols[prev]), int(nz_cols[g])
        sub = opaque[head_y0 : head_y1 + 1, x0 : x1 + 1]
        ys, xs = np.where(sub)
        if len(xs) > 0:
            by0 = head_y0 + int(ys.min())
            by1 = head_y0 + int(ys.max())
            bx0 = x0 + int(xs.min())
            bx1 = x0 + int(xs.max())
            boxes.append((bx0, by0, bx1, by1))
        prev = g + 1

    if len(boxes) != 9:
        raise RuntimeError(f"Expected exact 9 head objects, found {len(boxes)}: {boxes}")
    return boxes


def estimate_block_pitch(crop: np.ndarray) -> float:
    """Detect effective pixel block size in a cropped head region via gradient periodicity."""
    rgb = crop[:, :, :3].astype(np.float32)
    dy = np.mean(np.abs(np.diff(rgb, axis=0)), axis=(1, 2))
    sig0 = dy - np.mean(dy)
    f = np.abs(np.fft.rfft(sig0))
    freqs = np.fft.rfftfreq(len(sig0), d=1.0)
    mask = (freqs > 1.0 / 40.0) & (freqs < 1.0 / 6.0)
    best_i = int(np.argmax(f * mask))
    return float(1.0 / freqs[best_i])


def sample_native_grid(crop: np.ndarray, pitch: float) -> np.ndarray:
    """Downsample cropped AI head onto its detected crisp integer pixel grid via inner-core dominant sampling."""
    ch, cw, _ = crop.shape
    gw = max(8, int(round(cw / pitch)))
    gh = max(8, int(round(ch / pitch)))
    out = np.zeros((gh, gw, 4), dtype=np.uint8)

    for gy in range(gh):
        fy0 = gy * ch / gh
        fy1 = (gy + 1) * ch / gh
        # Sample central 50% core of cell to eliminate edge AA bleed
        iy0 = min(ch - 1, max(0, int(round(fy0 + 0.25 * (fy1 - fy0)))))
        iy1 = min(ch, max(iy0 + 1, int(round(fy1 - 0.25 * (fy1 - fy0)))))
        for gx in range(gw):
            fx0 = gx * cw / gw
            fx1 = (gx + 1) * cw / gw
            ix0 = min(cw - 1, max(0, int(round(fx0 + 0.25 * (fx1 - fx0)))))
            ix1 = min(cw, max(ix0 + 1, int(round(fx1 - 0.25 * (fx1 - fx0)))))

            blk = crop[iy0:iy1, ix0:ix1]
            alpha_vals = blk[:, :, 3]
            if float(np.mean(alpha_vals)) < 128.0:
                continue
            opaque_blk = blk[alpha_vals >= 128][:, :3]
            if len(opaque_blk) == 0:
                continue
            # Quantize softly to 4-step bins to find dominant color mode cleanly without smear
            binned = (opaque_blk // 4) * 4
            counts = Counter(map(tuple, binned.tolist()))
            dom_bin = counts.most_common(1)[0][0]
            # Average pixels within the dominant bin
            match = opaque_blk[np.all(binned == dom_bin, axis=1)]
            avg_rgb = np.round(np.mean(match, axis=0)).astype(np.uint8)
            out[gy, gx] = (int(avg_rgb[0]), int(avg_rgb[1]), int(avg_rgb[2]), 255)
    return out


def remove_isolated_specks(grid: np.ndarray) -> np.ndarray:
    """Keep only the largest 4-connected opaque component so floating 1px dust specks are removed."""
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
    if len(comps) <= 1:
        return grid
    main_pts = max(comps, key=len)
    out = np.zeros_like(grid)
    for py, px in main_pts:
        out[py, px] = grid[py, px]
    return out


def scale_grid_to_height_32(grid: np.ndarray, col_idx: int) -> np.ndarray:
    """
    Scale sampled native head (~30x30..32x30) to exact h=32 px (and proportional w=32..34 px),
    inserting smooth interior rows/cols away from '+' and earcup borders so outline stays crisp 1px!
    """
    gh, gw, _ = grid.shape
    out = grid.copy()

    # Adjust height cleanly to 32 px
    if gh < 32:
        need = 32 - gh
        # Safe interior rows avoiding '+' (y~9..13) & jawline (bottom): insert near upper dome (row ~4) & mid cheek/brow (row ~22)
        ins_rows = [min(gh - 2, max(2, int(round(gh * r)))) for r in ([0.16, 0.72] if need == 2 else [0.16])]
        for r_ins in sorted(ins_rows, reverse=True):
            out = np.insert(out, r_ins, out[r_ins], axis=0)
    elif gh > 32:
        # Trim middle excess row if ever >32
        while out.shape[0] > 32:
            out = np.delete(out, out.shape[0] // 2, axis=0)

    # Ensure crisp proportional width (expected ~32 at S/N, ~33 at SSE/NNE, ~34 at SE..NE)
    target_w_map = {0: 32, 1: 32, 2: 33, 3: 34, 4: 34, 5: 34, 6: 34, 7: 33, 8: 32}
    tw = target_w_map[col_idx]
    while out.shape[1] < tw:
        # Insert safe vertical column on dome center-left/right away from '+' edge
        cx_ins = max(4, min(out.shape[1] - 5, out.shape[1] // 2))
        out = np.insert(out, cx_ins, out[:, cx_ins], axis=1)
    while out.shape[1] > tw:
        cx_del = out.shape[1] // 2
        out = np.delete(out, cx_del, axis=1)

    return out


def snap_cell_to_master_palette(grid: np.ndarray, palette: np.ndarray, dark_rgb: tuple[int, int, int]) -> np.ndarray:
    """Snap all opaque pixels to existing head master palette and guarantee crisp 1px outer dark outline."""
    out = grid.copy()
    gh, gw, _ = out.shape
    for y in range(gh):
        for x in range(gw):
            if out[y, x, 3] < 128:
                out[y, x] = (0, 0, 0, 0)
            else:
                out[y, x] = quantize_to_palette(out[y, x, :3], palette)
    out = remove_isolated_specks(out)
    out = apply_binary_outline(out, dark_rgb, skip_top_interior=False)
    return out


def place_in_40x36_cell(head_patch: np.ndarray, col_idx: int) -> np.ndarray:
    """Place h=32 head patch at exact top=2, bottom=33, centered cleanly at cx=20.0..20.5 inside 40x36."""
    cell = np.zeros((36, 40, 4), dtype=np.uint8)
    ph, pw, _ = head_patch.shape
    top_y = 2
    # Match backup cx ~ 20.0..20.5 (x0 = round(20.5 - pw/2))
    target_cx = 20.5 if col_idx in (0, 2, 4, 5, 6) else 20.0
    left_x = int(round(target_cx - (pw - 1) / 2.0))
    left_x = max(1, min(40 - pw - 1, left_x))
    cell[top_y : top_y + ph, left_x : left_x + pw] = head_patch
    return cell


def main():
    ensure_draft_dir()
    src_path = DRAFT_DIR / "head_9_ai_source.png"
    dst_path = PARTS_16_DIR / "head_9_sheet.png"
    bak_path = DRAFT_DIR / "head_9_sheet_backup.png"

    if not bak_path.exists():
        shutil.copy2(dst_path, bak_path)
        print(f"Backed up {dst_path} -> {bak_path}")

    # Build master palette strictly from backup 9-angle + original 5-angle head sheet
    bak_cols = load_cols(bak_path, 9)
    orig5_cols = load_cols(PARTS_DIR / "head_sheet.png", 5)
    master_pal = extract_palette(bak_cols + orig5_cols)
    lums = 0.299 * master_pal[:, 0] + 0.587 * master_pal[:, 1] + 0.114 * master_pal[:, 2]
    dark_rgb = tuple(int(v) for v in master_pal[int(np.argmin(lums))])
    print(f"Master head palette loaded: {len(master_pal)} colors, outline={dark_rgb}")

    src_im = Image.open(src_path).convert("RGBA")
    src_arr = edge_floodfill_remove_bg(np.array(src_im))
    boxes = find_head_band_and_9_objects(src_arr)

    # Estimate global pitch across all 9 heads for uniform scale consistency
    pitches = []
    for (x0, y0, x1, y1) in boxes:
        pitches.append(estimate_block_pitch(src_arr[y0 : y1 + 1, x0 : x1 + 1]))
    pitch = float(np.median(pitches))
    print(f"Detected effective block pitch: {pitch:.3f} px (per-col: {[round(v, 2) for v in pitches]})")

    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        nat = sample_native_grid(crop, pitch)
        nat = remove_isolated_specks(nat)
        sized = scale_grid_to_height_32(nat, idx)
        snapped = snap_cell_to_master_palette(sized, master_pal, dark_rgb)
        cell = place_in_40x36_cell(snapped, idx)
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)
    print(f"Saved new 16-DIR head sheet: {dst_path} (360x36, 9x 40x36)")

    # Print BBox table + unique colors
    final_pal = extract_palette(new_cols)
    print("\n=== NEW HEAD_9_SHEET BBOX AUDIT (0..8) ===")
    print("  col | dir |  w  |  h  | top | bot | center_x | status")
    for i, c in enumerate(new_cols):
        b = bbox_info(c)
        ok = (b["h"] == 32 and b["top"] == 2 and b["bottom"] == 33)
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | {b['w']:3d} | {b['h']:3d} | {b['top']:3d} | {b['bottom']:3d} |  {b['center_x']:5.1f}   | {'PASS' if ok else 'CHECK'}")
    print(f"Unique opaque colors in new head_9_sheet.png: {len(final_pal)} (100% locked to master palette)")

    # Render all 4 preview audits
    export_head_rebuilt_check(new_cols)
    export_parts_final_sheet()
    build_rig_meta_16dir.main()
    pelvis_9 = load_cols(PARTS_16_DIR / "pelvis_9_sheet.png", 9)
    boot_9 = load_cols(PARTS_16_DIR / "boot_only_9_sheet.png", 9)
    build_fullbody_gif(pelvis_9, boot_9)


if __name__ == "__main__":
    main()
