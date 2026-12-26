import json
import math
import shutil
from collections import Counter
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
    edge_floodfill_remove_bg, find_head_band_and_9_objects,
    estimate_block_pitch, sample_native_grid, remove_isolated_specks
)
from import_ai_torso_backpack_9angle import median_outline_rgb
from master_consistency_pass16 import export_lower_weapon_final


def segment_9_objects_by_large_gaps(arr: np.ndarray, min_x_gap: int = 20) -> list[tuple[int, int, int, int]]:
    """Separate yellow label row from sprite row via horizontal projection, then segment exact 9 sprites."""
    opaque = arr[:, :, 3] >= 128
    row_c = np.sum(opaque, axis=1)
    nz_r = np.where(row_c > 0)[0]
    gaps = np.where(np.diff(nz_r) > 8)[0]
    bands = []
    prev = 0
    for g in list(gaps) + [len(nz_r) - 1]:
        bands.append((int(nz_r[prev]), int(nz_r[g]), int(nz_r[g] - nz_r[prev] + 1)))
        prev = g + 1
    y0, y1, _ = max(bands, key=lambda b: b[2])

    col_c = np.sum(opaque[y0 : y1 + 1, :], axis=0)
    nz_c = np.where(col_c > 0)[0]
    xgaps = np.where(np.diff(nz_c) > min_x_gap)[0]
    boxes = []
    prev = 0
    for g in list(xgaps) + [len(nz_c) - 1]:
        x0, x1 = int(nz_c[prev]), int(nz_c[g])
        sub = opaque[y0 : y1 + 1, x0 : x1 + 1]
        ys, xs = np.where(sub)
        if len(xs) > 0:
            boxes.append((x0 + int(xs.min()), y0 + int(ys.min()), x0 + int(xs.max()), y0 + int(ys.max())))
        prev = g + 1
    if len(boxes) != 9:
        raise RuntimeError(f"Expected 9 sprites, found {len(boxes)}: {boxes}")
    return boxes


def downsample_boot_detail(
    crop: np.ndarray,
    target_w: int,
    target_h: int,
    master_pal: np.ndarray,
    dark_rgb: tuple[int, int, int],
) -> np.ndarray:
    """
    Detail-aware downsample for high-res AI boot (~30px) into crisp chunky native (target_w x target_h),
    preserving toe extension, sole flat bottom, open top cuff, and clean 1px dark outline.
    """
    ch, cw, _ = crop.shape
    out = np.zeros((target_h, target_w, 4), dtype=np.uint8)

    for gy in range(target_h):
        y0 = int(round(gy * ch / target_h))
        y1 = max(y0 + 1, int(round((gy + 1) * ch / target_h)))
        for gx in range(target_w):
            x0 = int(round(gx * cw / target_w))
            x1 = max(x0 + 1, int(round((gx + 1) * cw / target_w)))
            blk = crop[y0:y1, x0:x1]
            alpha_cov = float(np.mean(blk[:, :, 3] >= 128))
            # Slightly lower threshold at bottom-front toe rows so toe tip reads crisply
            thresh = 0.28 if gy >= target_h - 4 else 0.42
            if alpha_cov < thresh:
                continue
            opaque_rgb = blk[blk[:, :, 3] >= 128][:, :3]
            # Prefer interior warm brown over dark lace shadows inside shaft when computing block color
            lums = 0.299 * opaque_rgb[:, 0] + 0.587 * opaque_rgb[:, 1] + 0.114 * opaque_rgb[:, 2]
            warm = opaque_rgb[lums >= np.percentile(lums, 45)]
            med_rgb = np.round(np.median(warm if len(warm) > 0 else opaque_rgb, axis=0)).astype(np.uint8)
            out[gy, gx] = quantize_to_palette(med_rgb, master_pal)

    out = remove_isolated_specks(out)
    # Match backup cuff treatment: open interior on top row y=0 (leaving only side borders) so ankle joins shin_only seamlessly!
    xs_top = np.where(out[0, :, 3] > 0)[0]
    if len(xs_top) > 2:
        out[0, int(xs_top.min()) + 1 : int(xs_top.max())] = (0, 0, 0, 0)
    out = apply_binary_outline(out, dark_rgb, skip_top_interior=True)
    # Ensure bottom row is crisp solid dark sole outline across the boot base
    xs_bot = np.where(out[target_h - 1, :, 3] > 0)[0]
    if len(xs_bot) > 0:
        bx0, bx1 = int(xs_bot.min()), int(xs_bot.max())
        for x in range(bx0, bx1 + 1):
            out[target_h - 1, x] = (*dark_rgb, 255)
    return out


def process_pelvis() -> list[np.ndarray]:
    src_path = DRAFT_DIR / "pelvis_9_ai_source.png"
    dst_path = PARTS_16_DIR / "pelvis_9_sheet.png"
    bak_path = DRAFT_DIR / "pelvis_9_sheet_backup.png"
    orig5_path = PARTS_DIR / "pelvis_sheet.png"

    if not bak_path.exists():
        shutil.copy2(dst_path, bak_path)

    bak_cols = load_cols(bak_path, 9)
    orig5_cols = load_cols(orig5_path, 5)
    master_pal = extract_palette(bak_cols + orig5_cols)
    dark_rgb = median_outline_rgb(bak_cols)
    print(f"\n[PELVIS] master palette={len(master_pal)} colors, outline={dark_rgb}")

    src_arr = edge_floodfill_remove_bg(np.array(Image.open(src_path).convert("RGBA")))
    boxes = segment_9_objects_by_large_gaps(src_arr)
    # Target uniform height=18 (y=1..18) across all 9
    pitches = [(y1 - y0 + 1) / 18.0 for (x0, y0, x1, y1) in boxes]
    pitch = float(np.median(pitches))
    print(f"[PELVIS] exact block pitch={pitch:.3f} px (from h=18)")

    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        nat = sample_native_grid(crop, pitch)
        nat = remove_isolated_specks(nat)
        # Lock height=18 cleanly
        while nat.shape[0] > 18:
            nat = np.delete(nat, nat.shape[0] // 2, axis=0)
        while nat.shape[0] < 18:
            nat = np.insert(nat, nat.shape[0] // 2, nat[nat.shape[0] // 2], axis=0)

        gh, gw, _ = nat.shape
        snapped = np.zeros_like(nat)
        for y in range(gh):
            for x in range(gw):
                if nat[y, x, 3] >= 128:
                    snapped[y, x] = quantize_to_palette(nat[y, x, :3], master_pal)
        snapped = apply_binary_outline(snapped, dark_rgb, skip_top_interior=False)

        # Center cleanly at cx=14.5..15.0 under torso waist, locked top=1, bot=18 inside 30x20
        cell = np.zeros((20, 30, 4), dtype=np.uint8)
        target_cx = 14.5 if (gw % 2 == 0) else 15.0
        left_x = int(round(target_cx - (gw - 1) / 2.0))
        left_x = max(1, min(30 - gw - 1, left_x))
        cell[1 : 1 + gh, left_x : left_x + gw] = snapped
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)
    print(f"Saved {dst_path} (270x20), unique opaque colors={len(extract_palette(new_cols))}")
    return new_cols


def process_boot_only() -> list[np.ndarray]:
    src_path = DRAFT_DIR / "boot_only_9_ai_source.png"
    dst_path = PARTS_16_DIR / "boot_only_9_sheet.png"
    far_path = PARTS_16_DIR / "boot_only_far_9_sheet.png"
    bak_path = DRAFT_DIR / "boot_only_9_sheet_backup.png"
    orig5_path = PARTS_DIR / "boot_sheet.png"

    if not bak_path.exists():
        shutil.copy2(dst_path, bak_path)

    bak_cols = load_cols(bak_path, 9)
    orig5_cols = load_cols(orig5_path, 5)
    master_pal = extract_palette(bak_cols + orig5_cols)
    dark_rgb = median_outline_rgb(bak_cols)
    print(f"\n[BOOT_ONLY] master palette={len(master_pal)} colors, outline={dark_rgb}")

    src_arr = edge_floodfill_remove_bg(np.array(Image.open(src_path).convert("RGBA")))
    boxes = segment_9_objects_by_large_gaps(src_arr)

    target_w_map = {0: 9, 1: 10, 2: 11, 3: 11, 4: 11, 5: 11, 6: 11, 7: 10, 8: 9}
    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        tw = target_w_map[idx]
        boot_patch = downsample_boot_detail(crop, tw, 10, master_pal, dark_rgb)
        bak_b = bbox_info(bak_cols[idx])
        target_cx = float(bak_b["center_x"])
        cell = np.zeros((14, 16, 4), dtype=np.uint8)
        left_x = int(round(target_cx - (tw - 1) / 2.0))
        left_x = max(1, min(16 - tw - 1, left_x))
        cell[1:11, left_x : left_x + tw] = boot_patch
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)

    # Also regenerate 25%-darkened far-leg boot sheet
    far_cols = []
    for c in new_cols:
        fc = c.copy().astype(np.float32)
        m = fc[:, :, 3] > 0
        fc[m, 0:3] = np.clip(fc[m, 0:3] * 0.74, 0, 255)
        far_cols.append(fc.astype(np.uint8))
    save_sheet(far_cols, far_path)
    print(f"Saved {dst_path} & {far_path} (144x14), unique opaque colors={len(extract_palette(new_cols))}")
    return new_cols


def calibrate_weapon_coords(cols_9: list[np.ndarray]) -> list[dict]:
    """
    Detect exact local coordinates (grip_px, muzzle_px, cylinder_px, flashlight_px) directly from weapon_9_sheet pixels
    while locking grip_px.y smoothly so the revolver never jumps vertically across sectors!
    """
    coords = []
    for idx, cell in enumerate(cols_9):
        rgb = cell[:, :, :3].astype(np.int32)
        alpha = cell[:, :, 3] > 0
        ys, xs = np.where(alpha)

        # Brown wooden grip pixels: strong R > B + 22
        is_brown = alpha & ((rgb[:, :, 0] - rgb[:, :, 2]) > 22) & (rgb[:, :, 0] > 75)
        by, bx = np.where(is_brown)
        if len(bx) > 0:
            gx = float(np.median(bx))
            # Mid-upper grip: 35% down from top of brown grip toward bottom, clamped nicely around 15.5..16.5
            gy_raw = float(by.min()) + 0.42 * float(by.max() - by.min())
            gy = max(15.2, min(16.6, gy_raw))
        else:
            gx, gy = 22.0, 16.0

        if idx in (0, 8):  # S and N pointed along Z axis
            mx = 22.5
            my = 7.5 if idx == 0 else 6.0
            cx = 22.5
            cy = 8.5
            # Check bright cyan/white lens center on S
            is_lens = alpha & (rgb[:, :, 1] > 175) & (rgb[:, :, 2] > 165)
            ly, lx = np.where(is_lens)
            if idx == 0 and len(lx) > 0:
                fx, fy = float(np.mean(lx)), float(np.mean(ly))
            else:
                fx, fy = 22.5, 10.0 if idx == 0 else 9.0
        else:
            # Side/diagonal angles pointing +X
            # Muzzle = rightmost upper-barrel pixel row (y <= 10)
            barrel_mask = alpha & (ys_grid := np.arange(24)[:, None] <= 10) & (np.arange(44)[None, :] >= int(gx) + 2)
            # Filter non-zero pixel coords
            b_ys, b_xs = np.where(alpha)
            upper_m = b_ys <= 10
            rightmost_x = float(b_xs[upper_m].max()) if np.any(upper_m) else float(xs.max())
            rm_ys = b_ys[upper_m & (b_xs >= rightmost_x - 1)]
            mx = rightmost_x + 0.3
            my = float(np.median(rm_ys)) if len(rm_ys) > 0 else 8.0

            # Cylinder = just ahead of grip (~4..6 px right of grip_x, upper receiver y~8.5..9.5)
            cx = round(gx + (3.2 if idx in (1, 7) else 6.0), 1)
            cy = round(my + 1.0, 1)

            # Flashlight module front lens right beneath the barrel (front of under-barrel shroud)
            if idx == 1:      # SSE
                fx, fy = round(mx - 2.6, 1), round(my + 2.2, 1)
            elif idx == 2:    # SE
                fx, fy = 35.0, 9.6
            elif idx in (3, 4, 5):  # ESE, E, ENE
                fx, fy = round(mx - 3.6, 1), round(my + 2.2, 1)
            elif idx == 6:    # NE
                fx, fy = round(mx - 3.8, 1), round(my + 2.2, 1)
            else:             # NNE
                fx, fy = round(mx - 2.6, 1), round(my + 2.2, 1)

        coords.append({
            "grip": (round(gx, 1), round(gy, 1)),
            "muzzle": (round(mx, 1), round(my, 1)),
            "cylinder": (round(cx, 1), round(cy, 1)),
            "flashlight": (round(fx, 1), round(fy, 1)),
        })

    # Smooth grip_px.y gently across profile angles 1..7 so pistol height never bounces >0.4px
    prof_ys = [coords[i]["grip"][1] for i in range(1, 8)]
    med_gy = round(float(np.median(prof_ys)), 1)
    for i in range(1, 8):
        gx, gy = coords[i]["grip"]
        gy_clamped = round(max(med_gy - 0.3, min(med_gy + 0.3, gy)), 1)
        coords[i]["grip"] = (gx, gy_clamped)

    return coords


def process_weapon() -> tuple[list[np.ndarray], list[dict]]:
    src_path = DRAFT_DIR / "weapon_9_ai_source.png"
    dst_path = PARTS_16_DIR / "weapon_9_sheet.png"
    bak_path = DRAFT_DIR / "weapon_9_sheet_backup.png"
    orig5_path = PARTS_DIR / "weapon_sheet.png"

    if not bak_path.exists():
        shutil.copy2(dst_path, bak_path)

    bak_cols = load_cols(bak_path, 9)
    orig5_cols = load_cols(orig5_path, 5)
    master_pal = extract_palette(bak_cols + orig5_cols)
    dark_rgb = median_outline_rgb(bak_cols)
    print(f"\n[WEAPON] master palette={len(master_pal)} colors, outline={dark_rgb}")

    src_arr = edge_floodfill_remove_bg(np.array(Image.open(src_path).convert("RGBA")))
    boxes = segment_9_objects_by_large_gaps(src_arr)
    # AI weapon heights: 339 (h=15 at S/N), 316 (h=14 at 1..7) -> exact block pitch ~22.57
    pitches = [316.0 / 14.0]
    pitch = float(pitches[0])
    print(f"[WEAPON] exact block pitch={pitch:.3f} px")

    new_cols = []
    for idx, (x0, y0, x1, y1) in enumerate(boxes):
        crop = src_arr[y0 : y1 + 1, x0 : x1 + 1]
        nat = sample_native_grid(crop, pitch)
        nat = remove_isolated_specks(nat)
        gh, gw, _ = nat.shape
        snapped = np.zeros_like(nat)
        for y in range(gh):
            for x in range(gw):
                if nat[y, x, 3] >= 128:
                    snapped[y, x] = quantize_to_palette(nat[y, x, :3], master_pal)
        snapped = apply_binary_outline(snapped, dark_rgb, skip_top_interior=False)

        # Place matching backup bounding box (left_x, top_y) inside 44x24 so grip stays anchored at pivot!
        bak_b = bbox_info(bak_cols[idx])
        target_bot = bak_b["bottom"]
        target_top = max(1, target_bot - gh + 1)
        if idx in (0, 8):
            left_x = int(round(22.5 - (gw - 1) / 2.0))
        else:
            left_x = bak_b["left"]
        left_x = max(1, min(44 - gw - 1, left_x))
        cell = np.zeros((24, 44, 4), dtype=np.uint8)
        cell[target_top : target_top + gh, left_x : left_x + gw] = snapped
        new_cols.append(cell)

    save_sheet(new_cols, dst_path)
    shutil.copy2(dst_path, DRAFT_DIR / dst_path.name)
    coords = calibrate_weapon_coords(new_cols)
    print(f"Saved {dst_path} (396x24), unique opaque colors={len(extract_palette(new_cols))}")
    return new_cols, coords


def update_rig_meta_weapon(coords: list[dict]) -> None:
    meta_path = PARTS_16_DIR / "player_rig_meta.json"
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    ps_weap = float(meta.get("pixel_size", {}).get("weapon", 0.0155))

    wm = {"cell_size_px": [44, 24]}
    for i, cd in enumerate(coords):
        gx, gy = cd["grip"]
        mx, my = cd["muzzle"]
        cx, cy = cd["cylinder"]
        fx, fy = cd["flashlight"]
        # offset = (22.0 - grip_x, grip_y - 12.0) per Player.gd convention
        goff = [round(22.0 - gx, 2), round(gy - 12.0, 2)]
        wm[str(i)] = {
            "label": COL_LABELS_9[i],
            "grip_px": [gx, gy],
            "grip_off_px": goff,
            "muzzle_px": [mx, my],
            "cylinder_px": [cx, cy],
            "flashlight_px": [fx, fy],
            "muzzle_m": [round((mx - gx) * ps_weap, 4), round((gy - my) * ps_weap, 4)],
            "cylinder_m": [round((cx - gx) * ps_weap, 4), round((gy - cy) * ps_weap, 4)],
            "flashlight_m": [round((fx - gx) * ps_weap, 4), round((gy - fy) * ps_weap, 4)],
        }
    meta["weapon_meta"] = wm
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Updated weapon_meta (0..8) in {meta_path}")


def print_bbox_summary(name: str, cols: list[np.ndarray]) -> None:
    print(f"\n=== NEW {name}_9_SHEET BBOX AUDIT (0..8) ===")
    print("  col | dir |  w  |  h  | top | bot | center_x | status")
    infos = [bbox_info(c) for c in cols]
    for i, b in enumerate(infos):
        ok = True
        if name == "BOOT_ONLY":
            ok = (b["bottom"] == 10 and b["top"] == 1)
        elif name == "PELVIS":
            ok = (b["top"] == 1 and b["bottom"] == 18)
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | {b['w']:3d} | {b['h']:3d} | {b['top']:3d} | {b['bottom']:3d} |  {b['center_x']:5.1f}   | {'PASS' if ok else 'CHECK'}")


def main():
    ensure_draft_dir()
    pelvis_9 = process_pelvis()
    boot_9 = process_boot_only()
    weapon_9, weapon_coords = process_weapon()
    update_rig_meta_weapon(weapon_coords)

    export_lower_weapon_final(pelvis_9, boot_9, weapon_9, weapon_coords)
    build_fullbody_gif(pelvis_9, boot_9)

    print_bbox_summary("PELVIS", pelvis_9)
    print_bbox_summary("BOOT_ONLY", boot_9)
    print_bbox_summary("WEAPON", weapon_9)

    print("\n=== CALIBRATED WEAPON_META (0..8, 44x24 cell) ===")
    print("  col | dir |    grip_px    |   muzzle_px   |  cylinder_px  | flashlight_px")
    for i, cd in enumerate(weapon_coords):
        g = cd["grip"]; m = cd["muzzle"]; c = cd["cylinder"]; f = cd["flashlight"]
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | ({g[0]:4.1f}, {g[1]:4.1f}) | ({m[0]:4.1f}, {m[1]:4.1f}) | ({c[0]:4.1f}, {c[1]:4.1f}) | ({f[0]:4.1f}, {f[1]:4.1f})")


if __name__ == "__main__":
    main()
