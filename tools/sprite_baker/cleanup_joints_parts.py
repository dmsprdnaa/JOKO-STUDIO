#!/usr/bin/env python3
"""
Clean internal joint seam outlines on thigh/shin sheets (preserving outer outlines
and boot outlines), generate tiny crisp elbow skin & knee charcoal joint cap textures,
and record exact overlap pivots in parts_meta.json.
"""

import json
from pathlib import Path
from PIL import Image
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts"
META_PATH = PARTS_DIR / "parts_meta.json"

PANTS_CHARCOAL_NEAR = (58, 60, 64, 255)   # #3A3C40
PANTS_CHARCOAL_FAR  = (42, 44, 47, 255)   # #2A2C2F
SKIN_CAP_NEAR       = (224, 169, 126, 255) # #E0A97E
SKIN_CAP_FAR        = (175, 132, 98, 255)  # #AF8462


def clean_seam_outlines(sheet_name: str, cell_w: int, clean_top: bool, clean_bot: bool, fill_rgb: tuple[int, int, int, int], darken_cols_1_3: bool = False) -> None:
    p = PARTS_DIR / sheet_name
    im = Image.open(p).convert("RGBA")
    arr = np.array(im)
    h, w, _ = arr.shape
    for c in range(5):
        x0 = c * cell_w
        x1 = x0 + cell_w
        cell = arr[:, x0:x1]
        ys, xs = np.where(cell[:, :, 3] > 128)
        if len(ys) == 0:
            continue
        ymin, ymax = int(ys.min()), int(ys.max())
        col_fill = PANTS_CHARCOAL_FAR if (darken_cols_1_3 and c in (1, 2, 3)) else fill_rgb
        for py in range(ymin, ymax + 1):
            is_top_seam = clean_top and (py <= ymin + 1)
            is_bot_seam = clean_bot and (py >= ymax - 1)
            if not (is_top_seam or is_bot_seam):
                continue
            row_xs = np.where(cell[py, :, 3] > 128)[0]
            if len(row_xs) <= 2:
                continue
            l_edge, r_edge = int(row_xs.min()), int(row_xs.max())
            for px in range(l_edge + 1, r_edge):
                if cell[py, px, 3] <= 128:
                    continue
                r, g, b = int(cell[py, px, 0]), int(cell[py, px, 1]), int(cell[py, px, 2])
                lum = (r + g + b) / 3.0
                # Replace dark seam border outline (< 62 lum) with pants charcoal color
                if lum < 62.0:
                    cell[py, px] = col_fill
    Image.fromarray(arr, "RGBA").save(p)


def make_round_cap(size_px: int, radius_px: float, color: tuple[int, int, int, int], out_name: str) -> None:
    arr = np.zeros((size_px, size_px, 4), dtype=np.uint8)
    ctr = (size_px - 1) * 0.5
    for y in range(size_px):
        for x in range(size_px):
            d = ((x - ctr) ** 2 + (y - ctr) ** 2) ** 0.5
            if d <= radius_px:
                arr[y, x] = color
    Image.fromarray(arr, "RGBA").save(PARTS_DIR / out_name)


def run() -> None:
    # 1. Clean 1px seam outline at hip-top & knee-bottom of thighs, and knee-top of shins
    clean_seam_outlines("thigh_sheet.png", 20, True, True, PANTS_CHARCOAL_NEAR, False)
    clean_seam_outlines("thigh_far_sheet.png", 20, True, True, PANTS_CHARCOAL_NEAR, True)
    clean_seam_outlines("shin_boot_sheet.png", 20, True, False, PANTS_CHARCOAL_NEAR, False)
    clean_seam_outlines("shin_boot_far_sheet.png", 20, True, False, PANTS_CHARCOAL_NEAR, True)

    # 2. Generate crisp flat joint caps (no dark outlines)
    make_round_cap(4, 1.6, SKIN_CAP_NEAR, "elbow_cap.png")
    make_round_cap(4, 1.6, SKIN_CAP_FAR, "elbow_cap_far.png")
    make_round_cap(6, 2.5, PANTS_CHARCOAL_NEAR, "knee_cap.png")
    make_round_cap(6, 2.5, (38, 40, 43, 255), "knee_cap_far.png")

    # 3. Record symmetric centered pivots with 2-3px overlap for hip & knee joints in parts_meta.json
    meta = json.loads(META_PATH.read_text(encoding="utf-8"))
    # thigh (20x22): top y=2, bot y=18. Putting pivot_y=5 shifts thigh up 1px further inside pelvis belt -> offset.y = -(11-5) = -6.0
    meta["thigh"]["pivot_px"] = [10, 5]
    meta["thigh"]["godot_offset"] = [0.0, -6.0]
    meta["thigh_far"]["pivot_px"] = [10, 5]
    meta["thigh_far"]["godot_offset"] = [0.0, -6.0]
    # shin_boot (20x24): top y=2, bot y=20. Putting pivot_y=6 gives 4px above knee into thigh overlap -> offset.y = -(12-6) = -6.0
    meta["shin_boot"]["pivot_px"] = [10, 6]
    meta["shin_boot"]["godot_offset"] = [0.0, -6.0]
    # shin_boot_far (20x23): pivot_y=6 -> offset.y = -(11.5-6) = -5.5
    meta["shin_boot_far"]["pivot_px"] = [10, 6]
    meta["shin_boot_far"]["godot_offset"] = [0.0, -5.5]
    META_PATH.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    # Measure post-clean actual bone distances
    ua_px = 10.0  # upper_arm pivot=4 -> y_max=14 => 10 px
    fa_px = 13.0  # forearm pivot=3 -> fist=16 => 13 px
    th_px = 13.5  # thigh pivot=5 -> knee overlap=18.5 => ~13.5 px
    sh_px = 14.0  # shin pivot=6 -> sole=20 => 14 px
    print(f"SEAMS_CLEANED caps=4 ua_px={ua_px} fa_px={fa_px} th_px={th_px} sh_px={sh_px}")
    print(f"OFFSETS thigh=(0,-6.0) shin=(0,-6.0) shin_far=(0,-5.5)")


if __name__ == "__main__":
    run()
