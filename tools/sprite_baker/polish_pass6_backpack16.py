import shutil
import numpy as np
from PIL import Image
from polish_pass4_16dir import PARTS_16_DIR, DRAFT_DIR, export_parts_final_sheet

OUT = (30, 22, 20, 255)
BRN_HI = (114, 83, 50, 255)
BRN_MID = (86, 62, 40, 255)
BRN_DK = (62, 45, 34, 255)
BRN_SHAD = (48, 34, 25, 255)


def polish_backpack_ene_and_e(arr: np.ndarray, cw: int) -> None:
    # --- 1) BACKPACK ENE (col 5): remove dangling hollow vertical loop x=25..28, y=13..26 ---
    c5 = arr[:, 5 * cw : 6 * cw].copy()
    # Replace dangling strap loop (y=12..26, x=24..28) with crisp 1px body outline & short upper shoulder stub at y=9..12
    # Clear far outer x=26..33 at y=9..27
    for y in range(9, 28):
        if y == 9:
            c5[y, 24] = OUT; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 10:
            c5[y, 23] = BRN_MID; c5[y, 24] = BRN_MID; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 11:
            c5[y, 23] = BRN_MID; c5[y, 24] = BRN_DK; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 12:
            c5[y, 23] = BRN_DK; c5[y, 24] = OUT; c5[y, 25:] = (0, 0, 0, 0)
        elif y <= 21:
            c5[y, 23] = BRN_DK; c5[y, 24] = OUT; c5[y, 25:] = (0, 0, 0, 0)
        elif y == 22:
            c5[y, 24] = BRN_MID; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 23:
            c5[y, 24] = BRN_MID; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 24:
            c5[y, 24] = BRN_DK; c5[y, 25] = OUT; c5[y, 26:] = (0, 0, 0, 0)
        elif y == 25:
            c5[y, 24] = OUT; c5[y, 25:] = (0, 0, 0, 0)
        elif y == 26:
            c5[y, 24] = OUT; c5[y, 25:] = (0, 0, 0, 0)
        elif y == 27:
            c5[y, 24] = OUT; c5[y, 25:] = (0, 0, 0, 0)
    arr[:, 5 * cw : 6 * cw] = c5

    # --- 2) BACKPACK E (col 4): tighten dangling 1px strap gap x=22..25 to snug folded strap stub ---
    c4 = arr[:, 4 * cw : 5 * cw].copy()
    for y in range(9, 28):
        if y == 9:
            c4[y, 22] = OUT; c4[y, 23] = OUT; c4[y, 24:] = (0, 0, 0, 0)
        elif y == 10:
            c4[y, 21] = BRN_MID; c4[y, 22] = BRN_MID; c4[y, 23] = OUT; c4[y, 24:] = (0, 0, 0, 0)
        elif y == 11:
            c4[y, 21] = BRN_DK; c4[y, 22] = BRN_MID; c4[y, 23] = OUT; c4[y, 24:] = (0, 0, 0, 0)
        elif y == 12:
            c4[y, 21] = BRN_SHAD; c4[y, 22] = BRN_DK; c4[y, 23] = OUT; c4[y, 24:] = (0, 0, 0, 0)
        elif y <= 24:
            # Solid snug strap hugging back spine without hollow '.' slit at x=22
            c4[y, 21] = BRN_SHAD if y < 22 else BRN_DK
            c4[y, 22] = BRN_MID if (y >= 14 and y <= 22) else BRN_DK
            c4[y, 23] = OUT
            c4[y, 24:] = (0, 0, 0, 0)
        elif y == 25:
            c4[y, 22] = BRN_SHAD; c4[y, 23] = OUT; c4[y, 24:] = (0, 0, 0, 0)
        elif y == 26:
            c4[y, 22] = OUT; c4[y, 23:] = (0, 0, 0, 0)
    arr[:, 4 * cw : 5 * cw] = c4

    # --- 3) BACKPACK NE (col 6): remove protruding hollow strap loop (x=26..31, y=12..27) ---
    c6 = arr[:, 6 * cw : 7 * cw].copy()
    for y in range(9, 29):
        if y == 9:
            c6[y, 26] = OUT; c6[y, 27] = OUT; c6[y, 28:] = (0, 0, 0, 0)
        elif y == 10:
            c6[y, 25] = BRN_MID; c6[y, 26] = BRN_MID; c6[y, 27] = BRN_DK; c6[y, 28] = OUT; c6[y, 29:] = (0, 0, 0, 0)
        elif y == 11:
            c6[y, 25] = BRN_MID; c6[y, 26] = BRN_DK; c6[y, 27] = OUT; c6[y, 28:] = (0, 0, 0, 0)
        elif y == 12:
            c6[y, 25] = BRN_DK; c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y <= 21:
            c6[y, 25] = OUT; c6[y, 26:] = (0, 0, 0, 0)
        elif y == 22:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y == 23:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y == 24:
            c6[y, 26] = BRN_DK; c6[y, 27] = OUT; c6[y, 28:] = (0, 0, 0, 0)
        elif y == 25:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y == 26:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y == 27:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
        elif y == 28:
            c6[y, 26] = OUT; c6[y, 27:] = (0, 0, 0, 0)
    arr[:, 6 * cw : 7 * cw] = c6


def main():
    p = PARTS_16_DIR / "backpack_9_sheet.png"
    im = Image.open(p).convert("RGBA")
    arr = np.array(im)
    cw = im.width // 9
    polish_backpack_ene_and_e(arr, cw)
    arr[:, :, 3] = np.where(arr[:, :, 3] >= 128, 255, 0)
    for c in [4, 5, 6]:
        cell = arr[:, c * cw : (c + 1) * cw]
        ys, xs = np.where(cell[:, :, 3] > 0)
        print(f"BACKPACK col {c}: x={xs.min()}..{xs.max()} y={ys.min()}..{ys.max()} w={xs.max()-xs.min()+1} h={ys.max()-ys.min()+1}")

    out_im = Image.fromarray(arr, "RGBA")
    out_im.save(p, optimize=False)
    shutil.copy2(p, DRAFT_DIR / p.name)
    export_parts_final_sheet()


if __name__ == "__main__":
    main()
