import shutil
from pathlib import Path
import numpy as np
from PIL import Image
from build_9angle_blueprint import ROOT, PARTS_DIR, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir
from polish_pass4_16dir import PARTS_16_DIR, export_parts_final_sheet
from build_lower_weapon_9angle import (
    load_cols, save_sheet, extract_palette, quantize_to_palette,
    bbox_info, apply_binary_outline, build_fullbody_gif
)
from import_ai_head_9angle import (
    edge_floodfill_remove_bg, find_head_band_and_9_objects,
    estimate_block_pitch, sample_native_grid, remove_isolated_specks
)
import build_rig_meta_16dir


def median_outline_rgb(cols: list[np.ndarray]) -> tuple[int, int, int]:
    """Compute true warm dark outline RGB from outer silhouette border of backup keyframes."""
    edge_rgbs = []
    for c in cols:
        m = c[:, :, 3] > 0
        h, w = m.shape
        for y in range(h):
            for x in range(w):
                if m[y, x] and (x == 0 or x == w - 1 or y == 0 or y == h - 1 or
                                not m[y - 1, x] or not m[y + 1, x] or not m[y, x - 1] or not m[y, x + 1]):
                    rgb = c[y, x, :3]
                    if 0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] < 55:
                        edge_rgbs.append(rgb)
    arr = np.array(edge_rgbs)
    med = np.round(np.median(arr, axis=0)).astype(int)
    return (int(med[0]), int(med[1]), int(med[2]))


def process_part_sheet(
    part: str,
    target_cw: int,
    target_ch: int,
    uniform_bottom: int,
    flip_col_indices: tuple[int, ...] = (),
    normalize_col_height: dict[int, int] | None = None,
) -> list[np.ndarray]:
    src_path = DRAFT_DIR / f"{part}_9_ai_source.png"
    dst_path = PARTS_16_DIR / f"{part}_9_sheet.png"
    bak_path = DRAFT_DIR / f"{part}_9_sheet_backup.png"
    orig5_path = PARTS_DIR / f"{part}_sheet.png"

    if not bak_path.exists():
        shutil.copy2(dst_path, bak_path)
        print(f"Backed up {dst_path} -> {bak_path}")

    bak_cols = load_cols(bak_path, 9)
    orig5_cols = load_cols(orig5_path, 5)
    master_pal = extract_palette(bak_cols + orig5_cols)
    dark_rgb = median_outline_rgb(bak_cols)
    print(f"\n[{part.upper()}] master palette={len(master_pal)} colors, outline={dark_rgb}, cell={target_cw}x{target_ch}, bottom={uniform_bottom}")

    src_im = Image.open(src_path).convert("RGBA")
    src_arr = edge_floodfill_remove_bg(np.array(src_im))
    boxes = find_head_band_and_9_objects(src_arr)

    pitches = [estimate_block_pitch(src_arr[y0 : y1 + 1, x0 : x1 + 1]) for (x0, y0, x1, y1) in boxes]
    pitch = float(np.median(pitches))
    print(f"[{part.upper()}] effective block pitch: {pitch:.3f} px (per-col: {[round(v, 2) for v in pitches]})")

    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        nat = sample_native_grid(crop, pitch)
        nat = remove_isolated_specks(nat)

        if idx in flip_col_indices:
            nat = np.fliplr(nat).copy()
            print(f"  -> Applied flip_h to {part} col {idx} ({COL_LABELS_9[idx]})")

        if normalize_col_height and idx in normalize_col_height:
            target_h = normalize_col_height[idx]
            while nat.shape[0] > target_h:
                # Delete one safe horizontal interior row near mid-body (~row 14) so top bedroll & bottom pack silhouette stay intact
                del_r = max(4, min(nat.shape[0] - 5, int(round(nat.shape[0] * 0.44))))
                nat = np.delete(nat, del_r, axis=0)
            while nat.shape[0] < target_h:
                ins_r = max(4, min(nat.shape[0] - 5, int(round(nat.shape[0] * 0.44))))
                nat = np.insert(nat, ins_r, nat[ins_r], axis=0)

        # Snap pixels to existing master palette + binary alpha + 1px crisp outline
        gh, gw, _ = nat.shape
        snapped = np.zeros_like(nat)
        for y in range(gh):
            for x in range(gw):
                if nat[y, x, 3] >= 128:
                    snapped[y, x] = quantize_to_palette(nat[y, x, :3], master_pal)
        snapped = remove_isolated_specks(snapped)
        snapped = apply_binary_outline(snapped, dark_rgb, skip_top_interior=False)

        # Lock inside target_cw x target_ch anchored cleanly at uniform_bottom and backup-aligned center_x
        bak_b = bbox_info(bak_cols[idx])
        target_cx = float(bak_b["center_x"])
        cell = np.zeros((target_ch, target_cw, 4), dtype=np.uint8)
        top_y = max(0, uniform_bottom - gh + 1)
        left_x = int(round(target_cx - (gw - 1) / 2.0))
        left_x = max(1, min(target_cw - gw - 1, left_x))
        cell[top_y : top_y + gh, left_x : left_x + gw] = snapped
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)
    final_pal = extract_palette(new_cols)
    print(f"Saved {dst_path} ({target_cw * 9}x{target_ch}), unique opaque colors={len(final_pal)}")

    print(f"\n=== NEW {part.upper()}_9_SHEET BBOX AUDIT (0..8) ===")
    print("  col | dir |  w  |  h  | top | bot | center_x | status")
    for i, c in enumerate(new_cols):
        b = bbox_info(c)
        ok = (abs(b["bottom"] - uniform_bottom) <= 1)
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | {b['w']:3d} | {b['h']:3d} | {b['top']:3d} | {b['bottom']:3d} |  {b['center_x']:5.1f}   | {'PASS' if ok else 'CHECK'}")
    return new_cols


def main():
    ensure_draft_dir()
    process_part_sheet(
        part="torso",
        target_cw=36,
        target_ch=39,
        uniform_bottom=36,
        flip_col_indices=(),
        normalize_col_height=None,
    )
    process_part_sheet(
        part="backpack",
        target_cw=34,
        target_ch=36,
        uniform_bottom=33,
        flip_col_indices=(4,),  # Flip BACKPACK E horizontally so flat side hugs East-facing torso spine!
        normalize_col_height={8: 31},  # Keep BACKPACK N height=31 matching NE/NNE (top=3, bot=33, 0px jump!)
    )

    # Rebuild previews & rig metadata
    export_parts_final_sheet()
    build_rig_meta_16dir.main()
    pelvis_9 = load_cols(PARTS_16_DIR / "pelvis_9_sheet.png", 9)
    boot_9 = load_cols(PARTS_16_DIR / "boot_only_9_sheet.png", 9)
    build_fullbody_gif(pelvis_9, boot_9)


if __name__ == "__main__":
    main()
