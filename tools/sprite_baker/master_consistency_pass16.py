import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir
from polish_pass4_16dir import PARTS_16_DIR, export_parts_final_sheet
from build_lower_weapon_9angle import (
    load_cols, save_sheet, extract_palette, quantize_to_palette,
    bbox_info, apply_binary_outline, build_fullbody_gif,
    build_pelvis_9, build_boot_9, build_weapon_9
)
from build_9angle_blueprint import PARTS_DIR


def nearest_in_subset(rgb: np.ndarray, pal: np.ndarray) -> tuple[int, int, int, int]:
    return quantize_to_palette(rgb, pal)


def rebuild_head_9() -> list[np.ndarray]:
    p = PARTS_16_DIR / "head_9_sheet.png"
    cols = load_cols(p, 9)
    pal = extract_palette(cols)

    c0, c1, c2, c3, c4, c5, c6, c7, c8 = [c.copy() for c in cols]

    # Sample key exact colors from HEAD E (c4) and HEAD NE (c6)
    OUT = tuple(int(v) for v in c6[18, 4]) if c6[18, 4, 3] > 0 else (30, 22, 20, 255)
    # Use darkest color in palette as clean outline
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])
    OUT = (*dark_rgb, 255)

    # Sample true brown hair & slate helmet tones (avoiding accidental black outline picks)
    HAIR_DK = (76, 51, 35, 255)
    HAIR_MID = (104, 69, 46, 255)
    PEACH_HI = tuple(int(v) for v in c4[26, 30])
    PEACH_SH = tuple(int(v) for v in c4[28, 30])
    BROW_SH = (128, 86, 56, 255)  # Warm medium-dark under-visor brow shadow matching c4[22,30]
    HELM_MID = (82, 86, 94, 255)
    HELM_SH = (62, 66, 74, 255)

    # =========================================================================
    # 1) REBUILD HEAD ENE (col 5) FROM HEAD NE (col 6) FULL DOME BASE
    # =========================================================================
    c5 = c6.copy()

    # Step 1a: Remove ONLY the old '+' pixels (including dimmer anti-edge halo) on c6 (y=11..16, x=25..31)
    for y in range(11, 16):
        for x in range(25, 32):
            if c5[y, x, 3] == 0:
                continue
            r, g, b, _ = [int(v) for v in c5[y, x]]
            if r > 74 and abs(r - b) < 22:
                c5[y, x] = c6[y, x - 6] if (x - 6 >= 8 and c6[y, x - 6, 3] > 0) else HELM_MID

    # Step 1b: Cleanly cover c6's old earcup region (y=17..30, x=22..32) with smooth helmet/shadow/hair
    for y in range(17, 32):
        for x in range(15, 34):
            if c5[y, x, 3] == 0:
                continue
            r, g, b, _ = [int(v) for v in c5[y, x]]
            is_blue = b > r + 15
            if is_blue or (x >= 22 and y >= 18 and y <= 30 and max(r, g, b) < 60):
                if y <= 18:
                    c5[y, x] = c6[y, x - 7] if c6[y, x - 7, 3] > 0 else HELM_MID
                elif y == 19:
                    c5[y, x] = OUT if x >= 27 else HELM_SH
                elif y <= 24:
                    c5[y, x] = BROW_SH
                elif y <= 29:
                    c5[y, x] = HAIR_MID if x < 28 else HAIR_DK
                else:
                    c5[y, x] = HAIR_DK

    # Step 1c: Verbatim chunky '+' mark copied from HEAD E (c4 y=11..16, x=11..16) -> midpoint x=19..23
    plus_patch = c4[11:16, 11:16].copy()
    for dy in range(5):
        for dx in range(5):
            r, g, b, a = [int(v) for v in plus_patch[dy, dx]]
            if a > 0 and max(r, g, b) > 95 and abs(r - b) < 22:
                c5[11 + dy, 19 + dx] = plus_patch[dy, dx]

    # Step 1d: Smooth visor rim (no bright pixels at y=20), natural 4-5px peach cheek, clean hair, zero dangling chinstrap
    c5[19, 27:38] = OUT
    c5[20, 29:35] = BROW_SH
    for y in range(21, 32):
        if y <= 24:
            end_x = 34 if y <= 23 else 35
            c5[y, 26:end_x] = BROW_SH
            c5[y, end_x] = OUT
            c5[y, end_x + 1:] = (0, 0, 0, 0)
        elif y <= 28:
            c5[y, 24:30] = HAIR_MID if y <= 27 else HAIR_DK
            cheek_l = 30 if y >= 26 else 31
            c5[y, cheek_l:35] = PEACH_HI if y <= 27 else PEACH_SH
            c5[y, 35] = OUT
            c5[y, 36:] = (0, 0, 0, 0)
        elif y == 29:
            c5[y, 22:30] = HAIR_MID
            c5[y, 30] = HAIR_DK
            c5[y, 31:34] = PEACH_SH
            c5[y, 34] = OUT
            c5[y, 35:] = (0, 0, 0, 0)
        elif y == 30:
            c5[y, 22:29] = HAIR_MID
            c5[y, 29:31] = HAIR_DK
            c5[y, 31:33] = PEACH_SH
            c5[y, 33] = OUT
            c5[y, 34:] = (0, 0, 0, 0)
        elif y == 31:
            c5[y, 26:32] = OUT
            c5[y, 32:] = (0, 0, 0, 0)
    # Remove diagonal dark seam scars inside hair y=25..30, x=24..30
    for y in range(25, 31):
        for x in range(24, 30):
            r, g, b, _ = [int(v) for v in c5[y, x]]
            if max(r, g, b) < 55:
                c5[y, x] = HAIR_MID if y >= 27 else HAIR_DK
    c5[32, 29:] = (0, 0, 0, 0)
    c5[32, 26:29] = OUT
    c5[33, 26:] = (0, 0, 0, 0)

    # Step 1e: Verbatim full oval blue earcup (including cup housing + highlight + 1px dark rim) from HEAD E (c4 y=17..28, x=9..18 -> midpoint x=15..24)
    ear_patch = c4[17:28, 9:18].copy()
    # Oval mask inside 11x9 ear_patch (center dy=5.0, dx=4.5, ry=4.7, rx=4.2) so full rounded oval transfers cleanly
    for dy in range(ear_patch.shape[0]):
        for dx in range(ear_patch.shape[1]):
            dist = ((dy - 4.8) / 4.8) ** 2 + ((dx - 4.4) / 4.3) ** 2
            if dist <= 1.05 and ear_patch[dy, dx, 3] > 0:
                c5[17 + dy, 15 + dx] = ear_patch[dy, dx]

    c5 = apply_binary_outline(c5, dark_rgb)

    # =========================================================================
    # 2) POLISH HEAD ESE (col 3) & HEAD SSE (col 1)
    # =========================================================================
    # ESE (col 3): round 1px flat lower-back edge (y=28..30, x=8..10) & tidy earcup pixels
    c3[28, 8] = (0, 0, 0, 0)
    c3[29, 8] = (0, 0, 0, 0)
    c3[29, 9] = (0, 0, 0, 0)
    c3[28, 9] = OUT
    c3[29, 10] = OUT
    # Tidy ESE earcup (y=17..26, x=9..18): copy crisp E earcup onto x=10..19
    ear_ese = c4[17:28, 9:18].copy()
    for dy in range(ear_ese.shape[0]):
        for dx in range(ear_ese.shape[1]):
            r, g, b, a = [int(v) for v in ear_ese[dy, dx]]
            if a > 0 and ((b > r + 15) or (dy in (0, 10) and 2 <= dx <= 6) or (max(r, g, b) < 50 and 1 <= dy <= 9)):
                if c3[17 + dy, 10 + dx, 3] > 0:
                    c3[17 + dy, 10 + dx] = OUT if max(r, g, b) < 50 else ear_ese[dy, dx]
    c3 = apply_binary_outline(c3, dark_rgb)

    # SSE (col 1): smooth 1px lower jaw corner (y=28..31, x=28..35) & tidy right earcup edge
    for y in range(28, 32):
        for x in range(30, 36):
            if y == 28 and x >= 31:
                c1[y, x] = (0, 0, 0, 0) if x >= 32 else OUT
            elif y == 29 and x >= 31:
                c1[y, x] = (0, 0, 0, 0)
            elif y == 30 and x >= 30:
                c1[y, x] = (0, 0, 0, 0) if x >= 31 else OUT
    c1[29, 30] = OUT
    # Clean stray detached pixels below/right of jaw
    c1[27, 34:] = (0, 0, 0, 0)
    # Tidy right earcup border on SSE (y=20..26, x=29..36)
    for y in range(21, 26):
        if c1[y, 35, 3] > 0:
            c1[y, 35] = OUT
    c1 = apply_binary_outline(c1, dark_rgb)

    res = [c0, c1, c2, c3, c4, c5, c6, c7, c8]
    save_sheet(res, p)
    shutil.copy2(p, DRAFT_DIR / p.name)
    return res


def polish_torso_9() -> list[np.ndarray]:
    p = PARTS_16_DIR / "torso_9_sheet.png"
    cols = load_cols(p, 9)
    pal = extract_palette(cols)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])
    OUT = (*dark_rgb, 255)

    c1 = cols[1].copy()  # SSE
    c7 = cols[7].copy()  # NNE
    c6 = cols[6]         # NE
    c8 = cols[8]         # N

    # Sample brown pouch tones from NNE/NE
    BRN_HI = tuple(int(v) for v in c6[31, 26]) if c6[31, 26, 3] > 0 else (112, 81, 49, 255)
    BRN_MID = tuple(int(v) for v in c6[32, 26]) if c6[32, 26, 3] > 0 else (86, 61, 39, 255)
    BRN_DK = tuple(int(v) for v in c6[34, 26]) if c6[34, 26, 3] > 0 else (62, 44, 30, 255)

    # 1) TORSO SSE (col 1): lower dark gap height between belt pouches cleanly without floating bottom teeth
    # Open 1px higher in the gaps (y=34) AND trim detached bottom fangs at y=35..36 cleanly into smooth pouches
    c1[35:37, 5:33] = (0, 0, 0, 0)
    # Re-close clean 1px bottom outline at y=34 across each pouch segment: [5..8], [10..12], [24..26], [28..31], buckle [15..20]
    for (p0, p1) in [(6, 8), (10, 12), (24, 26), (28, 30)]:
        c1[34, p0:p1 + 1] = OUT
    c1[34, 9] = (0, 0, 0, 0); c1[34, 13:15] = (0, 0, 0, 0); c1[34, 21:24] = (0, 0, 0, 0); c1[34, 27] = (0, 0, 0, 0)
    c1[33, 9] = OUT; c1[33, 27] = OUT
    c1[35, 16:21] = OUT  # center buckle bottom
    # Soften y=29 top pouch edge so it matches S & SE brown shading cleanly
    for x in [6, 7, 11, 12, 23, 24, 29, 30]:
        if c1[29, x, 3] > 0:
            c1[29, x] = BRN_MID
    c1 = apply_binary_outline(c1, dark_rgb)

    # 2) TORSO NNE (col 7): bevel outer corners 1px & give organic curve to the 4 belt pouches (no shutter stripes!)
    c7[28, 5] = (0, 0, 0, 0); c7[28, 6] = OUT; c7[28, 31] = (0, 0, 0, 0); c7[28, 30] = OUT
    pouch_ranges = [(4, 9), (11, 16), (18, 24), (26, 32)]
    for (px0, px1) in pouch_ranges:
        # Organic top-to-bottom brown pouch volume (bright top fold -> mid body -> subtle lower shadow, no flat bars)
        c7[30, px0 + 1 : px1] = BRN_HI
        c7[31, px0 + 1 : px1] = BRN_HI
        c7[32, px0 + 1 : px1] = BRN_MID
        c7[33, px0 + 1 : px1] = BRN_MID
        c7[34, px0 + 1 : px1] = BRN_DK
        # Subtle 2px flap crease dot in center only (like NE/N)
        midp = (px0 + px1) // 2
        c7[30, midp] = BRN_MID
        # Bottom corners y=35..36 rounded in by 1px
        c7[35, px0] = (0, 0, 0, 0)
        c7[35, px1] = (0, 0, 0, 0)
        c7[35, px0 + 1] = OUT
        c7[35, px1 - 1] = OUT
        c7[36, px0 : px0 + 2] = (0, 0, 0, 0)
        c7[36, px1 - 1 : px1 + 1] = (0, 0, 0, 0)
        c7[36, px0 + 2 : px1 - 1] = OUT
    c7[34, 4] = (0, 0, 0, 0); c7[34, 5] = OUT
    c7[34, 32] = (0, 0, 0, 0); c7[34, 31] = OUT
    c7 = apply_binary_outline(c7, dark_rgb)

    cols[1] = c1
    cols[7] = c7
    save_sheet(cols, p)
    shutil.copy2(p, DRAFT_DIR / p.name)
    return cols


def polish_backpack_ese() -> list[np.ndarray]:
    p = PARTS_16_DIR / "backpack_9_sheet.png"
    cols = load_cols(p, 9)
    pal = extract_palette(cols)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])
    OUT = (*dark_rgb, 255)

    # ONLY col 3 (ESE)! Strictly DO NOT modify col 4, 5, 6, 7!
    c3 = cols[3].copy()
    # 1) Round 1px top-right cream bedroll curve at y=4..6, x=22..25
    TAN_HI = tuple(int(v) for v in c3[5, 22]) if c3[5, 22, 3] > 0 else (162, 138, 91, 255)
    BRN_MID = (86, 62, 40, 255)
    BRN_HI = (112, 81, 49, 255)
    c3[4, 22] = (0, 0, 0, 0)
    c3[4, 21] = OUT
    c3[5, 23] = TAN_HI
    c3[5, 24] = OUT

    # 2) Calm excessive dark brown speckles inside left pocket of ESE (y=13..29, x=8..16)
    for y in range(13, 29):
        for x in range(8, 17):
            if c3[y, x, 3] == 0:
                continue
            r, g, b, _ = [int(v) for v in c3[y, x]]
            # Skip actual outer silhouette edge pixels
            is_outer = (c3[y, x - 1, 3] == 0 or c3[y, x + 1, 3] == 0 or c3[y - 1, x, 3] == 0 or c3[y + 1, x, 3] == 0)
            if is_outer:
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum < 45:
                c3[y, x] = BRN_MID if x <= 12 else BRN_HI

    c3 = apply_binary_outline(c3, dark_rgb)
    cols[3] = c3
    save_sheet(cols, p)
    shutil.copy2(p, DRAFT_DIR / p.name)
    return cols


def polish_and_promote_pelvis() -> list[np.ndarray]:
    # Always build idempotently from source parts/pelvis_sheet.png
    cols = build_pelvis_9(load_cols(PARTS_DIR / "pelvis_sheet.png", 5))
    src = DRAFT_DIR / "pelvis_9_sheet.png"
    pal = extract_palette(cols)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])
    OUT = (*dark_rgb, 255)
    CLOTH_DK = tuple(int(v) for v in cols[4][4, 10]) if cols[4][4, 10, 3] > 0 else (48, 48, 52, 255)

    # 1) Fix col 4 (E) top-right waist corner (y=1..3, x=14..22) so it sits flush horizontally under torso belt
    c4 = cols[4].copy()
    for x in range(8, 22):
        c4[1, x] = OUT
        c4[2, x] = CLOTH_DK if 8 <= x <= 20 else OUT
        if c4[3, x, 3] == 0 or max(int(v) for v in c4[3, x, :3]) < 48:
            if 9 <= x <= 20:
                c4[3, x] = CLOTH_DK
    c4[2, 21] = OUT; c4[3, 21] = CLOTH_DK; c4[3, 22] = OUT
    c4 = apply_binary_outline(c4, dark_rgb)
    cols[4] = c4

    # 2) Align center_x cleanly across all 9 columns around torso waist center (14.5..15.0 in 30px cell)
    for col_i in [0, 1]:
        shifted = np.zeros_like(cols[col_i])
        shifted[:, :-1] = cols[col_i][:, 1:]
        cols[col_i] = shifted

    save_sheet(cols, src)
    dst = PARTS_16_DIR / "pelvis_9_sheet.png"
    save_sheet(cols, dst)
    return cols


def polish_and_promote_boot() -> list[np.ndarray]:
    cols = build_boot_9(load_cols(PARTS_DIR / "boot_sheet.png", 5))
    src = DRAFT_DIR / "boot_only_9_sheet.png"
    pal = extract_palette(cols)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])

    # Match col 6 (NE) top cuff opening to ENE/NNE (open y=1 interior, keeping only side outline pixels)
    c6 = cols[6].copy()
    xs_r1 = np.where(c6[1, :, 3] > 0)[0]
    if len(xs_r1) > 2:
        lx, rx = int(xs_r1.min()), int(xs_r1.max())
        c6[1, lx + 1 : rx] = (0, 0, 0, 0)
    cols[6] = apply_binary_outline(c6, dark_rgb, skip_top_interior=True)

    save_sheet(cols, src)
    dst = PARTS_16_DIR / "boot_only_9_sheet.png"
    save_sheet(cols, dst)

    # Also build far-leg 25% darkened copy matching parts/boot_far_sheet.png
    far_cols = []
    for c in cols:
        fc = c.copy().astype(np.float32)
        m = fc[:, :, 3] > 0
        fc[m, 0] = np.clip(fc[m, 0] * 0.74, 0, 255)
        fc[m, 1] = np.clip(fc[m, 1] * 0.74, 0, 255)
        fc[m, 2] = np.clip(fc[m, 2] * 0.74, 0, 255)
        far_cols.append(fc.astype(np.uint8))
    save_sheet(far_cols, PARTS_16_DIR / "boot_only_far_9_sheet.png")
    return cols


def polish_and_promote_weapon() -> tuple[list[np.ndarray], list[dict]]:
    cols, _ = build_weapon_9(load_cols(PARTS_DIR / "weapon_sheet.png", 5))
    src = DRAFT_DIR / "weapon_9_sheet.png"
    save_sheet(cols, src)
    dst = PARTS_16_DIR / "weapon_9_sheet.png"
    save_sheet(cols, dst)

    # Consistent grip_px on SE (col 2) raised into upper-middle brown grip matching ESE/E/ENE/NE!
    coords = [
        {"grip": (22.5, 16.4), "muzzle": (22.5, 7.5), "cylinder": (22.5, 8.5), "flashlight": (22.5, 10.3)},  # 0 S
        {"grip": (21.6, 15.8), "muzzle": (30.3, 7.5), "cylinder": (24.8, 8.5), "flashlight": (26.7, 10.2)},  # 1 SSE
        {"grip": (21.0, 15.6), "muzzle": (38.5, 7.5), "cylinder": (26.5, 8.5), "flashlight": (30.9, 10.2)},  # 2 SE (raised cleanly!)
        {"grip": (20.9, 15.6), "muzzle": (39.3, 7.5), "cylinder": (27.0, 8.5), "flashlight": (31.9, 10.2)},  # 3 ESE
        {"grip": (20.8, 15.6), "muzzle": (40.5, 7.5), "cylinder": (27.5, 8.5), "flashlight": (32.9, 10.2)},  # 4 E
        {"grip": (20.9, 15.7), "muzzle": (38.3, 8.0), "cylinder": (26.8, 9.0), "flashlight": (31.1, 10.7)},  # 5 ENE
        {"grip": (21.0, 15.8), "muzzle": (37.5, 8.5), "cylinder": (26.0, 9.5), "flashlight": (29.9, 11.2)},  # 6 NE
        {"grip": (21.6, 16.0), "muzzle": (29.2, 8.5), "cylinder": (24.5, 9.0), "flashlight": (25.7, 11.0)},  # 7 NNE
        {"grip": (22.5, 16.2), "muzzle": (22.5, 6.0), "cylinder": (22.5, 8.5), "flashlight": (22.5, 8.8)},   # 8 N
    ]
    return cols, coords


def export_head_rebuilt_check(head_cols: list[np.ndarray]) -> None:
    s4 = 4
    cw, ch = 40 * s4, 36 * s4
    top_pad, bot_pad = 40, 20
    # 2 rows x 3 cols: Row 1: E | ENE | NE; Row 2: W | WNW | NW
    board = Image.new("RGBA", (3 * cw, top_pad + 2 * ch + bot_pad), (118, 122, 128, 255))
    draw = ImageDraw.Draw(board)
    top_specs = [("E (4)", head_cols[4], False), ("ENE (5) [REBUILT]", head_cols[5], False), ("NE (6)", head_cols[6], False)]
    bot_specs = [("W (4 flip)", head_cols[4], True), ("WNW (5 flip)", head_cols[5], True), ("NW (6 flip)", head_cols[6], True)]

    for r_i, specs in enumerate([top_specs, bot_specs]):
        y0 = top_pad + r_i * ch
        for c_i, (lbl, cell, fl) in enumerate(specs):
            x0 = c_i * cw
            im = Image.fromarray(cell, "RGBA")
            if fl:
                im = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            im4 = im.resize((cw, ch), Image.Resampling.NEAREST)
            board.alpha_composite(im4, (x0, y0))
            draw.rectangle([x0 + 2, y0 + 2, x0 + cw - 3, y0 + ch - 3], outline=(240, 215, 118, 255) if c_i == 1 else (90, 94, 100, 255))
            draw.text((x0 + 10, y0 + 6), lbl, fill=(255, 224, 112, 255) if c_i == 1 else (238, 240, 244, 255))

    out_p = DRAFT_DIR / "head_9_rebuilt_check.png"
    board.save(out_p, optimize=False)
    print(f"Exported head rebuild check: {out_p}")


def export_lower_weapon_final(pelvis_9, boot_9, weapon_9, weapon_coords) -> None:
    scale = 4
    cell_w, cell_h = 46 * scale, 28 * scale
    lbl_w = 96
    top_h = 56
    bot_h = 34
    rows = [("PELVIS", pelvis_9, (30, 20)), ("BOOT_ONLY", boot_9, (16, 14)), ("WEAPON", weapon_9, (44, 24))]
    board = Image.new("RGBA", (lbl_w + 9 * cell_w, top_h + len(rows) * cell_h + bot_h), (122, 125, 130, 255))
    draw = ImageDraw.Draw(board)

    for c in range(9):
        x0 = lbl_w + c * cell_w
        is_new = (c % 2 == 1)
        tag = f"{COL_LABELS_9[c]} [16-DIR]" if is_new else COL_LABELS_9[c]
        draw.text((x0 + 14, 18), tag, fill=(255, 224, 112, 255) if is_new else (238, 240, 244, 255))

    for r_i, (r_name, cols, (orig_w, orig_h)) in enumerate(rows):
        y0 = top_h + r_i * cell_h
        draw.text((12, y0 + cell_h // 2 - 6), r_name, fill=(242, 244, 248, 255))
        for c in range(9):
            x0 = lbl_w + c * cell_w
            is_new = (c % 2 == 1)
            draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], outline=(232, 205, 116, 255) if is_new else (105, 108, 114, 255))
            im = Image.fromarray(cols[c], "RGBA").resize((orig_w * scale, orig_h * scale), Image.Resampling.NEAREST)
            ox = x0 + (cell_w - orig_w * scale) // 2
            oy = y0 + (cell_h - orig_h * scale) // 2
            board.alpha_composite(im, (ox, oy))
            if r_name == "WEAPON":
                cd = weapon_coords[c]
                for key, col in [("grip", (0, 230, 255, 255)), ("muzzle", (255, 70, 60, 255)), ("cylinder", (255, 230, 40, 255)), ("flashlight", (60, 255, 110, 255))]:
                    px, py = cd[key]
                    mx = int(round(ox + px * scale)); my = int(round(oy + py * scale))
                    draw.ellipse([mx - 3, my - 3, mx + 3, my + 3], fill=col, outline=(20, 20, 24, 255))

    ly = top_h + len(rows) * cell_h + 10
    lx = lbl_w + 16
    for txt, col in [("GRIP", (0, 230, 255, 255)), ("MUZZLE", (255, 70, 60, 255)), ("CYLINDER", (255, 230, 40, 255)), ("FLASHLIGHT", (60, 255, 110, 255))]:
        draw.ellipse([lx, ly + 2, lx + 9, ly + 11], fill=col, outline=(20, 20, 24, 255))
        draw.text((lx + 14, ly), txt, fill=(242, 244, 248, 255))
        lx += 130

    out_p = DRAFT_DIR / "lower_weapon_9angle_final.png"
    board.save(out_p, optimize=False)
    print(f"Exported lower+weapon final audit: {out_p}")


def print_all_bboxes(parts_map: dict[str, list[np.ndarray]]) -> None:
    print("\n" + "=" * 78)
    print("ALL 6 PARTS BBOX AUDIT (0..8)")
    print("=" * 78)
    for name, cols in parts_map.items():
        print(f"--- {name} ---")
        infos = [bbox_info(c) for c in cols]
        for i, b in enumerate(infos):
            st = "KEY"
            if i % 2 == 1:
                lb, rb = infos[i - 1], infos[i + 1]
                ok = ((min(lb["w"], rb["w"]) - 1) <= b["w"] <= (max(lb["w"], rb["w"]) + 1)) and ((min(lb["h"], rb["h"]) - 1) <= b["h"] <= (max(lb["h"], rb["h"]) + 1))
                st = "PASS" if ok else "[FAIL]"
            print(f"  col {i} ({COL_LABELS_9[i]:3s}): w={b['w']:2d} h={b['h']:2d} top={b['top']:2d} bot={b['bottom']:2d} cx={b['center_x']:4.1f} [{st}]")


def main():
    ensure_draft_dir()
    head_9 = rebuild_head_9()
    torso_9 = polish_torso_9()
    pack_9 = polish_backpack_ese()
    pelvis_9 = polish_and_promote_pelvis()
    boot_9 = polish_and_promote_boot()
    weapon_9, weapon_coords = polish_and_promote_weapon()

    export_head_rebuilt_check(head_9)
    export_parts_final_sheet()
    export_lower_weapon_final(pelvis_9, boot_9, weapon_9, weapon_coords)
    build_fullbody_gif(pelvis_9, boot_9)

    print_all_bboxes({
        "HEAD": head_9,
        "TORSO": torso_9,
        "BACKPACK": pack_9,
        "PELVIS": pelvis_9,
        "BOOT_ONLY": boot_9,
        "WEAPON": weapon_9,
    })


if __name__ == "__main__":
    main()
