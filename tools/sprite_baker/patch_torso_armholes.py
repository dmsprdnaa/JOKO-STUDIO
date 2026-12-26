"""
Closes dark inner armhole cavities on col 1 (SE), col 2 (E), and col 3 (NE) of torso_sheet.png
with matching tactical vest slate shading (#4A5058 / #3E434A), keeping outer silhouette outlines intact.
Also checks backpack_sheet.png uniform pixel height across all 5 compass angles.
"""

import os
import shutil
import numpy as np
from PIL import Image, ImageDraw

ROOT_GAME2 = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
PARTS_DIR = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "parts")
TORSO_PATH = os.path.join(PARTS_DIR, "torso_sheet.png")
TORSO_BAK_PATH = os.path.join(ROOT_GAME2, "assets", "reference", "torso_sheet_orig_bak.png")
BACKPACK_PATH = os.path.join(PARTS_DIR, "backpack_sheet.png")
AUDIT_PATH = os.path.join(ROOT_GAME2, "assets", "sprites", "player", "torso_armhole_audit.png")

COL_VEST_MID = np.array([74, 80, 88, 255], dtype=np.uint8)    # #4A5058
COL_VEST_SHADE = np.array([62, 67, 74, 255], dtype=np.uint8)  # #3E434A
COL_VEST_OUTLINE_SEAM = np.array([50, 54, 61, 255], dtype=np.uint8)


def main():
    if not os.path.exists(TORSO_BAK_PATH):
        shutil.copy2(TORSO_PATH, TORSO_BAK_PATH)

    arr = np.array(Image.open(TORSO_BAK_PATH).convert("RGBA"))
    cw = arr.shape[1] // 5
    ch = arr.shape[0]
    before = arr.copy()

    # Exact interior armhole zones per column (excluding outer 1px vest border silhouette!)
    armhole_boxes = {
        1: (7, 20, 7, 15),   # SE: left vest cavity
        2: (7, 20, 9, 20),   # E: center-left vest cavity
        3: (8, 20, 20, 31),  # NE: right vest cavity
    }

    patched_counts = {}
    for c, (y0, y1, x0, x1) in armhole_boxes.items():
        cell = arr[:, c * cw:(c + 1) * cw]
        fg = cell[:, :, 3] > 128
        count = 0
        # First pass: collect interior dark cavity pixels (strictly inside vest, >=1px from transparent outside!)
        to_paint = []
        for y in range(y0, y1 + 1):
            for x in range(x0, x1 + 1):
                if not fg[y, x]:
                    continue
                r, g, b = int(cell[y, x, 0]), int(cell[y, x, 1]), int(cell[y, x, 2])
                if max(r, g, b) < 46:
                    # Preserve 1px outer silhouette border touching transparent exterior
                    touches_outer_bg = (
                        x <= 0 or x >= cw - 1 or y <= 0 or y >= ch - 1
                        or not fg[y, x - 1] or not fg[y, x + 1]
                        or not fg[y - 1, x] or not fg[y + 1, x]
                    )
                    if not touches_outer_bg:
                        to_paint.append((y, x))
        for y, x in to_paint:
            # Subtle top-to-bottom slate gradient matching surrounding tactical vest fabric
            if y <= 13:
                cell[y, x] = COL_VEST_MID
            elif y <= 17:
                cell[y, x] = COL_VEST_SHADE
            else:
                cell[y, x] = COL_VEST_OUTLINE_SEAM
            count += 1
        patched_counts[c] = count

    Image.fromarray(arr, "RGBA").save(TORSO_PATH)

    # Verify backpack heights across all 5 cols
    bp = np.array(Image.open(BACKPACK_PATH).convert("RGBA"))
    bcw = bp.shape[1] // 5
    bp_dims = []
    for c in range(5):
        ys, xs = np.where(bp[:, c * bcw:(c + 1) * bcw, 3] > 20)
        bp_dims.append((int(xs.max() - xs.min() + 1), int(ys.max() - ys.min() + 1)))

    # Save 4x before/after audit preview
    zoom = 4
    w_tot = arr.shape[1] * zoom
    h_tot = arr.shape[0] * zoom * 2 + 24
    aud = Image.new("RGBA", (w_tot, h_tot), (26, 28, 34, 255))
    dr = ImageDraw.Draw(aud)
    b_up = Image.fromarray(before, "RGBA").resize((w_tot, ch * zoom), Image.NEAREST)
    a_up = Image.fromarray(arr, "RGBA").resize((w_tot, ch * zoom), Image.NEAREST)
    aud.alpha_composite(b_up, (0, 10))
    aud.alpha_composite(a_up, (0, ch * zoom + 20))
    dr.text((4, 0), "BEFORE", fill=(255, 180, 120))
    dr.text((4, ch * zoom + 10), "AFTER (ARMHOLES CLOSED)", fill=(130, 255, 150))
    aud.save(AUDIT_PATH)

    print("PATCHED_TORSO_ARMHOLES:", patched_counts)
    print("BACKPACK_UNIFORM_DIMS_PX:", bp_dims)
    print("AUDIT_SAVED:", AUDIT_PATH)


if __name__ == "__main__":
    main()
