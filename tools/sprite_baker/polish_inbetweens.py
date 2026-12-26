import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import (
    PARTS_DIR,
    DRAFT_DIR,
    PART_NAMES,
    COL_LABELS_9,
    GRID_CW,
    GRID_CH,
    ensure_draft_dir,
    analyze_part,
    get_bbox,
)
from inpaint_inbetweens import apply_clean_reoutline, row_spans


def snap_palette(rgb_tuple, palette_set, pal_arr):
    if rgb_tuple in palette_set:
        return rgb_tuple
    d2 = np.sum((pal_arr - np.array(rgb_tuple, dtype=np.int32)) ** 2, axis=1)
    return tuple(int(v) for v in pal_arr[int(np.argmin(d2))])


def sample_median_color(cell_imgs, cond_fn, palette_set, pal_arr):
    pts = []
    for im in cell_imgs:
        arr = np.array(im)
        h, w, _ = arr.shape
        for y in range(h):
            for x in range(w):
                r, g, b, a = [int(v) for v in arr[y, x]]
                if a > 0 and cond_fn(r, g, b):
                    pts.append((r, g, b))
    if not pts:
        return tuple(int(v) for v in pal_arr[0])
    mr = int(np.median([p[0] for p in pts]))
    mg = int(np.median([p[1] for p in pts]))
    mb = int(np.median([p[2] for p in pts]))
    return snap_palette((mr, mg, mb), palette_set, pal_arr)


def clamp_odd_bbox_mask(mask, mask_a, mask_b, target_w_min, target_w_max, target_top, target_bot):
    """Ensure mask width per-row & overall never exceeds max(A, B) and obeys target bounds."""
    h, w = mask.shape
    out = mask.copy()
    out[:target_top, :] = False
    out[target_bot + 1 :, :] = False
    # Remove trailing isolated pixels outside overall bbox width if needed
    xs = np.where(np.any(out, axis=0))[0]
    if len(xs) > 0:
        cur_w = int(xs[-1] - xs[0] + 1)
        if cur_w > target_w_max:
            trim = cur_w - target_w_max
            # Trim excess from the widest side cleanly
            l_trim = trim // 2
            r_trim = trim - l_trim
            if l_trim > 0:
                out[:, : int(xs[0]) + l_trim] = False
            if r_trim > 0:
                out[:, int(xs[-1]) - r_trim + 1 :] = False
    return out


def polish_head(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]
    cw, ch = info["cell_size"]  # 40x36

    # Key head colors from master palette
    c_helm_mid = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 68 <= (0.299*r+0.587*g+0.114*b) <= 105 and abs(r-b) < 18, palette_set, pal_arr)
    c_helm_hi = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 105 < (0.299*r+0.587*g+0.114*b) <= 135 and abs(r-b) < 18, palette_set, pal_arr)
    c_helm_dark = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: 46 <= (0.299*r+0.587*g+0.114*b) < 68 and abs(r-b) < 18, palette_set, pal_arr)
    c_rust = sample_median_color([cells_9[4], cells_9[6]], lambda r, g, b: r > b + 20 and 65 < r < 145 and g < 115, palette_set, pal_arr)
    c_blue_mid = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: b > r + 35 and b > 120, palette_set, pal_arr)
    c_blue_hi = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: b > r + 45 and b > 165, palette_set, pal_arr)
    c_blue_dark = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: b > r + 20 and 75 <= b <= 125, palette_set, pal_arr)
    c_skin_lit = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: r > b + 40 and r > 185 and g > 140, palette_set, pal_arr)
    c_skin_sh = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: r > b + 35 and 130 < r <= 185 and g > 90, palette_set, pal_arr)

    # ---- COL 1: SSE ----
    arr1 = np.array(cells_9[1])
    m1 = arr1[:, :, 3] > 0
    rgb1 = arr1[:, :, :3].copy()
    # Thin right dark ear-pad ~1px (y=20..26, x>=34) and round lower right jawline (y=27..32)
    for y in range(20, 27):
        xs = np.where(m1[y])[0]
        if len(xs) > 0 and xs[-1] >= 36:
            m1[y, xs[-1]] = False
    for y in range(28, 33):
        xs = np.where(m1[y])[0]
        if len(xs) > 0 and xs[-1] >= 31 - (y - 28):
            m1[y, xs[-1]] = False
    # Remove any dark ear-pad blob thickening inside x=31..33 y=21..25
    for y in range(21, 26):
        for x in range(30, 33):
            if m1[y, x]:
                r, g, b = [int(v) for v in rgb1[y, x]]
                if 0.299*r+0.587*g+0.114*b < 48 and x < 33:
                    rgb1[y, x] = c_skin_sh if y in (24, 25) else c_blue_dark
    cells_9[1] = apply_clean_reoutline("head", m1, rgb1, 2, out_rgb, palette_set)

    # ---- COL 3: ESE ----
    arr3 = np.array(cells_9[3])
    m3 = arr3[:, :, 3] > 0
    rgb3 = arr3[:, :, :3].copy()
    # Slim back-left helmet crown ~2px (y=10..27, left edge shifted right +2px) so it doesn't bulge past SE/E
    for y in range(10, 28):
        xs = np.where(m3[y])[0]
        if len(xs) == 0:
            continue
        lx = int(xs[0])
        target_l = 6 if y < 18 else (5 if y < 25 else 7)
        if lx < target_l:
            m3[y, lx:target_l] = False
    # Clean blue headset into intact tilted oval (y=18..25, x=11..18), removing internal dark/gray split line
    oval_pts = [
        (18, 12, 17),
        (19, 11, 18),
        (20, 11, 18),
        (21, 11, 18),
        (22, 11, 18),
        (23, 12, 17),
        (24, 13, 17),
    ]
    for oy, ox0, ox1 in oval_pts:
        for ox in range(ox0, ox1 + 1):
            if not m3[oy, ox]:
                continue
            if oy == 24 or ox == ox1:
                rgb3[oy, ox] = out_rgb
            elif oy == 18 or ox == ox0:
                rgb3[oy, ox] = c_blue_dark
            elif oy in (20, 21) and ox in (13, 14, 15):
                rgb3[oy, ox] = c_blue_hi
            else:
                rgb3[oy, ox] = c_blue_mid
    # Smooth bottom chinstrap curve (y=30..33)
    for y, l_keep, r_keep in [(30, 14, 30), (31, 15, 29), (32, 17, 27), (33, 19, 25)]:
        m3[y, :l_keep] = False
        m3[y, r_keep + 1 :] = False
        m3[y, l_keep : r_keep + 1] = True
        for x in range(l_keep + 1, r_keep):
            if y < 32:
                rgb3[y, x] = c_skin_sh if x < l_keep + 3 else c_skin_lit
    cells_9[3] = apply_clean_reoutline("head", m3, rgb3, 2, out_rgb, palette_set)

    # ---- COL 5: ENE (priority: narrower width between E and NE, shorter visor ~45%, clean top crown without horizontal stripes) ----
    arr5 = np.array(cells_9[5])
    arr6 = np.array(cells_9[6])
    arr4 = np.array(cells_9[4])
    m5 = arr5[:, :, 3] > 0
    rgb5 = arr5[:, :, :3].copy()

    # Replace stretched horizontal crown stripes (y=3..11) cleanly from NE(col 6) centered, avoiding horizontal smearing
    for y in range(3, 13):
        xs5 = np.where(m5[y])[0]
        if len(xs5) == 0:
            continue
        for x in range(int(xs5[0]), int(xs5[-1]) + 1):
            # Sample NE crown 1:1 horizontally centered (zero horizontal stretch!)
            sx = int(np.clip(x, 0, cw - 1))
            if arr6[y, sx, 3] > 0:
                rgb5[y, x] = arr6[y, sx, :3]
            else:
                rgb5[y, x] = c_helm_mid
        # Add clean compact 2x2 / 3x2 rust accents on upper dome matching NE/E style
        if y in (4, 5):
            for rx in (16, 17, 18):
                if m5[y, rx]:
                    rgb5[y, rx] = c_rust
        if y in (7, 8):
            for rx in (24, 25):
                if m5[y, rx]:
                    rgb5[y, rx] = c_rust

    # Slim helmet width on ENE: pull back-left in 1-2px AND shorten right visor from x=37 -> x=34..35 (~45% visor)
    for y in range(2, 34):
        xs = np.where(m5[y])[0]
        if len(xs) == 0:
            continue
        # Left side slimming: keep center near cx=20.0 (narrower crown/back)
        if 6 <= y <= 24:
            min_l = 6 if y < 12 else (5 if y < 22 else 6)
            if xs[0] < min_l:
                m5[y, xs[0] : min_l] = False
        # Right visor brim progressive shorten (y=14..21): E is x=37, NE tiny brim x=37/34, ENE visor tip stops cleanly at x=34..35
        if 14 <= y <= 17:
            max_r = 34 if y == 15 else (35 if y in (16, 17) else 33)
            if xs[-1] > max_r:
                m5[y, max_r + 1 :] = False
        elif 18 <= y <= 20:
            max_r = 35 if y == 18 else 32
            if xs[-1] > max_r:
                m5[y, max_r + 1 :] = False
        elif 21 <= y <= 29:
            max_r = 31 if y < 27 else 30
            if xs[-1] > max_r:
                m5[y, max_r + 1 :] = False
                # Keep warm skin jaw visible on right edge of face
                for sx in range(max_r - 3, max_r):
                    if m5[y, sx]:
                        rgb5[y, sx] = c_skin_lit if y >= 24 else c_skin_sh

    # Clean visor rim dark line at y=18..19 (x=28..35)
    for vx in range(27, 35):
        if m5[18, vx]:
            rgb5[18, vx] = c_helm_dark
        if m5[19, vx] and vx < 32:
            rgb5[19, vx] = out_rgb

    cells_9[5] = apply_clean_reoutline("head", m5, rgb5, 2, out_rgb, palette_set)

    # ---- COL 7: NNE ----
    arr7 = np.array(cells_9[7])
    m7 = arr7[:, :, 3] > 0
    rgb7 = arr7[:, :, :3].copy()
    # Clean 1px dark left bump (y=18..24)
    for y in range(18, 25):
        xs = np.where(m7[y])[0]
        if len(xs) > 0 and xs[0] <= 4:
            m7[y, xs[0]] = False
            if xs[0] + 1 < cw and m7[y, xs[0] + 1]:
                rgb7[y, xs[0] + 1] = c_helm_dark
    cells_9[7] = apply_clean_reoutline("head", m7, rgb7, 2, out_rgb, palette_set)

    return cells_9


def build_crisp_belt_zone(m_mask, rgb, col, c_belt_hi, c_belt_mid, c_belt_sh, c_buckle_hi, c_buckle_mid, c_outline):
    """
    Reconstruct clean belt & separated pouches (y=28..36) using crisp blocks + 1px dark vertical dividers,
    strictly locked inside [left, right] width of neighbors.
    """
    h, w = m_mask.shape
    # Determine belt x-span from y=28..31
    belt_xs = []
    for y in range(28, 32):
        xs = np.where(m_mask[y])[0]
        if len(xs) > 0:
            belt_xs.extend([int(xs[0]), int(xs[-1])])
    bl = min(belt_xs) if belt_xs else 5
    br = max(belt_xs) if belt_xs else 30

    # Define angle-specific crisp pouch slots (x0, x1, kind) with 1px dark gaps/dividers
    if col == 1:  # SSE (bl~4..5, br~31..32, w<=29)
        bl, br = max(bl, 4), min(br, 32)
        slots = [
            (bl, bl + 5, "pouch"),       # left side pouch
            (bl + 7, bl + 11, "pouch"),  # front-left pouch
            (bl + 13, bl + 16, "buckle"),# silver gray buckle (slightly right of center!)
            (bl + 18, bl + 22, "pouch"), # front-right pouch
            (bl + 24, br, "pouch"),      # far-right slim pouch
        ]
    elif col == 3:  # ESE (bl~6, br~30, w<=25)
        bl, br = max(bl, 6), min(br, 30)
        slots = [
            (bl, bl + 5, "pouch"),       # back-left pouch
            (bl + 7, bl + 12, "pouch"),  # side pouch
            (bl + 14, bl + 18, "pouch"), # front-side pouch
            (bl + 20, br, "buckle_edge"),# thin buckle sliver at front right
        ]
    elif col == 5:  # ENE (bl~6..7, br~29, w<=24)
        bl, br = max(bl, 7), min(br, 29)
        slots = [
            (bl, bl + 5, "pouch"),       # side pouch
            (bl + 7, bl + 13, "pouch"),  # rear-side pouch
            (bl + 15, br, "pouch"),      # rear pouch
        ]
    else:  # NNE (col 7, bl~4, br~32, w<=29)
        bl, br = max(bl, 4), min(br, 32)
        slots = [
            (bl, bl + 5, "pouch"),
            (bl + 7, bl + 12, "pouch"),
            (bl + 14, bl + 20, "pouch"),
            (bl + 22, br, "pouch"),
        ]

    # Clear belt rows y=28..36 inside mask and repaint clean belt band + separated pouches
    m_mask[28:37, :] = False

    # Belt strap across y=28..30
    m_mask[28:31, bl : br + 1] = True
    for y in range(28, 31):
        for x in range(bl, br + 1):
            rgb[y, x] = c_belt_sh if y == 28 else c_belt_mid

    # Paint each pouch cleanly from y=29..35 (with natural notch gap between pouches on y=34..36!)
    for idx, (s0, s1, kind) in enumerate(slots):
        if s1 <= s0:
            continue
        p_bot = 33 if kind == "buckle" else (33 if kind == "buckle_edge" else 35)
        m_mask[29 : p_bot + 1, s0 : s1 + 1] = True
        if p_bot == 35 and (s1 - s0) >= 3:
            # Rounded bottom corner on y=36 for main leather pouches matching S/SE/E/NE
            m_mask[36, s0 + 1 : s1] = True
        for y in range(29, p_bot + 1):
            for x in range(s0, s1 + 1):
                if kind in ("buckle", "buckle_edge"):
                    rgb[y, x] = c_buckle_hi if (y == 31 and x > s0) else c_buckle_mid
                else:
                    if y == 30:
                        rgb[y, x] = c_belt_hi  # crisp top flap highlight
                    elif y >= 34:
                        rgb[y, x] = c_belt_sh
                    else:
                        rgb[y, x] = c_belt_mid
        if p_bot == 35 and (s1 - s0) >= 3:
            for x in range(s0 + 1, s1):
                rgb[36, x] = c_outline

        # Crisp 1px dark vertical divider between slots
        div_x = s1 + 1
        if idx < len(slots) - 1 and div_x < br:
            m_mask[29:35, div_x] = True
            for y in range(29, 35):
                rgb[y, div_x] = c_outline


def straighten_neck(m_mask, rgb, cx_neck, neck_w, top_y, c_skin_lit, c_skin_sh, c_vest_mid):
    """Straighten neck column cleanly (y=top_y..top_y+3) and bridge collar neatly without notch gaps."""
    for y in range(1, top_y + 4):
        xs = np.where(m_mask[y])[0]
        for x in xs:
            r, g, b = [int(v) for v in rgb[y, x]]
            if y < top_y + 3 or (r > b + 25 and r > 135):
                m_mask[y, x] = False
    x0 = cx_neck - neck_w // 2
    x1 = x0 + neck_w - 1
    for y in range(top_y, top_y + 4):
        m_mask[y, x0 : x1 + 1] = True
        for x in range(x0, x1 + 1):
            rgb[y, x] = c_skin_sh if x == x1 else c_skin_lit
    # Fill collar shoulders around neck base (y=top_y+3..top_y+4) cleanly
    for x in range(x0 - 3, x1 + 4):
        if x < x0 or x > x1:
            if not m_mask[top_y + 4, x] and np.any(m_mask[top_y + 5 : top_y + 8, x]):
                m_mask[top_y + 4, x] = True
                rgb[top_y + 4, x] = c_vest_mid


def polish_torso(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]

    c_vest_mid = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: 68 <= (0.299*r+0.587*g+0.114*b) <= 95 and abs(r-b) < 16, palette_set, pal_arr)
    c_vest_sh = sample_median_color([cells_9[2], cells_9[4]], lambda r, g, b: 48 <= (0.299*r+0.587*g+0.114*b) < 68 and abs(r-b) < 16, palette_set, pal_arr)
    c_belt_hi = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 28 and 115 <= r <= 155 and g > 75, palette_set, pal_arr)
    c_belt_mid = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 22 and 80 <= r < 115 and g > 50, palette_set, pal_arr)
    c_belt_sh = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 15 and 52 <= r < 80, palette_set, pal_arr)
    c_buckle_hi = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: (0.299*r+0.587*g+0.114*b) > 130 and abs(r-b) < 14, palette_set, pal_arr)
    c_buckle_mid = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: 96 <= (0.299*r+0.587*g+0.114*b) <= 130 and abs(r-b) < 14, palette_set, pal_arr)
    c_skin_lit = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 35 and r > 175 and g > 110, palette_set, pal_arr)
    c_skin_sh = sample_median_color([cells_9[0], cells_9[2]], lambda r, g, b: r > b + 30 and 125 < r <= 175 and g > 75, palette_set, pal_arr)

    for col in (1, 3, 5, 7):
        arr = np.array(cells_9[col])
        m = arr[:, :, 3] > 0
        rgb = arr[:, :, :3].copy()

        if col in (3, 5):
            # Straighten neck vertically at y=3..6 centered at x=18 (locks top=3, h=34 matching S/SE/NE/N!)
            straighten_neck(m, rgb, 18, 6, 3, c_skin_lit, c_skin_sh, c_vest_mid)

        if col == 5:
            # Slim ENE chest strictly between E(21) and NE(28) (~23-24px max), round top-left shoulder 1-2px
            for y in range(6, 28):
                xs = np.where(m[y])[0]
                if len(xs) == 0:
                    continue
                if y < 10:
                    min_l = 10 - (y - 6)
                    if xs[0] < min_l:
                        m[y, xs[0] : min_l] = False
                elif 10 <= y <= 27:
                    if xs[-1] - xs[0] + 1 > 24:
                        m[y, xs[-1]] = False
                        rgb[y, xs[-1] - 1] = c_vest_sh

        if col == 7:
            # Smooth 1px upper-left shoulder corner on NNE
            for y in (6, 7):
                xs = np.where(m[y])[0]
                if len(xs) > 0 and xs[0] <= 7:
                    m[y, xs[0]] = False

        # Reconstruct crisp zone-separated belt & pouches
        build_crisp_belt_zone(m, rgb, col, c_belt_hi, c_belt_mid, c_belt_sh, c_buckle_hi, c_buckle_mid, out_rgb)
        cells_9[col] = apply_clean_reoutline("torso", m, rgb, 3, out_rgb, palette_set)

    return cells_9


def polish_backpack(cells_9, info):
    palette_set = set(info["palette"])
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)
    out_rgb = info["outline_rgb"]

    c_pack_mid = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > b + 20 and 78 <= r <= 112 and g > 48, palette_set, pal_arr)
    c_pack_hi = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > b + 24 and 112 < r <= 145 and g > 68, palette_set, pal_arr)
    c_pack_sh = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > b + 15 and 50 <= r < 78, palette_set, pal_arr)
    c_mat_mid = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > g + 5 and g > b + 20 and 135 <= r <= 175, palette_set, pal_arr)
    c_mat_hi = sample_median_color([cells_9[2], cells_9[6]], lambda r, g, b: r > g + 5 and g > b + 24 and r > 175, palette_set, pal_arr)

    # ---- COL 1: SSE ----
    arr1 = np.array(cells_9[1])
    m1 = arr1[:, :, 3] > 0
    rgb1 = arr1[:, :, :3].copy()
    # Clean 1-2px vertical dark smudge inside left side pocket (y=17..26, x=8..13)
    for y in range(17, 27):
        for x in range(8, 14):
            if m1[y, x]:
                r, g, b = [int(v) for v in rgb1[y, x]]
                if 0.299*r+0.587*g+0.114*b < 46:
                    rgb1[y, x] = c_pack_sh if y in (17, 21) else c_pack_mid
    cells_9[1] = apply_clean_reoutline("backpack", m1, rgb1, 3, out_rgb, palette_set)

    # ---- COL 3: ESE ----
    arr3 = np.array(cells_9[3])
    m3 = arr3[:, :, 3] > 0
    rgb3 = arr3[:, :, :3].copy()
    # Smooth & round top-right curve of cream matras (y=3..7, x=19..24)
    for y, r_end in [(3, 21), (4, 23), (5, 24), (6, 24), (7, 24)]:
        xs = np.where(m3[y])[0]
        if len(xs) > 0:
            for x in range(int(xs[0]) + 1, r_end + 1):
                m3[y, x] = True
                if y == 3:
                    rgb3[y, x] = out_rgb
                elif y == 4 or x == r_end:
                    rgb3[y, x] = c_mat_mid
                else:
                    rgb3[y, x] = c_mat_hi if x < r_end - 2 else c_mat_mid
            if y == 3:
                m3[3, r_end + 1 :] = False
    # Clean dark speckles on left side pocket (y=16..27, x=7..13)
    for y in range(16, 27):
        for x in range(7, 13):
            if m3[y, x]:
                r, g, b = [int(v) for v in rgb3[y, x]]
                if 0.299*r+0.587*g+0.114*b < 46 and x > 8:
                    rgb3[y, x] = c_pack_sh if y in (17, 24) else c_pack_mid
    # Add subtle 1-2px curved hint of right shoulder strap peeking out cleanly on right edge (y=14..21)
    for y in range(14, 22):
        xs = np.where(m3[y])[0]
        if len(xs) > 0:
            rx = min(31, int(xs[-1]) + 1)
            m3[y, rx] = True
            rgb3[y, rx] = out_rgb
            if y in (15, 16, 17, 18, 19, 20):
                rgb3[y, rx - 1] = c_pack_sh
    cells_9[3] = apply_clean_reoutline("backpack", m3, rgb3, 3, out_rgb, palette_set)

    # ---- COL 5: ENE (priority: clean bottom-right pocket staircase speckles + round matras right tip) ----
    arr5 = np.array(cells_9[5])
    m5 = arr5[:, :, 3] > 0
    rgb5 = arr5[:, :, :3].copy()
    # Clean dark diagonal staircase speckles inside front pocket bottom-right (y=23..30, x=15..24)
    for y in range(23, 31):
        for x in range(15, 24):
            if m5[y, x]:
                if m5[y, x + 1] and m5[y + 1, x]:
                    r, g, b = [int(v) for v in rgb5[y, x]]
                    if 0.299*r+0.587*g+0.114*b < 54:
                        if y == 24 and 15 <= x <= 21:
                            rgb5[y, x] = c_pack_sh
                        else:
                            rgb5[y, x] = c_pack_hi if y in (25, 26) else c_pack_mid
    # Smooth & round top-right corner of matras (y=3..9) cleanly
    m5[3, 19:22] = False
    for y, r_mat in [(3, 18), (4, 20), (5, 21), (6, 22)]:
        xs = np.where(m5[y])[0]
        if len(xs) > 0 and xs[-1] > r_mat:
            m5[y, r_mat + 1 :] = False
        if m5[y, r_mat - 1]:
            rgb5[y, r_mat - 1] = c_mat_mid
    cells_9[5] = apply_clean_reoutline("backpack", m5, rgb5, 3, out_rgb, palette_set)

    # ---- COL 7: NNE (lower matras top 1-2px & trim 1px left/right so it doesn't swell larger than NE/N) ----
    arr7 = np.array(cells_9[7])
    m7 = arr7[:, :, 3] > 0
    rgb7 = arr7[:, :, :3].copy()
    # Lower matras corners: y=2 only central flat dome x=9..23 (matching N's rounded top!), trim 1px left/right of matras (y=3..9)
    m7[2, :] = False
    m7[2, 9:24] = True
    for x in range(9, 24):
        rgb7[2, x] = out_rgb
    for y in range(3, 10):
        xs = np.where(m7[y])[0]
        if len(xs) > 0:
            if xs[0] <= 4:
                m7[y, xs[0]] = False
            if xs[-1] >= 28:
                m7[y, xs[-1]] = False
        if y == 3:
            for x in range(6, 27):
                if m7[3, x]:
                    rgb7[3, x] = out_rgb if (x < 9 or x > 23) else c_mat_mid
    # Also trim 1px outer bulge at y=20..21 left side if <=4
    for y in (20, 21):
        xs = np.where(m7[y])[0]
        if len(xs) > 0 and xs[0] <= 4:
            m7[y, xs[0]] = False
    cells_9[7] = apply_clean_reoutline("backpack", m7, rgb7, 2, out_rgb, palette_set)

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
            cells_9 = polish_head(cells_9, info)
        elif pname == "torso":
            cells_9 = polish_torso(cells_9, info)
        else:
            cells_9 = polish_backpack(cells_9, info)

        # Strict audit: binary alpha & 100% palette membership + save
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
        print(f"Polished & saved {out_path}")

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
    print(f"Saved polished preview: {draft_path}")


if __name__ == "__main__":
    main()
