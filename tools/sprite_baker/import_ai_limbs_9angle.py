import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, PARTS_DIR, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir
from polish_pass4_16dir import PARTS_16_DIR
from build_lower_weapon_9angle import (
    load_cols, save_sheet, extract_palette, quantize_to_palette,
    bbox_info, apply_binary_outline, build_fullbody_gif
)
from import_ai_head_9angle import (
    edge_floodfill_remove_bg, sample_native_grid, remove_isolated_specks
)
from import_ai_lower_weapon_9angle import segment_9_objects_by_large_gaps
from import_ai_torso_backpack_9angle import median_outline_rgb


def apply_joint_aware_outline(
    cell: np.ndarray,
    dark_rgb: tuple[int, int, int],
    open_top_rows: int = 0,
    open_bottom_rows: int = 0,
) -> np.ndarray:
    """
    Apply crisp 1px outer silhouette border while intentionally leaving shoulder/elbow/hip/ankle joint seams
    open (un-outlined) on the specified top or bottom rows so limbs blend seamlessly!
    """
    out = cell.copy()
    h, w, _ = out.shape
    mask = out[:, :, 3] >= 128
    out[~mask] = (0, 0, 0, 0)
    out[mask, 3] = 255
    ys, _ = np.where(mask)
    if len(ys) == 0:
        return out
    y_min, y_max = int(ys.min()), int(ys.max())

    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            is_top_seam = (open_top_rows > 0 and y < y_min + open_top_rows)
            is_bot_seam = (open_bottom_rows > 0 and y > y_max - open_bottom_rows)
            # Determine if pixel lies on exposed side vs horizontal seam cap
            adj_empty_lr = (x == 0 or x == w - 1 or not mask[y, x - 1] or not mask[y, x + 1])
            adj_empty_tb = (y == 0 or y == h - 1 or not mask[y - 1, x] or not mask[y + 1, x])
            if is_top_seam or is_bot_seam:
                # Only keep dark border on left/right sides if non-skin or leave bottom/top peach rounded edge completely open!
                if is_bot_seam and out[y, x, 0] > 170 and out[y, x, 2] < 155:
                    continue
                if is_top_seam and out[y, x, 0] > 170 and out[y, x, 2] < 155:
                    continue
                if not adj_empty_lr:
                    continue
            elif not (adj_empty_lr or adj_empty_tb):
                continue

            r, g, b, _ = [int(v) for v in out[y, x]]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum > 58:
                out[y, x] = (*dark_rgb, 255)
    return out


def remove_stray_bright_fringe(grid: np.ndarray, pal: np.ndarray) -> np.ndarray:
    """Clean tiny isolated anti-edge light cyan/blue stray pixels on peach arm borders if any."""
    out = grid.copy()
    h, w, _ = out.shape
    mask = out[:, :, 3] >= 128
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            r, g, b, _ = [int(v) for v in out[y, x]]
            # Detect cool greenish-white corner AA speck adjacent to empty background
            is_cool_speck = (b > r + 5) and (r > 130)
            if is_cool_speck:
                adj_empty = (x == 0 or x == w - 1 or not mask[y, x - 1] or not mask[y, x + 1] or
                             y == 0 or y == h - 1 or not mask[y - 1, x] or not mask[y + 1, x])
                if adj_empty:
                    out[y, x] = (0, 0, 0, 0)
    return out


def process_limb(
    part: str,
    target_h: int,
    target_top: int,
    target_cw: int,
    target_ch: int,
    target_w_map: dict[int, int] | None = None,
    open_top_rows: int = 0,
    open_bottom_rows: int = 0,
    clean_forearm_specks: bool = False,
    align_bottom_fist_cx: float | None = None,
) -> list[np.ndarray]:
    src_path = DRAFT_DIR / f"{part}_9_ai_source.png"
    orig5_path = PARTS_DIR / f"{part}_sheet.png"
    far5_path = PARTS_DIR / f"{part}_far_sheet.png"
    dst_path = PARTS_16_DIR / f"{part}_9_sheet.png"
    far_dst_path = PARTS_16_DIR / f"{part}_far_9_sheet.png"

    orig5_cols = load_cols(orig5_path, 5)
    master_pal = extract_palette(orig5_cols)
    dark_rgb = median_outline_rgb(orig5_cols)
    print(f"\n[{part.upper()}] master palette={len(master_pal)} colors, outline={dark_rgb}, native_cell={target_cw}x{target_ch}, target_h={target_h}")

    # Measure exact darkening ratio from parts/*_far_sheet.png vs parts/*_sheet.png
    far5_cols = load_cols(far5_path, 5)
    orig_m = np.vstack([c[c[:, :, 3] > 0][:, :3] for c in orig5_cols])
    far_m = np.vstack([c[c[:, :, 3] > 0][:, :3] for c in far5_cols])
    dark_ratio = float(np.mean(far_m) / max(1.0, float(np.mean(orig_m))))
    dark_ratio = max(0.68, min(0.84, dark_ratio))

    src_arr = edge_floodfill_remove_bg(np.array(Image.open(src_path).convert("RGBA")))
    boxes = segment_9_objects_by_large_gaps(src_arr)
    pitches = [(y1 - y0 + 1) / float(target_h) for (x0, y0, x1, y1) in boxes]
    pitch = float(np.median(pitches))
    print(f"[{part.upper()}] exact block pitch={pitch:.3f} px (from target_h={target_h})")

    limb_map_5 = [0, 1, 1, 2, 2, 2, 3, 3, 4]
    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        nat = sample_native_grid(crop, pitch)
        if clean_forearm_specks:
            nat = remove_stray_bright_fringe(nat, master_pal)
        nat = remove_isolated_specks(nat)

        # Enforce strict height lock +-0px
        while nat.shape[0] > target_h:
            nat = np.delete(nat, nat.shape[0] // 2, axis=0)
        while nat.shape[0] < target_h:
            nat = np.insert(nat, nat.shape[0] // 2, nat[nat.shape[0] // 2], axis=0)

        # Optional tight width normalization (+-0..1 px)
        if target_w_map is not None:
            tw = target_w_map[idx]
            while nat.shape[1] > tw:
                nat = np.delete(nat, nat.shape[1] // 2, axis=1)
            while nat.shape[1] < tw:
                nat = np.insert(nat, nat.shape[1] // 2, nat[:, nat.shape[1] // 2], axis=1)

        gh, gw, _ = nat.shape
        snapped = np.zeros_like(nat)
        for y in range(gh):
            for x in range(gw):
                if nat[y, x, 3] >= 128:
                    snapped[y, x] = quantize_to_palette(nat[y, x, :3], master_pal)
        snapped = remove_isolated_specks(snapped)
        snapped = apply_joint_aware_outline(snapped, dark_rgb, open_top_rows=open_top_rows, open_bottom_rows=open_bottom_rows)

        # Center inside native cell matching original 5-dir keyframe center_x & top
        ref5_b = bbox_info(orig5_cols[limb_map_5[idx]])
        if align_bottom_fist_cx is not None:
            # Align by fist bottom-5-rows center_x so grip_px stays locked to hand even with curved ENE/NE forearm!
            bot_rows = snapped[max(0, gh - 6) : gh, :, 3] > 0
            _, bxs = np.where(bot_rows)
            fist_local_cx = float(bxs.min() + bxs.max()) / 2.0 if len(bxs) > 0 else (gw - 1) / 2.0
            left_x = int(round(align_bottom_fist_cx - fist_local_cx))
        else:
            target_cx = float(ref5_b["center_x"]) if part in ("thigh", "shin_only") else (target_cw / 2.0 - 0.5)
            left_x = int(round(target_cx - (gw - 1) / 2.0))
        left_x = max(0, min(target_cw - gw, left_x))

        cell = np.zeros((target_ch, target_cw, 4), dtype=np.uint8)
        cell[target_top : target_top + gh, left_x : left_x + gw] = snapped
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)

    # Generate matching darkened _far_9_sheet.png
    far_cols = []
    for c in new_cols:
        fc = c.copy().astype(np.float32)
        m = fc[:, :, 3] > 0
        fc[m, 0:3] = np.clip(fc[m, 0:3] * dark_ratio, 0, 255)
        # Snap to dark outline hue floor cleanly
        far_cols.append(fc.astype(np.uint8))
    save_sheet(far_cols, far_dst_path)

    print(f"Saved {dst_path} & {far_dst_path} ({target_cw * 9}x{target_ch}), far_ratio={dark_ratio:.3f}, unique opaque colors={len(extract_palette(new_cols))}")
    print(f"\n=== NEW {part.upper()}_9_SHEET BBOX AUDIT (0..8) ===")
    print("  col | dir |  w  |  h  | top | bot | center_x | status")
    for i, c in enumerate(new_cols):
        b = bbox_info(c)
        ok = (b["h"] == target_h and b["top"] == target_top)
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | {b['w']:3d} | {b['h']:3d} | {b['top']:3d} | {b['bottom']:3d} |  {b['center_x']:5.1f}   | {'PASS' if ok else 'CHECK'}")
    return new_cols


def export_limbs_audit_board(
    uarm_9: list[np.ndarray],
    farm_9: list[np.ndarray],
    thigh_9: list[np.ndarray],
    shin_9: list[np.ndarray],
) -> None:
    scale = 4
    cell_w, cell_h = 20 * scale, 26 * scale
    lbl_w = 110
    top_h = 44
    bot_h = 20
    rows = [
        ("UPPER_ARM", uarm_9, (16, 22)),
        ("FOREARM",   farm_9, (14, 22)),
        ("THIGH",     thigh_9, (14, 20)),
        ("SHIN_ONLY", shin_9, (14, 16)),
    ]
    board = Image.new("RGBA", (lbl_w + 9 * cell_w, top_h + len(rows) * cell_h + bot_h), (122, 125, 130, 255))
    draw = ImageDraw.Draw(board)

    for c in range(9):
        x0 = lbl_w + c * cell_w
        is_new = (c % 2 == 1)
        draw.text((x0 + 10, 14), f"{COL_LABELS_9[c]}" + (" [16]" if is_new else ""), fill=(255, 224, 112, 255) if is_new else (238, 240, 244, 255))

    for r_i, (r_name, cols, (ow, oh)) in enumerate(rows):
        y0 = top_h + r_i * cell_h
        draw.text((10, y0 + cell_h // 2 - 6), r_name, fill=(242, 244, 248, 255))
        for c in range(9):
            x0 = lbl_w + c * cell_w
            is_new = (c % 2 == 1)
            draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], outline=(232, 205, 116, 255) if is_new else (105, 108, 114, 255))
            im = Image.fromarray(cols[c], "RGBA").resize((ow * scale, oh * scale), Image.Resampling.NEAREST)
            ox = x0 + (cell_w - ow * scale) // 2
            oy = y0 + (cell_h - oh * scale) // 2
            board.alpha_composite(im, (ox, oy))

    out_p = DRAFT_DIR / "limbs_9angle_final.png"
    board.save(out_p, optimize=False)
    print(f"\nExported limbs audit sheet: {out_p}")


def main():
    ensure_draft_dir()
    uarm_9 = process_limb(
        part="upper_arm",
        target_h=19, target_top=0, target_cw=16, target_ch=22,
        target_w_map={0: 10, 1: 11, 2: 11, 3: 11, 4: 11, 5: 11, 6: 11, 7: 11, 8: 10},
        open_top_rows=0, open_bottom_rows=4,  # Bottom peach skin remains rounded/open into elbow!
    )
    farm_9 = process_limb(
        part="forearm",
        target_h=19, target_top=0, target_cw=14, target_ch=22,
        target_w_map={0: 8, 1: 8, 2: 9, 3: 9, 4: 9, 5: 9, 6: 9, 7: 8, 8: 8},
        open_top_rows=3, open_bottom_rows=0,  # Top peach elbow tip stays cleanly open!
        clean_forearm_specks=True,
        align_bottom_fist_cx=7.5,            # Lock fist center vertically aligned to elbow/grip pivot across all 9!
    )
    thigh_9 = process_limb(
        part="thigh",
        target_h=17, target_top=0, target_cw=14, target_ch=20,
        target_w_map={i: 10 for i in range(9)},
        open_top_rows=0, open_bottom_rows=0,
    )
    shin_9 = process_limb(
        part="shin_only",
        target_h=13, target_top=1, target_cw=14, target_ch=16,
        target_w_map={0: 9, 1: 9, 2: 10, 3: 9, 4: 9, 5: 10, 6: 10, 7: 9, 8: 9},
        open_top_rows=0, open_bottom_rows=0,
    )

    export_limbs_audit_board(uarm_9, farm_9, thigh_9, shin_9)
    pelvis_9 = load_cols(PARTS_16_DIR / "pelvis_9_sheet.png", 9)
    boot_9 = load_cols(PARTS_16_DIR / "boot_only_9_sheet.png", 9)
    weapon_9 = load_cols(PARTS_16_DIR / "weapon_9_sheet.png", 9)
    build_fullbody_gif(pelvis_9, boot_9, weapon_9)


if __name__ == "__main__":
    main()
