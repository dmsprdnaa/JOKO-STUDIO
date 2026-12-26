import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import (
    ROOT,
    DRAFT_DIR,
    PART_NAMES,
    COL_LABELS_9,
    GRID_CW,
    GRID_CH,
    ensure_draft_dir,
    analyze_part,
    get_bbox,
)
from inpaint_inbetweens import apply_clean_reoutline
from polish_inbetweens import sample_median_color

PARTS_16_DIR = ROOT / "assets" / "sprites" / "player" / "parts_16dir"


def fix_head_ene(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]
    cw, ch = info["cell_size"]  # 40x36

    c_helm_mid = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 68 <= (0.299*r+0.587*g+0.114*b) <= 105 and abs(r-b) < 18, palette_set, pal_arr)
    c_helm_dark = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 46 <= (0.299*r+0.587*g+0.114*b) < 68 and abs(r-b) < 18, palette_set, pal_arr)
    c_rust = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: r > b + 20 and 65 < r < 145 and g < 115, palette_set, pal_arr)
    c_hair = sample_median_color([cells_9[6]], lambda r, g, b: r > b + 20 and 60 <= r <= 125 and 40 <= g <= 85, palette_set, pal_arr)

    arr5 = np.array(cells_9[5])
    arr6 = np.array(cells_9[6])
    m5 = arr5[:, :, 3] > 0
    rgb5 = arr5[:, :, :3].copy()

    # Add +3px width on the back-left curve of helmet/hair (y=6..24, x=2..5) matching NE curvature WITHOUT touching right visor!
    back_ext = {
        5: 8, 6: 6, 7: 5, 8: 4, 9: 3,
        10: 3, 11: 2, 12: 2, 13: 2, 14: 2, 15: 2, 16: 2, 17: 2, 18: 2, 19: 2, 20: 2,
        21: 3, 22: 3, 23: 4, 24: 5, 25: 6,
    }
    for y, new_l in back_ext.items():
        xs = np.where(m5[y])[0]
        if len(xs) == 0:
            continue
        cur_l = int(xs[0])
        if new_l < cur_l:
            m5[y, new_l : cur_l + 1] = True
            for x in range(new_l, cur_l + 1):
                if y >= 22:
                    rgb5[y, x] = c_hair
                elif y in (9, 10) and x == new_l + 1:
                    rgb5[y, x] = c_rust
                elif x <= new_l + 1 or y in (19, 20):
                    rgb5[y, x] = c_helm_dark
                else:
                    # Sample clean NE dome pixel if available
                    sx = min(cw - 1, x + 2)
                    rgb5[y, x] = arr6[y, sx, :3] if arr6[y, sx, 3] > 0 else c_helm_mid

    # Shift entire ENE sprite +2px RIGHT inside 40x36 cell so left=4, right=36 -> w=33, center_x=20.0!
    m5_shift = np.zeros_like(m5)
    rgb5_shift = np.zeros_like(rgb5)
    m5_shift[:, 2:] = m5[:, :-2]
    rgb5_shift[:, 2:] = rgb5[:, :-2]

    cells_9[5] = apply_clean_reoutline("head", m5_shift, rgb5_shift, 2, out_rgb, palette_set)
    return cells_9


def fix_torso_waist_and_belt_bottom(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]

    c_vest_mid = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: 68 <= (0.299*r+0.587*g+0.114*b) <= 95 and abs(r-b) < 16, palette_set, pal_arr)
    c_vest_sh = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: 48 <= (0.299*r+0.587*g+0.114*b) < 68 and abs(r-b) < 16, palette_set, pal_arr)

    # 1. Drop belt bottom from y=35 -> y=36 across cols 1 (SSE), 3 (ESE), 5 (ENE) so bottom=36 matches S, SE, E, NE, NNE, N!
    for col in (1, 3, 5):
        arr = np.array(cells_9[col])
        m = arr[:, :, 3] > 0
        rgb = arr[:, :, :3].copy()

        # Extend pouch bottoms cleanly down 1px: shift y=35 leather rim down to y=36 outline, copy y=34 shade into y=35!
        for x in range(36):
            if m[35, x]:
                m[36, x] = True
                rgb[36, x] = out_rgb
                if m[34, x]:
                    rgb[35, x] = rgb[34, x]
        # Keep buckle clean (buckle stops at y=33)
        # Check SSE (col 1) waist fullness: straighten left/right sides at y=19..27 to match blocky S/SE silhouette
        if col == 1:
            for y in range(19, 28):
                # Keep left rim at x=8 and right rim at x=29 cleanly straight (eliminate hourglass pinch)
                xs = np.where(m[y])[0]
                if len(xs) == 0:
                    continue
                target_l, target_r = 8, 29
                if xs[0] > target_l:
                    m[y, target_l : xs[0]] = True
                    for x in range(target_l, xs[0] + 1):
                        rgb[y, x] = c_vest_sh
                if xs[-1] < target_r:
                    m[y, xs[-1] + 1 : target_r + 1] = True
                    for x in range(xs[-1], target_r + 1):
                        rgb[y, x] = c_vest_sh if x == target_r - 1 else c_vest_mid

        cells_9[col] = apply_clean_reoutline("torso", m, rgb, 3, out_rgb, palette_set)

    return cells_9


def main():
    ensure_draft_dir()
    PARTS_16_DIR.mkdir(parents=True, exist_ok=True)

    final_sheets = {}
    cell_sizes = {}
    fails = 0

    print("=== FINALIZE 9-ANGLE PARTS & BBOX VALIDATION ===")
    for pname in PART_NAMES:
        info = analyze_part(pname)
        cw, ch = info["cell_size"]
        cell_sizes[pname] = (cw, ch)
        im9 = Image.open(DRAFT_DIR / f"{pname}_9_sheet.png").convert("RGBA")
        cells_9 = [im9.crop((c * cw, 0, (c + 1) * cw, ch)) for c in range(9)]

        if pname == "head":
            cells_9 = fix_head_ene(cells_9, info)
        elif pname == "torso":
            cells_9 = fix_torso_waist_and_belt_bottom(cells_9, info)

        palette_set = set(info["palette"])
        out_sheet = Image.new("RGBA", (cw * 9, ch), (0, 0, 0, 0))
        for c in range(9):
            arr = np.array(cells_9[c])
            alphas = set(np.unique(arr[:, :, 3]).tolist())
            assert alphas <= {0, 255}, f"{pname} col {c} non-binary alpha"
            ys, xs = np.where(arr[:, :, 3] > 0)
            for py, px in zip(ys, xs):
                assert tuple(int(v) for v in arr[py, px, :3]) in palette_set, f"{pname} col {c} off-palette pixel!"
            out_sheet.paste(cells_9[c], (c * cw, 0))

        # Save to BOTH draft_16dir/ and runtime parts_16dir/
        draft_out = DRAFT_DIR / f"{pname}_9_sheet.png"
        rt_out = PARTS_16_DIR / f"{pname}_9_sheet.png"
        out_sheet.save(draft_out, optimize=False)
        out_sheet.save(rt_out, optimize=False)
        final_sheets[pname] = cells_9

        # Strict bidirectional bbox check: min(left,right)-1 <= val <= max(left,right)+1
        bbs = [get_bbox(cells_9[c]) for c in range(9)]
        print(f"\n[{pname.upper()}] cell={cw}x{ch}")
        for c in range(9):
            b = bbs[c]
            cx = 0.5 * (b["left"] + b["right"])
            flags = []
            if c % 2 == 1:
                bl, br = bbs[c - 1], bbs[c + 1]
                min_w = min(bl["w"], br["w"]) - 1
                max_w = max(bl["w"], br["w"]) + 1
                min_h = min(bl["h"], br["h"]) - 1
                max_h = max(bl["h"], br["h"]) + 1
                if b["w"] < min_w or b["w"] > max_w:
                    flags.append(f"[FAIL w={b['w']} out of {min_w}..{max_w}]")
                if b["h"] < min_h or b["h"] > max_h:
                    flags.append(f"[FAIL h={b['h']} out of {min_h}..{max_h}]")
                if abs(b["top"] - bl["top"]) > 1 and abs(b["top"] - br["top"]) > 1:
                    flags.append("[FAIL top_jump>1]")
                if abs(b["bottom"] - bl["bottom"]) > 1 and abs(b["bottom"] - br["bottom"]) > 1:
                    flags.append("[FAIL bot_jump>1]")
                if flags:
                    fails += 1
            tag = "*" if c % 2 == 1 else " "
            fstr = " ".join(flags) if flags else "OK"
            print(f"  col {c}{tag} ({COL_LABELS_9[c]:>3}): {b['w']:2d}x{b['h']:2d} | top={b['top']:2d} bot={b['bottom']:2d} | cx={cx:4.1f} | {fstr}")

    print(f"\nTOTAL_VALIDATION_FAILS={fails}")

    # Export parts_9angle_final.png (plus keep parts_9angle_draft.png synced)
    scale = 4
    pad_l, pad_t = 92, 42
    raw_w = 9 * GRID_CW
    raw_h = 3 * GRID_CH
    prev_img = Image.new("RGBA", (pad_l + raw_w * scale + 16, pad_t + raw_h * scale + 16), (122, 125, 130, 255))
    raw_combo = Image.new("RGBA", (raw_w, raw_h), (0, 0, 0, 0))

    for r_idx, pname in enumerate(PART_NAMES):
        cw, ch = cell_sizes[pname]
        x_off = (GRID_CW - cw) // 2
        y_off = GRID_CH - ch
        for c_idx in range(9):
            raw_combo.paste(final_sheets[pname][c_idx], (c_idx * GRID_CW + x_off, r_idx * GRID_CH + y_off))

    prev_img.alpha_composite(raw_combo.resize((raw_w * scale, raw_h * scale), Image.NEAREST), (pad_l, pad_t))
    draw = ImageDraw.Draw(prev_img)
    for r_idx, pname in enumerate(PART_NAMES):
        ry0 = pad_t + r_idx * GRID_CH * scale
        draw.text((10, ry0 + GRID_CH * scale // 2 - 6), pname.upper(), fill=(245, 245, 248, 255))
        for c_idx in range(9):
            cx0 = pad_l + c_idx * GRID_CW * scale
            outline_col = (240, 200, 90, 180) if c_idx % 2 == 1 else (55, 58, 64, 170)
            draw.rectangle([cx0, ry0, cx0 + GRID_CW * scale - 1, ry0 + GRID_CH * scale - 1], outline=outline_col)
    for c_idx, lbl in enumerate(COL_LABELS_9):
        cx0 = pad_l + c_idx * GRID_CW * scale
        txt = f"{lbl} [FINAL]" if c_idx % 2 == 1 else lbl
        col_txt = (255, 224, 110, 255) if c_idx % 2 == 1 else (240, 242, 245, 255)
        draw.text((cx0 + GRID_CW * scale // 2 - len(txt) * 3, 14), txt, fill=col_txt)

    final_prev_path = DRAFT_DIR / "parts_9angle_final.png"
    prev_img.save(final_prev_path, optimize=False)
    shutil.copy2(final_prev_path, DRAFT_DIR / "parts_9angle_draft.png")
    print(f"Exported final 9-angle preview: {final_prev_path}")


if __name__ == "__main__":
    main()
