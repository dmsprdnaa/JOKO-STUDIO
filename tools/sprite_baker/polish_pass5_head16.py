import shutil
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from polish_pass4_16dir import PARTS_16_DIR, DRAFT_DIR, export_parts_final_sheet

OUT = (29, 22, 20, 255)
SLATE_DK = (53, 53, 62, 255)
SLATE_MID = (76, 76, 89, 255)
SLATE_HI = (95, 96, 107, 255)
RIVET_BRIGHT = (146, 145, 145, 255)
RIVET_SOFT = (132, 130, 134, 255)
EYE_SHAD = (135, 83, 55, 255)
SKIN_LT = (232, 187, 138, 255)
SKIN_MID = (211, 159, 110, 255)
HAIR_DK = (70, 46, 31, 255)
HAIR_MID = (97, 63, 40, 255)


def rebuild_head_ene(arr: np.ndarray, cw: int) -> None:
    """Rebuild HEAD ENE (col 5) cleanly from HEAD NE (col 6) base:
    - Keeps compact round NE dome (w ~ 31 px, centered cleanly above torso neck)
    - Places clean '+' rivet between E and NE
    - Shifts clean oval blue earcup from E/NE halfway
    - Shapes clean 1-2 px thin visor lip & brow/jaw without elongated oval back bulge
    """
    c_e = arr[:, 4 * cw : 5 * cw].copy()
    c_ne = arr[:, 6 * cw : 7 * cw].copy()

    # 1) Start from compact, round NE base shifted +1 px right on canvas so dome centers cleanly (~19.5)
    c5 = np.zeros_like(c_ne)
    c5[:, 1:] = c_ne[:, :-1]  # now helmet back edge starts at x=5 instead of x=4

    # 2) Clear NE's old right-shifted earcup (x=25..31, y=17..29) back to smooth helmet slate / hair
    for y in range(17, 26):
        for x in range(24, 32):
            if c5[y, x, 3] == 0:
                continue
            r, g, b, _ = [int(v) for v in c5[y, x]]
            if b > r + 15 or (r < 45 and g < 45 and y >= 18 and y <= 24 and x >= 24 and x <= 31):
                if y <= 20:
                    c5[y, x] = SLATE_MID if x < 28 else SLATE_DK
                elif y <= 23:
                    c5[y, x] = SLATE_DK
                else:
                    c5[y, x] = HAIR_MID if x >= 27 else SLATE_DK
    for y in range(24, 30):
        for x in range(25, 31):
            if c5[y, x, 3] > 0:
                r, g, b, _ = [int(v) for v in c5[y, x]]
                if b > r + 15 or (y in (24, 25) and x in (25, 29, 30)):
                    c5[y, x] = HAIR_MID if y < 28 else HAIR_DK

    # 3) Erase NE's old '+' rivet & dark smudge area completely (x=25..33, y=10..16)
    for y in range(10, 17):
        for x in range(25, 34):
            if c5[y, x, 3] > 0:
                r, g, b, _ = [int(v) for v in c5[y, x]]
                # Leave outer dark outline (#1D1614) untouched if on dome perimeter, clean interior slate
                right_empty = (x + 1 < cw and c5[y, x + 1, 3] == 0)
                if not right_empty and r > 32:
                    c5[y, x] = SLATE_MID if y <= 14 else SLATE_DK

    # 4) Paint crisp '+' rivet centered at (x=21, y=12..13) cleanly between E (14,13) and NE (27,13)
    c5[11, 21] = RIVET_BRIGHT
    c5[12, 20] = RIVET_BRIGHT
    c5[12, 21] = (158, 160, 166, 255)
    c5[12, 22] = RIVET_BRIGHT
    c5[13, 21] = RIVET_BRIGHT
    c5[14, 21] = RIVET_SOFT

    # 5) Copy clean oval blue earcup from HEAD E (col 4: x=10..17, y=17..26) -> centered around x=18..25, y=17..26
    for sy in range(17, 27):
        for sx in range(10, 18):
            px = c_e[sy, sx]
            if px[3] == 0:
                continue
            dx = sx + 8  # places earcup cleanly at x=18..25 (between E=10..17 and NE=24..30)
            r, g, b, _ = [int(v) for v in px]
            # Copy blue earcup body & its crisp 1px dark oval border (not outer left helmet pixels)
            is_blue = (b - r) > 18
            if is_blue or (sx >= 11 and sx <= 16 and sy >= 17 and sy <= 25 and (r < 48 or (b > r + 4))):
                c5[sy, dx] = px
    # Ensure bottom/top edge of earcup outline is smooth 1px without gaps
    c5[17, 20:24] = OUT
    c5[26, 20:24] = OUT
    c5[25, 25] = OUT

    # 6) Trim front-right edge & form crisp 1-2 px thin visor lip + smooth brow/cheek/jaw matching NE's clean face bottom
    c5[:, 37:] = (0, 0, 0, 0)
    visor_patch = {
        (12, 32): SLATE_MID, (12, 33): OUT, (12, 34): (0, 0, 0, 0),
        (13, 32): SLATE_MID, (13, 33): SLATE_DK, (13, 34): OUT, (13, 35): (0, 0, 0, 0),
        (14, 32): SLATE_MID, (14, 33): SLATE_DK, (14, 34): OUT, (14, 35): (0, 0, 0, 0),
        (15, 32): SLATE_MID, (15, 33): SLATE_DK, (15, 34): OUT, (15, 35): (0, 0, 0, 0),
        (16, 32): SLATE_HI,  (16, 33): SLATE_MID, (16, 34): SLATE_DK, (16, 35): OUT, (16, 36): (0, 0, 0, 0),
        (17, 31): SLATE_MID, (17, 32): SLATE_HI,  (17, 33): SLATE_MID, (17, 34): SLATE_DK, (17, 35): SLATE_DK, (17, 36): OUT,
        (18, 30): SLATE_MID, (18, 31): SLATE_MID, (18, 32): SLATE_DK, (18, 33): SLATE_DK, (18, 34): OUT, (18, 35): OUT, (18, 36): OUT,
        (19, 28): OUT, (19, 29): OUT, (19, 30): OUT, (19, 31): OUT, (19, 32): OUT, (19, 33): OUT, (19, 34): OUT, (19, 35): OUT, (19, 36): (0, 0, 0, 0),
    }
    for (py, px), col in visor_patch.items():
        c5[py, px] = col

    # Smooth solid eye-shadow -> cheek -> jaw transition with zero holes under chin (y=20..32, x=26..35)
    face_patch = {
        (20, 29): EYE_SHAD, (20, 30): EYE_SHAD, (20, 31): EYE_SHAD, (20, 32): EYE_SHAD, (20, 33): OUT, (20, 34): (0, 0, 0, 0), (20, 35): (0, 0, 0, 0), (20, 36): (0, 0, 0, 0),
        (21, 29): EYE_SHAD, (21, 30): SKIN_MID, (21, 31): SKIN_LT,  (21, 32): SKIN_LT,  (21, 33): SKIN_LT, (21, 34): OUT, (21, 35): (0, 0, 0, 0),
        (22, 29): HAIR_MID, (22, 30): SKIN_MID, (22, 31): SKIN_LT,  (22, 32): SKIN_LT,  (22, 33): SKIN_LT, (22, 34): OUT, (22, 35): (0, 0, 0, 0),
        (23, 29): HAIR_MID, (23, 30): SKIN_MID, (23, 31): SKIN_LT,  (23, 32): SKIN_LT,  (23, 33): SKIN_LT, (23, 34): OUT, (23, 35): (0, 0, 0, 0),
        (24, 29): HAIR_MID, (24, 30): SKIN_MID, (24, 31): SKIN_LT,  (24, 32): SKIN_LT,  (24, 33): OUT, (24, 34): (0, 0, 0, 0), (24, 35): (0, 0, 0, 0),
        (25, 29): HAIR_MID, (25, 30): SKIN_MID, (25, 31): SKIN_LT,  (25, 32): SKIN_MID, (25, 33): OUT, (25, 34): (0, 0, 0, 0),
        (26, 28): HAIR_MID, (26, 29): SKIN_MID, (26, 30): SKIN_LT,  (26, 31): SKIN_MID, (26, 32): OUT, (26, 33): (0, 0, 0, 0),
        (27, 27): HAIR_MID, (27, 28): HAIR_DK,  (27, 29): SKIN_MID, (27, 30): SKIN_MID, (27, 31): OUT, (27, 32): (0, 0, 0, 0), (27, 33): (0, 0, 0, 0),
        (28, 27): HAIR_DK,  (28, 28): HAIR_DK,  (28, 29): OUT,      (28, 30): OUT,      (28, 31): (0, 0, 0, 0), (28, 32): (0, 0, 0, 0),
        (29, 26): SKIN_MID, (29, 27): OUT,      (29, 28): OUT,      (29, 29): (0, 0, 0, 0), (29, 30): (0, 0, 0, 0), (29, 31): (0, 0, 0, 0), (29, 32): (0, 0, 0, 0),
        (30, 26): SKIN_MID, (30, 27): SKIN_MID, (30, 28): OUT,      (30, 29): (0, 0, 0, 0), (30, 30): (0, 0, 0, 0), (30, 31): (0, 0, 0, 0),
        (31, 25): SKIN_MID, (31, 26): OUT,      (31, 27): OUT,      (31, 28): (0, 0, 0, 0), (31, 29): (0, 0, 0, 0), (31, 30): (0, 0, 0, 0),
    }
    for (py, px), col in face_patch.items():
        c5[py, px] = col

    # Erase any leftover NE shifted chin-loop pixels cleanly
    for py, max_x in [(25, 33), (26, 32), (27, 31), (28, 30), (29, 28), (30, 27), (31, 26)]:
        c5[py, max_x + 1:] = (0, 0, 0, 0)
    c5[29, 28] = (0, 0, 0, 0); c5[29, 27] = OUT
    c5[30, 27] = OUT
    # Smooth convex helmet front curve y=11..15 so visor joins smoothly with zero inward dent
    for py, max_x, mid_col in [(10, 33, SLATE_MID), (11, 34, SLATE_MID), (12, 34, SLATE_MID), (13, 34, SLATE_MID), (14, 34, SLATE_MID), (15, 34, SLATE_DK)]:
        c5[py, max_x - 3:max_x] = mid_col
        c5[py, max_x] = OUT
        c5[py, max_x + 1:] = (0, 0, 0, 0)
    # Repaint crisp 1-2px visor tip at y=16..18 cleanly
    c5[16, 31:34] = [SLATE_MID, SLATE_HI, OUT]
    c5[16, 34:] = (0, 0, 0, 0)
    c5[17, 31:36] = [SLATE_MID, SLATE_HI, SLATE_MID, SLATE_DK, OUT]
    c5[17, 36:] = (0, 0, 0, 0)
    c5[18, 30:36] = [SLATE_MID, SLATE_MID, SLATE_DK, SLATE_DK, OUT, OUT]
    c5[18, 36:] = (0, 0, 0, 0)

    # Clean back-left lower outline & hair transition so zero protruding 1px spurs remain
    c5[23, 5] = (0, 0, 0, 0)
    c5[24, 5] = (0, 0, 0, 0)
    c5[24, 6] = OUT

    arr[:, 5 * cw : 6 * cw] = c5


def polish_head_ese_and_sse(arr: np.ndarray, cw: int) -> None:
    c_e = arr[:, 4 * cw : 5 * cw].copy()

    # --- HEAD ESE (col 3): round 1px bottom-left helmet rim & smooth earcup edge ---
    c3 = arr[:, 3 * cw : 4 * cw].copy()
    # Smooth lower-back corner y=23..26, x=5..8
    c3[24, 5] = (0, 0, 0, 0)
    c3[24, 6] = OUT
    c3[25, 6] = (0, 0, 0, 0)
    c3[25, 7] = OUT
    c3[26, 7] = OUT
    # Smooth blue earcup oval by matching clean E oval border shifted +1 px right (x=11..18, y=17..26)
    for sy in range(17, 27):
        for sx in range(10, 18):
            px = c_e[sy, sx]
            if px[3] == 0:
                continue
            r, g, b, _ = [int(v) for v in px]
            if (b - r) > 18 or (sx >= 11 and sx <= 16 and sy >= 18 and sy <= 25 and r < 45):
                dx = sx + 1
                if dx < cw:
                    c3[sy, dx] = px
    c3[18, 10] = SLATE_DK
    c3[19, 10] = SLATE_DK
    c3[20, 10] = SLATE_DK
    c3[21, 10] = OUT
    c3[22, 10] = SLATE_DK
    c3[23, 10] = SLATE_DK
    c3[24, 10] = HAIR_DK
    c3[25, 11] = HAIR_DK
    c3[25, 12] = OUT
    c3[26, 12] = OUT
    arr[:, 3 * cw : 4 * cw] = c3

    # --- HEAD SSE (col 1): trim 1px thick boxy far-right earcup & soften jaw corners ---
    c1 = arr[:, 1 * cw : 2 * cw].copy()
    # Trim rightmost x=35 boxy blue column on y=21..24 -> curve cleanly inward 1px
    c1[21, 35] = (0, 0, 0, 0); c1[21, 34] = OUT
    c1[22, 35] = OUT;          c1[22, 34] = (0, 82, 136, 255)
    c1[23, 35] = OUT;          c1[23, 34] = (0, 68, 114, 255)
    c1[24, 35] = (0, 0, 0, 0); c1[24, 34] = OUT
    # Soften 1px outer chin/jaw corner at y=28..30
    c1[28, 30] = (0, 0, 0, 0); c1[28, 29] = OUT
    c1[29, 29] = (0, 0, 0, 0); c1[29, 28] = OUT
    arr[:, 1 * cw : 2 * cw] = c1


def export_head_rebuilt_check(arr: np.ndarray, cw: int) -> None:
    im = Image.fromarray(arr, "RGBA")
    ch = im.height
    scale = 4
    cols_check = [4, 5, 6]
    labels_top = ["E (col 4)", "ENE REBUILT (col 5)", "NE (col 6)"]
    labels_bot = ["W (flip_h)", "WNW REBUILT (flip_h)", "NW (flip_h)"]
    cell_w = cw * scale + 20
    cell_h = ch * scale + 28
    board = Image.new("RGBA", (cell_w * 3 + 20, cell_h * 2 + 24), (112, 116, 122, 255))
    draw = ImageDraw.Draw(board)

    for i, c in enumerate(cols_check):
        cell = im.crop((c * cw, 0, (c + 1) * cw, ch))
        scaled = cell.resize((cw * scale, ch * scale), Image.NEAREST)
        flipped = cell.transpose(Image.FLIP_LEFT_RIGHT).resize((cw * scale, ch * scale), Image.NEAREST)
        x0 = 10 + i * cell_w
        y0 = 10
        draw.text((x0 + 20, y0), labels_top[i], fill=(255, 226, 120, 255) if c == 5 else (238, 240, 244, 255))
        board.alpha_composite(scaled, (x0 + 10, y0 + 20))
        y1 = y0 + cell_h + 6
        draw.text((x0 + 20, y1), labels_bot[i], fill=(255, 226, 120, 255) if c == 5 else (238, 240, 244, 255))
        board.alpha_composite(flipped, (x0 + 10, y1 + 20))

    out_path = DRAFT_DIR / "head_9_rebuilt_check.png"
    board.save(out_path, optimize=False)
    print(f"Exported head check sheet: {out_path}")


def main():
    head_path = PARTS_16_DIR / "head_9_sheet.png"
    im = Image.open(head_path).convert("RGBA")
    arr = np.array(im)
    cw = im.width // 9
    rebuild_head_ene(arr, cw)
    polish_head_ese_and_sse(arr, cw)
    # Enforce strictly binary alpha {0, 255}
    arr[:, :, 3] = np.where(arr[:, :, 3] >= 128, 255, 0)
    for c in range(9):
        cell = arr[:, c * cw : (c + 1) * cw]
        ys, xs = np.where(cell[:, :, 3] > 0)
        print(f"HEAD col {c}: x={xs.min()}..{xs.max()} y={ys.min()}..{ys.max()} w={xs.max()-xs.min()+1} cx={(xs.min()+xs.max())/2:.1f}")

    out_im = Image.fromarray(arr, "RGBA")
    out_im.save(head_path, optimize=False)
    shutil.copy2(head_path, DRAFT_DIR / head_path.name)
    export_head_rebuilt_check(arr, cw)
    export_parts_final_sheet()


if __name__ == "__main__":
    main()
