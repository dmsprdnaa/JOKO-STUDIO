import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import (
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


def polish_head_pass3(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]
    cw, ch = info["cell_size"]  # 40x36

    # Preserve HEAD NNE (col 7) byte-for-byte
    frozen_nne = np.array(cells_9[7]).copy()

    c_helm_mid = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 68 <= (0.299*r+0.587*g+0.114*b) <= 105 and abs(r-b) < 18, palette_set, pal_arr)
    c_helm_dark = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 46 <= (0.299*r+0.587*g+0.114*b) < 68 and abs(r-b) < 18, palette_set, pal_arr)

    # ---- 1. HEAD ESE (col 3): copy clean blue earcup oval directly from HEAD E (col 4) shifted -1px left ----
    arr3 = np.array(cells_9[3])
    arr4 = np.array(cells_9[4])
    m3 = arr3[:, :, 3] > 0
    rgb3 = arr3[:, :, :3].copy()

    # Smooth 1px flat left edge on back crown (y=13..23) so curve matches SE/E
    for y in (13, 14, 21, 22, 23):
        xs = np.where(m3[y])[0]
        if len(xs) > 0 and xs[0] <= 5:
            m3[y, xs[0]] = False

    # First replace old rectangular dark/blue earcup area (y=17..25, x=9..19) on ESE cleanly with helmet mid/dark base
    for y in range(17, 26):
        for x in range(9, 20):
            if m3[y, x]:
                r, g, b = [int(v) for v in rgb3[y, x]]
                if b > r + 15 or (0.299*r+0.587*g+0.114*b < 55 and x >= 10):
                    rgb3[y, x] = c_helm_dark if y >= 23 else c_helm_mid

    # Copy exact earcup pixels from HEAD E (col 4) in y=17..25, x=10..18 shifted dx=-1 -> x=9..17
    for y in range(17, 26):
        for sx in range(10, 19):
            r, g, b, a = [int(v) for v in arr4[y, sx]]
            if a == 0:
                continue
            dx = sx - 1
            if not m3[y, dx]:
                continue
            # Identify earcup blue or its immediate 1px dark rim/highlight on E (excluding upper helmet gray)
            is_blue = (b > r + 18 and b > 70)
            is_ear_rim = False
            if 0.299*r+0.587*g+0.114*b < 58:
                # Dark pixel touching a blue pixel in E
                for ny in range(max(17, y - 1), min(26, y + 2)):
                    for nx in range(max(10, sx - 1), min(19, sx + 2)):
                        nr, ng, nb, na = [int(v) for v in arr4[ny, nx]]
                        if na > 0 and nb > nr + 22 and nb > 85:
                            is_ear_rim = True
                            break
                    if is_ear_rim:
                        break
            # Also copy the 1-2px bright slate highlight inside E's earcup center (y=19..22, x=13..16) cleanly!
            is_ear_inner = (19 <= y <= 23 and 12 <= sx <= 16)
            if is_blue or is_ear_rim or is_ear_inner:
                rgb3[y, dx] = (r, g, b)

    cells_9[3] = apply_clean_reoutline("head", m3, rgb3, 2, out_rgb, palette_set)

    # ---- 2. HEAD ENE (col 5): trim right visor 1-2px (~35-45% of E) + round back edge 1px ----
    arr5 = np.array(cells_9[5])
    m5 = arr5[:, :, 3] > 0
    rgb5 = arr5[:, :, :3].copy()
    for y, max_r in [(15, 33), (16, 33), (17, 33), (18, 32)]:
        xs = np.where(m5[y])[0]
        if len(xs) > 0 and xs[-1] > max_r:
            m5[y, max_r + 1 :] = False
    # Smooth 1px back-left helmet rim (y=14..18)
    for y in (15, 16, 17):
        xs = np.where(m5[y])[0]
        if len(xs) > 0 and xs[0] <= 5:
            m5[y, xs[0]] = False
            rgb5[y, xs[0] + 1] = c_helm_dark
    cells_9[5] = apply_clean_reoutline("head", m5, rgb5, 2, out_rgb, palette_set)

    assert np.array_equal(np.array(cells_9[7]), frozen_nne), "HEAD NNE was accidentally modified!"
    return cells_9


def build_organic_belt(m_mask, rgb, col, c_belt_hi, c_belt_mid, c_belt_sh, c_buckle_hi, c_buckle_mid, c_outline):
    """
    Reconstruct organic rounded leather pouches + crisp 1px top-lip highlight + 1px dark dividers,
    with belt_w clamped strictly <= round((belt_left + belt_right) / 2).
    """
    # Clear belt region y=28..36 cleanly
    m_mask[28:37, :] = False

    if col == 1:  # SSE (between S=29 & SE=28 -> max avg=28; target tighter belt_w=27 [5..31])
        bl, br = 5, 31  # belt_w = 27
        slots = [
            (5, 9, "pouch"),
            (11, 15, "pouch"),
            (17, 20, "buckle"),
            (22, 26, "pouch"),
            (28, 31, "pouch"),
        ]
    elif col == 3:  # ESE (between SE=28 & E=21 -> avg=24; tightly aligned under chest[8..28] -> [7..28], belt_w=22)
        bl, br = 7, 28  # belt_w = 22
        slots = [
            (7, 12, "pouch"),
            (14, 19, "pouch"),
            (21, 25, "pouch"),
            (27, 28, "buckle_edge"),
        ]
    else:  # ENE col 5 (between E=21 & NE=28 -> avg=24; tightly aligned under chest[8..28] -> [7..29], belt_w=23)
        bl, br = 7, 29  # belt_w = 23
        slots = [
            (7, 12, "pouch"),
            (14, 20, "pouch"),
            (22, 29, "pouch"),
        ]

    # Top waistband strap (y=28..30) staying strictly inside [bl..br]
    m_mask[28:31, bl : br + 1] = True
    for y in range(28, 31):
        for x in range(bl, br + 1):
            rgb[y, x] = c_outline if y == 28 else c_belt_sh

    for idx, (s0, s1, kind) in enumerate(slots):
        w_slot = s1 - s0 + 1
        if kind in ("buckle", "buckle_edge"):
            # Crisp metallic buckle seated cleanly inside waistband (y=29..33)
            m_mask[29:34, s0 : s1 + 1] = True
            for y in range(29, 34):
                for x in range(s0, s1 + 1):
                    if y in (29, 33):
                        rgb[y, x] = c_outline
                    elif y == 31 and (w_slot <= 2 or (x > s0 and x < s1)):
                        rgb[y, x] = c_buckle_hi
                    else:
                        rgb[y, x] = c_buckle_mid
        else:
            # Organic rounded leather pouch: y=29..35 with 1px trimmed outer top & bottom corners!
            for y in range(29, 36):
                x0 = s0 + (1 if y in (29, 35) and w_slot >= 4 else 0)
                x1 = s1 - (1 if y in (29, 35) and w_slot >= 4 else 0)
                m_mask[y, x0 : x1 + 1] = True
                for x in range(x0, x1 + 1):
                    if y == 29 or y == 35:
                        rgb[y, x] = c_outline
                    elif y == 30:
                        # Flap seam + outer dark edge
                        rgb[y, x] = c_outline if (x == x0 or x == x1) else c_belt_sh
                    elif y == 31:
                        # Crisp 1px bright leather lip highlight right under flap!
                        rgb[y, x] = c_outline if (x == x0 or x == x1) else c_belt_hi
                    elif y == 34:
                        rgb[y, x] = c_outline if (x == x0 or x == x1) else c_belt_sh
                    else:
                        rgb[y, x] = c_outline if (x == x0 or x == x1) else c_belt_mid

        # 1px dark vertical divider bridging slots along waistband y=29..34
        div_x = s1 + 1
        if idx < len(slots) - 1 and div_x < br:
            m_mask[29:35, div_x] = True
            for y in range(29, 35):
                rgb[y, div_x] = c_outline


def polish_torso_pass3(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]

    # Preserve TORSO NNE (col 7) byte-for-byte
    frozen_nne = np.array(cells_9[7]).copy()

    c_belt_hi = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 28 and 115 <= r <= 155 and g > 75, palette_set, pal_arr)
    c_belt_mid = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 22 and 80 <= r < 115 and g > 50, palette_set, pal_arr)
    c_belt_sh = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 15 and 52 <= r < 80, palette_set, pal_arr)
    c_buckle_hi = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: (0.299*r+0.587*g+0.114*b) > 130 and abs(r-b) < 14, palette_set, pal_arr)
    c_buckle_mid = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: 96 <= (0.299*r+0.587*g+0.114*b) <= 130 and abs(r-b) < 14, palette_set, pal_arr)

    for col in (1, 3, 5):
        arr = np.array(cells_9[col])
        m = arr[:, :, 3] > 0
        rgb = arr[:, :, :3].copy()
        build_organic_belt(m, rgb, col, c_belt_hi, c_belt_mid, c_belt_sh, c_buckle_hi, c_buckle_mid, out_rgb)
        cells_9[col] = apply_clean_reoutline("torso", m, rgb, 3, out_rgb, palette_set)

    assert np.array_equal(np.array(cells_9[7]), frozen_nne), "TORSO NNE was accidentally modified!"
    return cells_9


def polish_backpack_pass3(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]

    # Preserve BACKPACK SSE (col 1) and ENE (col 5) byte-for-byte
    frozen_sse = np.array(cells_9[1]).copy()
    frozen_ene = np.array(cells_9[5]).copy()

    c_pack_mid = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > b + 20 and 78 <= r <= 112 and g > 48, palette_set, pal_arr)
    c_pack_sh = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > b + 15 and 50 <= r < 78, palette_set, pal_arr)
    c_mat_mid = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > g + 5 and g > b + 20 and 135 <= r <= 175, palette_set, pal_arr)
    c_mat_hi = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > g + 5 and g > b + 24 and r > 175, palette_set, pal_arr)

    # ---- BACKPACK ESE (col 3): smooth matras top-right, clean left-pocket dark spots, 1px dark-brown strap arc ----
    arr3 = np.array(cells_9[3])
    m3 = arr3[:, :, 3] > 0
    rgb3 = arr3[:, :, :3].copy()
    # Smooth top-right curve of matras (y=3..6): fill jagged corner cleanly
    for y, r_end in [(3, 21), (4, 23), (5, 24), (6, 24)]:
        xs = np.where(m3[y])[0]
        if len(xs) > 0:
            for x in range(int(xs[0]) + 1, r_end + 1):
                m3[y, x] = True
                if y == 3:
                    rgb3[y, x] = out_rgb
                elif y == 4 or x >= r_end - 1:
                    rgb3[y, x] = c_mat_mid
                else:
                    rgb3[y, x] = c_mat_hi
    # Clean excess dark speckles on left pocket & front flap (y=17..26, x=8..19)
    for y in range(17, 27):
        for x in range(8, 20):
            if m3[y, x] and m3[y, x - 1] and m3[y, x + 1]:
                r, g, b = [int(v) for v in rgb3[y, x]]
                if 0.299*r+0.587*g+0.114*b < 48:
                    rgb3[y, x] = c_pack_sh if y in (18, 23, 24) else c_pack_mid
    # Add clean 1px dark-brown curved shoulder strap arc on right edge (y=13..22)
    strap_arc = [(13, 26), (14, 27), (15, 28), (16, 28), (17, 28), (18, 28), (19, 28), (20, 28), (21, 27), (22, 26)]
    for sy, sx in strap_arc:
        m3[sy, sx] = True
        rgb3[sy, sx] = out_rgb
        if sy in (15, 16, 17, 18, 19, 20) and m3[sy, sx - 1]:
            rgb3[sy, sx - 1] = c_pack_sh
    cells_9[3] = apply_clean_reoutline("backpack", m3, rgb3, 3, out_rgb, palette_set)

    # ---- BACKPACK NNE (col 7): lower matras peak 1px (top=3 matching NE/N) + trim 1px left/right ----
    arr7 = np.array(cells_9[7])
    m7 = arr7[:, :, 3] > 0
    rgb7 = arr7[:, :, :3].copy()
    # Lower peak from y=2 -> y=3 cleanly so height=31 (does not exceed NE=31 or N=32!)
    m7[2, :] = False
    for y in range(3, 10):
        xs = np.where(m7[y])[0]
        if len(xs) > 0:
            # Trim 1px outer left/right on puffy matras edges
            if y in (3, 4, 5, 6, 7, 8):
                if xs[0] <= 5:
                    m7[y, xs[0]] = False
                if xs[-1] >= 27:
                    m7[y, xs[-1]] = False
        if y == 3:
            xs_new = np.where(m7[3])[0]
            if len(xs_new) > 0:
                for x in range(int(xs_new[0]), int(xs_new[-1]) + 1):
                    rgb7[3, x] = out_rgb
        elif y == 4:
            xs_new = np.where(m7[4])[0]
            if len(xs_new) > 0:
                for x in range(int(xs_new[0]) + 1, int(xs_new[-1])):
                    rgb7[4, x] = c_mat_mid if (x < 9 or x > 23) else c_mat_hi
    # Trim 1px wide outer side rim (y=19..24)
    for y in range(19, 25):
        xs = np.where(m7[y])[0]
        if len(xs) > 0 and xs[0] <= 4:
            m7[y, xs[0]] = False
        if len(xs) > 0 and xs[-1] >= 29:
            m7[y, xs[-1]] = False
    cells_9[7] = apply_clean_reoutline("backpack", m7, rgb7, 3, out_rgb, palette_set)

    assert np.array_equal(np.array(cells_9[1]), frozen_sse), "BACKPACK SSE was accidentally modified!"
    assert np.array_equal(np.array(cells_9[5]), frozen_ene), "BACKPACK ENE was accidentally modified!"
    return cells_9


def main():
    ensure_draft_dir()
    polished_sheets = {}
    cell_sizes = {}

    for pname in PART_NAMES:
        info = analyze_part(pname)
        cw, ch = info["cell_size"]
        cell_sizes[pname] = (cw, ch)
        im9 = Image.open(DRAFT_DIR / f"{pname}_9_sheet.png").convert("RGBA")
        cells_9 = [im9.crop((c * cw, 0, (c + 1) * cw, ch)) for c in range(9)]

        if pname == "head":
            cells_9 = polish_head_pass3(cells_9, info)
        elif pname == "torso":
            cells_9 = polish_torso_pass3(cells_9, info)
        else:
            cells_9 = polish_backpack_pass3(cells_9, info)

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

        out_path = DRAFT_DIR / f"{pname}_9_sheet.png"
        out_sheet.save(out_path, optimize=False)
        polished_sheets[pname] = cells_9
        print(f"Pass 3 saved {out_path}")

    # Rebuild parts_9angle_draft.png
    scale = 4
    pad_l, pad_t = 92, 42
    raw_w = 9 * GRID_CW
    raw_h = 3 * GRID_CH
    draft_prev = Image.new("RGBA", (pad_l + raw_w * scale + 16, pad_t + raw_h * scale + 16), (122, 125, 130, 255))
    raw_combo = Image.new("RGBA", (raw_w, raw_h), (0, 0, 0, 0))

    for r_idx, pname in enumerate(PART_NAMES):
        cw, ch = cell_sizes[pname]
        x_off = (GRID_CW - cw) // 2
        y_off = GRID_CH - ch
        for c_idx in range(9):
            raw_combo.paste(polished_sheets[pname][c_idx], (c_idx * GRID_CW + x_off, r_idx * GRID_CH + y_off))

    draft_prev.alpha_composite(raw_combo.resize((raw_w * scale, raw_h * scale), Image.NEAREST), (pad_l, pad_t))
    draw = ImageDraw.Draw(draft_prev)

    for r_idx, pname in enumerate(PART_NAMES):
        ry0 = pad_t + r_idx * GRID_CH * scale
        draw.text((10, ry0 + GRID_CH * scale // 2 - 6), pname.upper(), fill=(245, 245, 248, 255))
        for c_idx in range(9):
            cx0 = pad_l + c_idx * GRID_CW * scale
            outline_col = (240, 200, 90, 180) if c_idx % 2 == 1 else (55, 58, 64, 170)
            draw.rectangle([cx0, ry0, cx0 + GRID_CW * scale - 1, ry0 + GRID_CH * scale - 1], outline=outline_col)

    for c_idx, lbl in enumerate(COL_LABELS_9):
        cx0 = pad_l + c_idx * GRID_CW * scale
        if c_idx % 2 == 1:
            txt = f"{lbl} [NEW]"
            draw.text((cx0 + GRID_CW * scale // 2 - len(txt) * 3, 14), txt, fill=(255, 224, 110, 255))
        else:
            draw.text((cx0 + GRID_CW * scale // 2 - len(lbl) * 3, 14), lbl, fill=(240, 242, 245, 255))

    draft_path = DRAFT_DIR / "parts_9angle_draft.png"
    draft_prev.save(draft_path, optimize=False)
    print(f"Pass 3 saved preview: {draft_path}")


if __name__ == "__main__":
    main()
