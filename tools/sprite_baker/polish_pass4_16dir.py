import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, DRAFT_DIR, COL_LABELS_9

PARTS_16_DIR = ROOT / "assets" / "sprites" / "player" / "parts_16dir"


def edit_backpack(path: Path) -> None:
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    cw = im.width // 9

    # --- 1) Clean BACKPACK ESE (col 3) ---
    c3 = arr[:, 3 * cw : 4 * cw].copy()
    # Smooth bedroll top-right curve & replace dark seam speckles in y=4..10
    c3[4, 22] = (33, 24, 21, 255)
    c3[4, 23] = (0, 0, 0, 0)
    c3[5, 23] = (162, 138, 91, 255)
    c3[5, 24] = (33, 24, 21, 255)
    # Replace dark speckles on bedroll lower roll (y=8..10, x=19..25)
    bedroll_clean = {
        (8, 19): (122, 97, 65, 255),
        (8, 20): (122, 97, 65, 255),
        (9, 21): (130, 104, 67, 255),
        (9, 22): (129, 104, 67, 255),
        (10, 20): (115, 92, 59, 255),
        (10, 21): (103, 76, 47, 255),
        (10, 25): (137, 111, 70, 255),
    }
    for (y, x), col in bedroll_clean.items():
        if c3[y, x, 3] > 0:
            c3[y, x] = col

    # Clean stray gray/dark speckles inside left/mid pocket & folds of ESE (y=17..26, x=15..26)
    for y in range(17, 27):
        for x in range(15, 27):
            r, g, b, a = [int(v) for v in c3[y, x]]
            if a == 0:
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            is_gray_speckle = (r - b) < 20 and lum > 55
            is_interior_dark = (lum < 48) and x in (17, 20, 21, 24, 25, 26) and not (y in (22, 27) and x >= 24)
            # Specifically target stray pocket blemishes while keeping main pocket vertical outline seam at x=25..26 when bordering empty space
            right_is_empty = (x + 1 < cw and c3[y, x + 1, 3] == 0)
            if right_is_empty:
                continue
            if is_gray_speckle:
                c3[y, x] = (112, 81, 49, 255) if y != 18 else (84, 60, 40, 255)
            elif is_interior_dark and not (y == 26 and x in (24, 25)) and not (y == 25 and x == 24):
                c3[y, x] = (106, 77, 47, 255)
    # Touch up remaining pocket seam points on col 3
    for (y, x) in [(17, 25), (18, 20), (18, 21), (24, 25), (25, 24), (25, 25), (26, 20), (26, 21)]:
        if c3[y, x, 3] > 0:
            c3[y, x] = (86, 61, 39, 255) if y in (18, 26) else (108, 78, 48, 255)
    arr[:, 3 * cw : 4 * cw] = c3

    # --- 2) Thicken BACKPACK E (col 4) body +2-3 px & tighten strap gap ---
    c4 = arr[:, 4 * cw : 5 * cw].copy()
    OUT = (30, 22, 20, 255)
    TAN_HI = (155, 130, 89, 255)
    TAN_MID = (139, 113, 74, 255)
    TAN_DK = (112, 88, 56, 255)
    BRN_HI = (114, 83, 50, 255)
    BRN_MID = (86, 62, 40, 255)
    BRN_DK = (62, 45, 34, 255)
    BRN_SHAD = (48, 34, 25, 255)

    # Expand bedroll +2 px right smoothly (y=4..10)
    bedroll_e_patch = {
        (3, 18): OUT, (3, 19): OUT,
        (4, 18): TAN_HI, (4, 19): TAN_HI, (4, 20): OUT,
        (5, 19): TAN_HI, (5, 20): TAN_MID, (5, 21): OUT,
        (6, 20): TAN_MID, (6, 21): TAN_MID, (6, 22): OUT,
        (7, 20): TAN_HI, (7, 21): TAN_MID, (7, 22): OUT,
        (8, 20): TAN_MID, (8, 21): TAN_DK, (8, 22): OUT,
        (9, 20): TAN_DK, (9, 21): BRN_DK, (9, 22): OUT,
        (10, 19): TAN_DK, (10, 20): BRN_MID, (10, 21): OUT,
        (11, 18): BRN_MID, (11, 19): BRN_DK, (11, 20): BRN_DK, (11, 21): OUT,
    }
    for (y, x), col in bedroll_e_patch.items():
        c4[y, x] = col

    # Expand pack back body right edge by +2..3 px (x=19..21 fill, x=22 outline, leaving tight 1-2 px strap gap at x=23)
    for y in range(12, 28):
        if y == 12:
            c4[y, 19] = BRN_SHAD; c4[y, 20] = BRN_SHAD; c4[y, 21] = OUT; c4[y, 22] = OUT
        elif y <= 14:
            c4[y, 18] = BRN_DK; c4[y, 19] = BRN_DK; c4[y, 20] = BRN_SHAD; c4[y, 21] = OUT; c4[y, 22] = (0, 0, 0, 0)
        elif y <= 21:
            c4[y, 17] = BRN_MID; c4[y, 18] = BRN_DK; c4[y, 19] = BRN_DK; c4[y, 20] = BRN_SHAD; c4[y, 21] = OUT
            # Ensure crisp 2px strap gap at x=22..23 before strap at x=24..25
            c4[y, 22] = (0, 0, 0, 0)
            if y >= 15 and c4[y, 24, 3] == 0:
                c4[y, 24] = OUT
        elif y <= 24:
            c4[y, 18] = BRN_MID; c4[y, 19] = BRN_DK; c4[y, 20] = BRN_DK; c4[y, 21] = OUT
            c4[y, 22] = (0, 0, 0, 0)
        elif y == 25:
            c4[y, 18] = BRN_MID; c4[y, 19] = BRN_DK; c4[y, 20] = BRN_SHAD; c4[y, 21] = BRN_SHAD; c4[y, 22] = OUT
        elif y == 26:
            c4[y, 18] = BRN_DK; c4[y, 19] = BRN_DK; c4[y, 20] = BRN_SHAD; c4[y, 21] = BRN_SHAD; c4[y, 22] = OUT
        elif y == 27:
            c4[y, 18] = BRN_DK; c4[y, 19] = BRN_SHAD; c4[y, 20] = OUT; c4[y, 21] = OUT
    # Smooth strap at y=13..24 so thickness is uniform without jagged 1px gap
    for y in range(13, 25):
        if y >= 14 and y <= 22:
            c4[y, 24] = BRN_MID if y % 2 == 0 else BRN_HI
            c4[y, 25] = OUT
            c4[y, 23] = OUT
            c4[y, 26] = (0, 0, 0, 0)
    arr[:, 4 * cw : 5 * cw] = c4

    out_im = Image.fromarray(arr, "RGBA")
    out_im.save(path, optimize=False)
    shutil.copy2(path, DRAFT_DIR / path.name)
    print(f"Polished backpack: {path}")


def edit_head(path: Path) -> None:
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    cw = im.width // 9

    # Smooth HEAD ENE (col 5): clean rough dark scratches in back-left dome (y=5..14, x=5..13)
    c5 = arr[:, 5 * cw : 6 * cw].copy()
    SLATE_HI = (94, 94, 105, 255)
    SLATE_MID = (74, 74, 86, 255)
    SLATE_DK = (54, 54, 65, 255)
    RUST_SOFT = (91, 65, 50, 255)

    for y in range(5, 16):
        # Find leftmost non-transparent pixel on row y to preserve outer 1px outline
        xs = np.where(c5[y, :, 3] > 0)[0]
        if len(xs) == 0:
            continue
        x_left = int(xs[0])
        for x in range(x_left + 1, min(cw, x_left + 10)):
            r, g, b, a = [int(v) for v in c5[y, x]]
            if a == 0:
                continue
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            # If pixel is dark scratch/spot inside dome (far darker than smooth slate ~85 or rust ~68)
            if lum < 46:
                if y <= 8:
                    c5[y, x] = RUST_SOFT if x <= x_left + 3 else SLATE_MID
                elif y <= 11:
                    c5[y, x] = SLATE_MID if x <= x_left + 3 else SLATE_HI
                else:
                    c5[y, x] = SLATE_DK if x <= x_left + 2 else SLATE_MID
            elif y in (6, 7, 8, 9) and x == x_left + 1 and lum < 56:
                c5[y, x] = SLATE_DK if y >= 10 else RUST_SOFT
    arr[:, 5 * cw : 6 * cw] = c5

    out_im = Image.fromarray(arr, "RGBA")
    out_im.save(path, optimize=False)
    shutil.copy2(path, DRAFT_DIR / path.name)
    print(f"Polished head: {path}")


def edit_torso(path: Path) -> None:
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    cw = im.width // 9

    # TORSO NNE (col 7): trim 1px outer upper pouch corners & add crisp light-brown lip highlight
    c7 = arr[:, 7 * cw : 8 * cw].copy()
    OUT = (32, 24, 22, 255)
    POUCH_LIP = (129, 94, 59, 255)
    POUCH_MID = (100, 71, 44, 255)
    POUCH_DK = (62, 46, 34, 255)

    # Trim outer top corners (x=4, y=28) and (x=32, y=28)
    c7[28, 4] = (0, 0, 0, 0)
    c7[28, 32] = (0, 0, 0, 0)
    c7[28, 5] = OUT
    c7[28, 31] = OUT
    # Keep outer outline on y=29 at x=4 and x=32, place crisp lip highlight on y=29 pouch interior
    c7[29, 4] = OUT
    c7[29, 32] = OUT
    for x in range(5, 32):
        if tuple(int(v) for v in c7[29, x]) != (32, 24, 22, 255):
            c7[29, x] = POUCH_LIP
    # Keep y=30 warm mid-brown body (subtle lighter center on y=30, mid on y=31..33)
    for x in range(5, 32):
        if tuple(int(v) for v in c7[30, x]) != (32, 24, 22, 255):
            c7[30, x] = POUCH_MID
    arr[:, 7 * cw : 8 * cw] = c7

    out_im = Image.fromarray(arr, "RGBA")
    out_im.save(path, optimize=False)
    shutil.copy2(path, DRAFT_DIR / path.name)
    print(f"Polished torso: {path}")


def export_parts_final_sheet() -> None:
    from PIL import ImageFont
    names = [
        ("HEAD", PARTS_16_DIR / "head_9_sheet.png"),
        ("TORSO", PARTS_16_DIR / "torso_9_sheet.png"),
        ("BACKPACK", PARTS_16_DIR / "backpack_9_sheet.png"),
    ]
    scale = 4
    pad_left = 100
    pad_top = 40
    row_h = 36 * scale + 12
    cell_w = 36 * scale + 8
    w = pad_left + cell_w * 9 + 20
    h = pad_top + row_h * 3 + 20
    canvas = Image.new("RGBA", (w, h), (112, 116, 122, 255))
    draw = ImageDraw.Draw(canvas)

    for c in range(9):
        x0 = pad_left + c * cell_w
        lbl = COL_LABELS_9[c] + (" [FINAL]" if c % 2 == 1 else "")
        col = (255, 226, 120, 255) if c % 2 == 1 else (238, 240, 244, 255)
        draw.text((x0 + cell_w // 2 - len(lbl) * 3, 14), lbl, fill=col)

    for r, (label, p) in enumerate(names):
        y0 = pad_top + r * row_h
        draw.text((16, y0 + row_h // 2 - 6), label, fill=(240, 242, 246, 255))
        im = Image.open(p).convert("RGBA")
        cw = im.width // 9
        ch = im.height
        for c in range(9):
            x0 = pad_left + c * cell_w
            cell = im.crop((c * cw, 0, (c + 1) * cw, ch))
            scaled = cell.resize((cw * scale, ch * scale), Image.NEAREST)
            if c % 2 == 1:
                draw.rectangle([x0 + 2, y0 + 2, x0 + cw * scale + 6, y0 + ch * scale + 6], fill=(104, 108, 114, 255), outline=(240, 210, 115, 200))
            canvas.alpha_composite(scaled, (x0 + 4, y0 + 4))

    for dst in (DRAFT_DIR / "parts_9angle_final.png", DRAFT_DIR / "parts_9angle_draft.png"):
        canvas.save(dst, optimize=False)
    print(f"Exported final 9-angle sheet: {DRAFT_DIR / 'parts_9angle_final.png'}")


def main():
    edit_backpack(PARTS_16_DIR / "backpack_9_sheet.png")
    edit_head(PARTS_16_DIR / "head_9_sheet.png")
    edit_torso(PARTS_16_DIR / "torso_9_sheet.png")
    export_parts_final_sheet()


if __name__ == "__main__":
    main()
