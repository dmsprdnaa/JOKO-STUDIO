#!/usr/bin/env python3
"""
Isolated Preview Experiment: Player16 Color-Grading & Heavy Ink Shading to match SpineBrute.
Reads original sheets from `res://assets/sprites/player/parts_16dir/` READ-ONLY.
Never modifies original assets or any Godot game file.

Outputs strictly to `res://assets/sprites/player/preview/` (with `.gdignore`):
  - player16_restyle_vs_spine_brute.png (Original vs Preset A vs Preset B alongside SpineBrute IDLE E, 3x Nearest)
  - player16_restyle_sheet_preview.png (Original vs Preset A vs Preset B across S, SE, E, N, 3x Nearest)
"""

import colorsys
import math
import sys
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageSequence

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import preview_spine_brute_gif as sb  # noqa: E402

ROOT = TOOLS_DIR.parents[1]
PLAYER_PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts_16dir"
PLAYER_PREVIEW_DIR = ROOT / "assets" / "sprites" / "player" / "preview"

BG_COLOR = (34, 36, 40, 255)  # #222428

PART_NAMES = [
    "head", "torso", "backpack", "pelvis",
    "upper_arm", "forearm", "weapon",
    "thigh", "shin_only", "boot_only",
]


def restyle_player_sheet(im: Image.Image, part_name: str, preset: str) -> Image.Image:
    """
    Pixel-exact color-grading + selective HSV shift + shadow crush + 1px heavy ink outline.
    Preserves canvas dimensions, pixel positions, and crisp binary alpha (0/255).
    """
    if preset == "ORIGINAL":
        return im.convert("RGBA")

    arr = np.array(im.convert("RGBA")).copy()
    h_img, w_img, _ = arr.shape
    op_mask = arr[:, :, 3] >= 128
    arr[~op_mask] = (0, 0, 0, 0)
    arr[op_mask, 3] = 255

    # Preset parameters tuned against SpineBrute (cool olive-slate, ~36% ink/crush coverage)
    if preset == "GRITTY_BALANCED":
        global_sat_mult = 0.64
        blue_sat_mult, blue_val_mult = 0.28, 0.56
        brown_hue_shift, brown_sat_mult, brown_val_mult = 0.022, 0.56, 0.80
        skin_sat_mult, skin_val_mult = 0.70, 0.84
        crush_thresh = 0.20 if part_name in ("thigh", "shin_only", "boot_only", "pelvis") else 0.22
        contrast_gain = 1.18
        cool_shift = np.array([-3.0, 0.0, 3.5], dtype=np.float32)
        hi_boost = 0.96
    elif preset == "DARK_COMIC_HEAVY":
        global_sat_mult = 0.52
        blue_sat_mult, blue_val_mult = 0.20, 0.48
        brown_hue_shift, brown_sat_mult, brown_val_mult = 0.028, 0.45, 0.74
        skin_sat_mult, skin_val_mult = 0.60, 0.78
        crush_thresh = 0.21 if part_name in ("thigh", "shin_only", "boot_only", "pelvis") else 0.26
        contrast_gain = 1.30
        cool_shift = np.array([-4.5, -0.5, 4.0], dtype=np.float32)
        hi_boost = 1.05
    elif preset == "SPINEBRUTE_MATCH":
        # Match SpineBrute's exact 31-color dark comic balance (~38-42% #0a0a0c ink, midtones RGB ~[110,108,94], highlights ~0.52 luma)
        global_sat_mult = 0.40
        blue_sat_mult, blue_val_mult = 0.18, 0.48
        brown_hue_shift, brown_sat_mult, brown_val_mult = 0.032, 0.44, 0.76
        skin_sat_mult, skin_val_mult = 0.48, 0.66
        crush_thresh = 0.18 if part_name in ("thigh", "shin_only", "boot_only", "pelvis") else 0.22
        contrast_gain = 1.24
        cool_shift = np.array([-3.0, 1.0, -5.0], dtype=np.float32)  # Subtle desaturated olive-slate matching SpineBrute
        hi_boost = 1.02
    else:
        raise ValueError(f"Unknown preset: {preset}")

    # Precompute 3x3 local luma for interior crease/pore ink grit on SPINEBRUTE_MATCH
    rf_all = arr[:, :, 0].astype(np.float32) / 255.0
    gf_all = arr[:, :, 1].astype(np.float32) / 255.0
    bf_all = arr[:, :, 2].astype(np.float32) / 255.0
    luma_map = 0.299 * rf_all + 0.587 * gf_all + 0.114 * bf_all

    # Identify exterior 1-px outline (4-connected to transparent alpha=0)
    pad = np.pad(op_mask, 1, constant_values=False)
    is_outer_edge = op_mask & (~pad[:-2, 1:-1] | ~pad[2:, 1:-1] | ~pad[1:-1, :-2] | ~pad[1:-1, 2:])
    # Underside 1-px ink rim (top-lit shadow cast on bottom surfaces)
    is_underside = op_mask & (~pad[2:, 1:-1])
    # Deeper under-brow face shadow on head (only brightest 1px strip directly below dark visor outline)
    is_under_brow = np.zeros_like(op_mask)
    if preset == "SPINEBRUTE_MATCH" and part_name == "head":
        dark_band = op_mask & (luma_map < 0.22)
        is_under_brow[1:, :] = dark_band[:-1, :] & op_mask[1:, :] & (luma_map[1:, :] < 0.78)

    ys, xs = np.where(op_mask)
    for py, px in zip(ys, xs):
        r0, g0, b0 = int(arr[py, px, 0]), int(arr[py, px, 1]), int(arr[py, px, 2])
        rf, gf, bf = r0 / 255.0, g0 / 255.0, b0 / 255.0
        luma = float(luma_map[py, px])

        # Heavy 1px exterior comic ink outline (#0a0a0c exact SpineBrute ink)
        if is_outer_edge[py, px]:
            if luma < 0.48 or part_name not in ("weapon", "forearm"):
                arr[py, px] = (10, 10, 12, 255)
                continue

        if preset == "SPINEBRUTE_MATCH":
            # Expand dark under-visor/eye-band shadow by 1px downward + crisp 1px underside ink blocking
            if is_under_brow[py, px]:
                arr[py, px] = (10, 10, 12, 255)
                continue
            if is_underside[py, px] and luma < 0.36 and part_name not in ("weapon", "forearm"):
                arr[py, px] = (10, 10, 12, 255)
                continue
            # Snap existing internal folds/scratches/creases to crisp black ink grit (preserves helmet & hair separation)
            y_a, y_b = max(0, py - 1), min(h_img, py + 2)
            x_a, x_b = max(0, px - 1), min(w_img, px + 2)
            nb_op = op_mask[y_a:y_b, x_a:x_b]
            if np.any(nb_op):
                nb_mean = float(np.mean(luma_map[y_a:y_b, x_a:x_b][nb_op]))
                crease_gap = 0.055 if part_name in ("head", "torso", "backpack", "upper_arm") else 0.075
                if (nb_mean - luma) >= crease_gap and luma < 0.48:
                    arr[py, px] = (10, 10, 12, 255)
                    continue

        # Crush deepest dark tones directly to comic ink #0a0a0c
        if luma < crush_thresh:
            arr[py, px] = (10, 10, 12, 255)
            continue

        hue, sat, val = colorsys.rgb_to_hsv(rf, gf, bf)
        hue_deg = hue * 360.0

        is_blue = (185.0 <= hue_deg <= 255.0) and (sat > 0.22) and (val > 0.18)
        is_skin = (
            part_name in ("head", "forearm")
            and (20.0 <= hue_deg <= 42.0)
            and (0.26 <= sat <= 0.58)
            and (val >= 0.70)
        )
        is_brown_gear = (
            not is_skin
            and (10.0 <= hue_deg <= 50.0)
            and (sat > 0.20)
            and (val > 0.16)
        )

        if is_blue:
            sat *= blue_sat_mult
            val *= blue_val_mult
        elif is_skin:
            sat *= skin_sat_mult
            val *= skin_val_mult
        elif is_brown_gear:
            hue = (hue + brown_hue_shift) % 1.0
            sat *= brown_sat_mult
            val *= brown_val_mult
        else:
            sat *= global_sat_mult
            if preset == "SPINEBRUTE_MATCH":
                # Tune helmet/vest/pants into SpineBrute's muted range (~0.45-0.53 top highlights)
                val *= 0.88 if part_name not in ("thigh", "shin_only", "boot_only") else 0.96

        r1, g1, b1 = colorsys.hsv_to_rgb(hue, min(1.0, sat), min(1.0, val))
        rgb = np.array([r1 * 255.0, g1 * 255.0, b1 * 255.0], dtype=np.float32)

        if is_skin:
            if preset == "SPINEBRUTE_MATCH":
                rgb = rgb * np.array([1.02, 0.95, 0.89], dtype=np.float32)
            else:
                rgb = rgb * np.array([0.96, 0.97, 1.04], dtype=np.float32)
        else:
            rgb = rgb + cool_shift

        # Midtone contrast around pivot
        pivot = 96.0 if preset == "SPINEBRUTE_MATCH" else (88.0 if preset == "DARK_COMIC_HEAVY" else 94.0)
        rgb = pivot + (rgb - pivot) * contrast_gain
        if luma > 0.55:
            rgb *= hi_boost

        new_luma = (0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2]) / 255.0
        if preset == "SPINEBRUTE_MATCH":
            if new_luma > 0.55:
                rgb *= (0.55 / new_luma)
        if new_luma < crush_thresh * 0.72:
            rgb = np.array([10.0, 10.0, 12.0], dtype=np.float32)

        arr[py, px, 0] = int(np.clip(round(rgb[0]), 10, 240))
        arr[py, px, 1] = int(np.clip(round(rgb[1]), 10, 240))
        arr[py, px, 2] = int(np.clip(round(rgb[2]), 12, 240))

    return Image.fromarray(arr, mode="RGBA")


def quantize_preset_sheets(styled_sheets: dict[str, Image.Image], max_colors: int = 28) -> dict[str, Image.Image]:
    """
    Posterize all non-ink opaque pixels across all Player16 sheets down to `max_colors`
    crisp comic color blocks (locked `(10, 10, 12)` ink), removing smooth pixel gradients.
    """
    samples = []
    for im in styled_sheets.values():
        a = np.array(im)
        op = a[:, :, 3] >= 128
        rgb = a[op][:, :3]
        non_ink = rgb[np.mean(rgb, axis=1) > 16.0]
        if len(non_ink) > 0:
            samples.append(non_ink)
    if not samples:
        return styled_sheets

    all_rgb = np.vstack(samples)
    strip = Image.fromarray(all_rgb.reshape(1, -1, 3), mode="RGB")
    q = strip.quantize(colors=max_colors - 1, method=Image.Quantize.MEDIANCUT)
    raw_pal = np.array(q.getpalette()[: (max_colors - 1) * 3], dtype=np.uint8).reshape(-1, 3)
    pal = np.vstack([np.array([[10, 10, 12]], dtype=np.uint8), raw_pal])
    pal_f = pal.astype(np.float32)

    quantized_out: dict[str, Image.Image] = {}
    for part, im in styled_sheets.items():
        a = np.array(im).copy()
        op = a[:, :, 3] >= 128
        if np.any(op):
            pts = a[op][:, :3].astype(np.float32)
            ink = np.mean(pts, axis=1) <= 16.0
            dists = np.sum((pts[:, None, :] - pal_f[None, :, :]) ** 2, axis=2)
            nearest = pal[np.argmin(dists, axis=1)]
            nearest[ink] = pal[0]
            a[op, :3] = nearest
        quantized_out[part] = Image.fromarray(a, mode="RGBA")
    return quantized_out


def _paint_cylindrical_cluster(
    arr: np.ndarray,
    col: int,
    cw: int,
    ch: int,
    theta_deg: float,
    v_norm: float,
    offsets_px: list[tuple[int, int]],
    palette_cols: list[tuple[int, int, int]],
    blend_alpha: float,
    v_min: float = 0.0,
    v_max: float = 1.0,
    allow_skin: bool = False,
) -> None:
    """
    Paint a deterministic 2-4px cluster onto a single column (`0..8`) using 3D cylindrical
    projection so the mark tracks smoothly around the part across 16 angles with zero flicker.
    Never overwrites transparent pixels or outer #0a0a0c ink outlines.
    """
    x0_c = col * cw
    sub = arr[:, x0_c : x0_c + cw]
    op = sub[:, :, 3] >= 128
    ys_op, xs_op = np.where(op)
    if len(xs_op) == 0:
        return

    bx0, bx1 = int(xs_op.min()), int(xs_op.max())
    by0, by1 = int(ys_op.min()), int(ys_op.max())
    bw = max(1, bx1 - bx0 + 1)
    bh = max(1, by1 - by0 + 1)

    rel = math.radians(theta_deg - col * 22.5)
    if math.cos(rel) <= -0.10:
        return

    u_proj = 0.5 - 0.34 * math.sin(rel)
    cx_p = int(round(bx0 + u_proj * (bw - 1)))
    cy_p = int(round(by0 + v_norm * (bh - 1)))

    # Exterior 1-px ink protection
    pad = np.pad(op, 1, constant_values=False)
    is_outer = op & (~pad[:-2, 1:-1] | ~pad[2:, 1:-1] | ~pad[1:-1, :-2] | ~pad[1:-1, 2:])

    for idx, (ox, oy) in enumerate(offsets_px):
        px = cx_p + ox
        py = cy_p + oy
        if not (0 <= px < cw and 0 <= py < ch):
            continue
        if not op[py, px] or is_outer[py, px]:
            continue
        vn = (py - by0) / float(max(1, bh - 1))
        if vn < v_min or vn > v_max:
            continue
        r0, g0, b0 = int(sub[py, px, 0]), int(sub[py, px, 1]), int(sub[py, px, 2])
        # Never overwrite solid black ink creases (#0a0a0c)
        if (r0 + g0 + b0) <= 42:
            continue
        if not allow_skin and (r0 > b0 * 1.16 and r0 >= 95):
            continue

        tr, tg, tb = palette_cols[idx % len(palette_cols)]
        sub[py, px, 0] = int(np.clip(round(r0 * (1.0 - blend_alpha) + tr * blend_alpha), 10, 240))
        sub[py, px, 1] = int(np.clip(round(g0 * (1.0 - blend_alpha) + tg * blend_alpha), 10, 240))
        sub[py, px, 2] = int(np.clip(round(b0 * (1.0 - blend_alpha) + tb * blend_alpha), 12, 240))


def _paint_exact_pixels(
    arr: np.ndarray,
    col: int,
    cw: int,
    ch: int,
    pixels_with_rgb: list[tuple[int, int, tuple[int, int, int]]],
    protect_outer: bool = True,
    require_skin: bool = False,
) -> None:
    """Paint exact pixel coordinates within column `col` safely (never leaks outside opaque mask)."""
    x0_c = col * cw
    sub = arr[:, x0_c : x0_c + cw]
    op = sub[:, :, 3] >= 128
    pad = np.pad(op, 1, constant_values=False)
    is_outer = op & (~pad[:-2, 1:-1] | ~pad[2:, 1:-1] | ~pad[1:-1, :-2] | ~pad[1:-1, 2:])
    for px, py, col_rgb in pixels_with_rgb:
        if not (0 <= px < cw and 0 <= py < ch):
            continue
        if not op[py, px]:
            continue
        if protect_outer and is_outer[py, px]:
            continue
        r0, g0, b0 = int(sub[py, px, 0]), int(sub[py, px, 1]), int(sub[py, px, 2])
        if (r0 + g0 + b0) <= 32:
            continue
        if require_skin and not ((r0 - b0) >= 10 and r0 >= 95):
            continue
        sub[py, px, 0] = col_rgb[0]
        sub[py, px, 1] = col_rgb[1]
        sub[py, px, 2] = col_rgb[2]


def apply_crash_grit_to_sheets(styled_sheets: dict[str, Image.Image]) -> dict[str, Image.Image]:
    """
    Apply deterministic after-crash v2 details onto Preset C sheets (`no flicker across 16-DIR`):
      1. Head face diagonal cut (#5c1616 / #701d1d + 1px shadow edge) on visible cheek (col 0..4).
      2. Forearm diagonal skin slash (#5c1616 / #701d1d) + wrist dried blood smudge.
      3. Knee tear (`thigh_torn_r`) with dirty pale skin-peek + 1px #5c1616 blood + #0c0d0e jagged fray.
      4. Vest & sleeve shoulder tear (#0c0d0e slit + frayed cloth + scuff) visible on E/W/S/SE.
      5. Boosted (+25-30%) soot smudges (#121413-#1c1e1b) on helmet dome & backpack bottom/back.
    """
    soot_cols = [(16, 18, 17), (22, 24, 21), (28, 30, 27)]      # #101211 .. #1c1e1b
    blood_dark = (92, 22, 22)                                     # #5c1616
    blood_hi = (114, 29, 29)                                      # #721d1d
    blood_shad = (54, 15, 15)                                     # 1px shadow edge beside cut
    blood_cols = [blood_dark, blood_hi, (84, 24, 25)]
    skin_dirty = (158, 134, 114)                                  # Pale dirty survival skin for knee/arm peek
    skin_dirty_d = (128, 108, 92)
    ink_fray = (12, 13, 14)                                       # #0c0d0e jagged torn edge
    cloth_fray = (116, 120, 110)                                  # Lighter frayed fabric rim

    # Pre-mapped cheek slash coordinates on CHARACTER'S RIGHT CHEEK (`col 0..4`).
    # Wait: head gets scaled 0.93x NEAREST in assemble_player16_angle, so each cut uses a 2px-thick
    # diagonal stroke to guarantee zero dropped pixels across 00 S .. 04 E.
    face_cheek_x = {0: 13, 1: 17, 2: 19, 3: 22, 4: 27}

    # Build a clean base copy first (retains Preset C dark style + helmet/pack soot + rear helmet/backpack/shin polish)
    clean_out: dict[str, Image.Image] = {}
    out: dict[str, Image.Image] = {}
    for part, im in styled_sheets.items():
        arr = np.array(im).copy()
        cw = im.width // 9
        ch = im.height

        for col in range(9):
            if part == "head":
                # Universal soot smudges on helmet dome (`col 0..8`)
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=52.0, v_norm=0.22,
                    offsets_px=[(0, 0), (1, 0), (-1, 0), (0, 1), (1, 1)],
                    palette_cols=soot_cols, blend_alpha=0.90, v_min=0.06, v_max=0.40, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=-122.0, v_norm=0.25,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (1, 1), (-1, 1)],
                    palette_cols=soot_cols, blend_alpha=0.90, v_min=0.06, v_max=0.40, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=155.0, v_norm=0.24,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (-1, 0), (1, 1), (0, 2)],
                    palette_cols=soot_cols, blend_alpha=0.92, v_min=0.06, v_max=0.40, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=-152.0, v_norm=0.30,
                    offsets_px=[(0, 0), (-1, 0), (0, 1), (-1, 1), (1, 1)],
                    palette_cols=soot_cols, blend_alpha=0.90, v_min=0.06, v_max=0.40, allow_skin=False,
                )
                # Rear-angle helmet impact scrape + soot (STRICTLY col >= 5: ENE, NE, NNE, N + W mirrors)
                if col >= 5:
                    hx_b = {5: 13, 6: 14, 7: 15, 8: 16}[col]
                    scuff_grey = (122, 126, 120)
                    _paint_exact_pixels(
                        arr, col, cw, ch,
                        [
                            (hx_b, 9, ink_fray),
                            (hx_b + 1, 10, ink_fray),
                            (hx_b + 2, 11, ink_fray),
                            (hx_b + 1, 9, scuff_grey),
                            (hx_b + 2, 10, scuff_grey),
                            (hx_b + 5, 11, soot_cols[0]),
                            (hx_b + 6, 11, soot_cols[1]),
                            (hx_b + 5, 12, soot_cols[0]),
                            (hx_b + 6, 12, soot_cols[2]),
                        ],
                        protect_outer=True,
                        require_skin=False,
                    )

            elif part == "torso":
                # Soot smudges on shoulder flank & lower hem (safe for both sides)
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=72.0, v_norm=0.24,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (-1, 0), (1, 1)],
                    palette_cols=soot_cols, blend_alpha=0.86, v_min=0.10, v_max=0.44, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=-52.0, v_norm=0.72,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (-1, 0)],
                    palette_cols=soot_cols, blend_alpha=0.84, v_min=0.52, v_max=0.88, allow_skin=False,
                )

            elif part == "backpack":
                # Keep col 0..4 identical to v2; keep rear-angle tear, soot & shoulder blood strictly on col >= 5
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=136.0, v_norm=0.66,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (1, 1), (-1, 0), (-1, 1)],
                    palette_cols=soot_cols, blend_alpha=0.92, v_min=0.42, v_max=0.86, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=-144.0, v_norm=0.46,
                    offsets_px=[(0, 0), (-1, 0), (0, 1), (-1, 1), (1, 0)],
                    palette_cols=soot_cols, blend_alpha=0.92, v_min=0.32, v_max=0.68, allow_skin=False,
                )
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=172.0, v_norm=0.68,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (1, 1), (0, -1)],
                    palette_cols=soot_cols, blend_alpha=0.92, v_min=0.52, v_max=0.86, allow_skin=False,
                )
                if col >= 5:
                    flap_x = {5: 13, 6: 13, 7: 14, 8: 14}[col]
                    low_x = {5: 11, 6: 11, 7: 12, 8: 14}[col]
                    _paint_exact_pixels(
                        arr, col, cw, ch,
                        [
                            (flap_x, 13, ink_fray),
                            (flap_x + 1, 14, ink_fray),
                            (flap_x + 2, 14, ink_fray),
                            (flap_x + 3, 15, ink_fray),
                            (flap_x + 1, 13, cloth_fray),
                            (flap_x + 2, 15, cloth_fray),
                        ],
                        protect_outer=True,
                        require_skin=False,
                    )
                    _paint_exact_pixels(
                        arr, col, cw, ch,
                        [
                            (low_x, 27, soot_cols[0]),
                            (low_x + 1, 27, soot_cols[1]),
                            (low_x + 2, 27, soot_cols[0]),
                            (low_x, 28, soot_cols[1]),
                            (low_x + 1, 28, soot_cols[0]),
                            (low_x + 2, 28, soot_cols[2]),
                            (flap_x + 6, 13, blood_dark),
                            (flap_x + 7, 13, blood_hi),
                            (flap_x + 7, 14, blood_dark),
                            (flap_x - 3, 14, soot_cols[0]),
                            (flap_x - 3, 15, soot_cols[1]),
                            (flap_x - 2, 15, soot_cols[0]),
                        ],
                        protect_outer=True,
                        require_skin=False,
                    )

            elif part == "shin_only":
                _paint_cylindrical_cluster(
                    arr, col, cw, ch, theta_deg=48.0, v_norm=0.66,
                    offsets_px=[(0, 0), (1, 0), (0, 1), (-1, 0)],
                    palette_cols=soot_cols, blend_alpha=0.85, v_min=0.45, v_max=0.88, allow_skin=False,
                )
                # Subtle rear-calf mud/soot on rear angles only (col >= 5)
                if col >= 5:
                    _paint_exact_pixels(
                        arr, col, cw, ch,
                        [
                            (6, 9, soot_cols[0]), (7, 9, soot_cols[1]),
                            (6, 10, soot_cols[1]), (7, 10, soot_cols[0]),
                            (8, 10, soot_cols[2]), (7, 11, soot_cols[0]),
                        ],
                        protect_outer=True,
                        require_skin=False,
                    )

        clean_out[part] = Image.fromarray(arr, mode="RGBA")
        out[part] = clean_out[part].copy()

    # Now apply ANATOMY-LOCKED RIGHT-SIDE WOUNDS onto dedicated right-side sheets (`head`, `torso`, `upper_arm`, `forearm`),
    # keeping `head_clean`, `torso_clean`, `upper_arm_clean`, `forearm_clean` scar-free for LEFT side!
    # 1) Right cheek diagonal cut on `head` (`00 S .. 04 E`) + perspective right cheek peek on `head_ssw` (`15 SSW`)
    if "head" in out:
        out["head_clean"] = clean_out["head"]
        h_arr = np.array(clean_out["head"]).copy()
        h_ssw_arr = np.array(clean_out["head"]).copy()
        cw = clean_out["head"].width // 9
        ch = clean_out["head"].height
        for col, cx_f in face_cheek_x.items():
            _paint_exact_pixels(
                h_arr, col, cw, ch,
                [
                    (cx_f, 24, blood_hi),
                    (cx_f + 1, 24, blood_dark),
                    (cx_f + 1, 25, blood_hi),
                    (cx_f + 2, 25, blood_dark),
                    (cx_f + 2, 26, blood_dark),
                    (cx_f, 25, blood_shad),
                    (cx_f + 1, 26, blood_shad),
                ],
                protect_outer=True,
                require_skin=True,
            )
        # For `15 SSW` (`col 1` pre-flip): right cheek profile edge sits at pre-flip x = 28..29 -> flipped x' = 10..11 (never near nose!)
        _paint_exact_pixels(
            h_ssw_arr, 1, cw, ch,
            [
                (29, 24, blood_dark),
                (28, 25, blood_hi),
                (29, 25, blood_shad),
                (28, 26, blood_dark),
                (27, 26, blood_shad),
            ],
            protect_outer=True,
            require_skin=True,
        )
        out["head"] = Image.fromarray(h_arr, mode="RGBA")
        out["head_ssw"] = Image.fromarray(h_ssw_arr, mode="RGBA")

    # 2) Right vest chest/shoulder tear ONLY on right-side `torso` (`torso_clean` stays un-slashed for West mirrors)
    if "torso" in out:
        out["torso_clean"] = clean_out["torso"]
        t_arr = np.array(clean_out["torso"]).copy()
        cw = clean_out["torso"].width // 9
        ch = clean_out["torso"].height
        for col in range(9):
            _paint_cylindrical_cluster(
                t_arr, col, cw, ch, theta_deg=44.0, v_norm=0.44,
                offsets_px=[(0, 0), (1, 1)],
                palette_cols=[ink_fray, ink_fray], blend_alpha=1.0, v_min=0.30, v_max=0.64, allow_skin=False,
            )
            _paint_cylindrical_cluster(
                t_arr, col, cw, ch, theta_deg=44.0, v_norm=0.44,
                offsets_px=[(1, 0), (0, 1)],
                palette_cols=[cloth_fray, blood_dark], blend_alpha=0.92, v_min=0.30, v_max=0.64, allow_skin=False,
            )
            _paint_cylindrical_cluster(
                t_arr, col, cw, ch, theta_deg=86.0, v_norm=0.38,
                offsets_px=[(0, 0), (1, 1), (0, 1)],
                palette_cols=[ink_fray, blood_dark, cloth_fray], blend_alpha=0.95, v_min=0.22, v_max=0.58, allow_skin=False,
            )
        out["torso"] = Image.fromarray(t_arr, mode="RGBA")

    # 3) Right sleeve fray tear ONLY on right-side `upper_arm`
    if "upper_arm" in out:
        out["upper_arm_clean"] = clean_out["upper_arm"]
        ua_arr = np.array(clean_out["upper_arm"]).copy()
        cw = clean_out["upper_arm"].width // 9
        ch = clean_out["upper_arm"].height
        for col in range(9):
            _paint_cylindrical_cluster(
                ua_arr, col, cw, ch, theta_deg=48.0, v_norm=0.54,
                offsets_px=[(0, 0), (1, 1), (0, 1), (1, 0)],
                palette_cols=[ink_fray, ink_fray, skin_dirty, cloth_fray], blend_alpha=0.95, v_min=0.30, v_max=0.78, allow_skin=True,
            )
        out["upper_arm"] = Image.fromarray(ua_arr, mode="RGBA")

    # 4) Right forearm slash ONLY on right-side `forearm` (visible on 15 SSW, 00 S, 01 SSE, 02 SE, 03 ESE, 04 E, 05 ENE)
    if "forearm" in out:
        out["forearm_clean"] = clean_out["forearm"]
        fa_arr = np.array(clean_out["forearm"]).copy()
        cw = clean_out["forearm"].width // 9
        ch = clean_out["forearm"].height
        for col in range(6):
            x0_c = col * cw
            sub = fa_arr[:, x0_c : x0_c + cw]
            op = sub[:, :, 3] >= 128
            r_s, b_s = sub[:, :, 0].astype(int), sub[:, :, 2].astype(int)
            skin_up = op & ((r_s - b_s) >= 10) & (r_s >= 95)
            skin_up[8:, :] = False
            ys_u, xs_u = np.where(skin_up)
            if len(xs_u) > 0:
                # On ENE (col 5), bias slash slightly toward outer left visible skin so torso doesn't cover it
                mx = int(round((xs_u.min() + xs_u.max()) * 0.5)) if col < 5 else int(xs_u.min()) + 1
                _paint_exact_pixels(
                    fa_arr, col, cw, ch,
                    [
                        (mx - 1, 3, blood_hi),
                        (mx, 4, blood_dark),
                        (mx + 1, 5, blood_dark),
                        (mx - 1, 4, blood_shad),
                        (mx, 6, blood_dark),
                        (mx + 1, 7, blood_shad),
                    ],
                    protect_outer=True,
                    require_skin=True,
                )
        out["forearm"] = Image.fromarray(fa_arr, mode="RGBA")

    # 5) LEFT-knee skin-peek tear (`thigh_torn`) ONLY on character's anatomical LEFT leg:
    #    - 00 (S): screen-right leg (+6)
    #    - 01 (SSE), 02 (SE): far/left leg (+far_dx) peeking right of right leg
    #    - 15 (SSW), 14 (SW), 13 (WSW), 12 (W): near/left leg (when flip=True, col 1..4)
    #    - NEVER on 03 (ESE) or 04 (E) right leg (uses `thigh_clean` with optional thin soot)!
    if "thigh" in out:
        th_clean_arr = np.array(clean_out["thigh"]).copy()
        th_torn_arr = np.array(clean_out["thigh"]).copy()
        cw = clean_out["thigh"].width // 9
        ch = clean_out["thigh"].height
        # Subtle soot smudge on clean right thigh at 03 ESE / 04 E (no skin-peek!)
        for col in (3, 4):
            _paint_exact_pixels(
                th_clean_arr, col, cw, ch,
                [(8, 10, soot_cols[0]), (9, 10, soot_cols[1]), (9, 11, soot_cols[0])],
                protect_outer=True,
                require_skin=False,
            )
        # Torn knee strictly on cols 0..4 (S=0; SSE/SE=1,2 far-left & SSW/SW=1,2 near-left; WSW/W=3,4 near-left)
        knee_x_map = {0: 7, 1: 9, 2: 9, 3: 9, 4: 9}
        for col, kx in knee_x_map.items():
            _paint_exact_pixels(
                th_torn_arr, col, cw, ch,
                [
                    (kx - 1, 10, ink_fray),
                    (kx, 10, ink_fray),
                    (kx + 1, 10, ink_fray),
                    (kx - 1, 11, skin_dirty),
                    (kx, 11, skin_dirty),
                    (kx + 1, 11, blood_dark),
                    (kx - 1, 12, skin_dirty_d),
                    (kx, 12, skin_dirty),
                    (kx + 1, 12, ink_fray),
                    (kx, 13, ink_fray),
                    (kx - 1, 13, cloth_fray),
                ],
                protect_outer=True,
                require_skin=False,
            )
        out["thigh"] = Image.fromarray(th_clean_arr, mode="RGBA")
        out["thigh_torn"] = Image.fromarray(th_torn_arr, mode="RGBA")

    return out


def load_player_parts_preset(preset: str) -> dict[str, list[Image.Image]]:
    base_preset = "SPINEBRUTE_MATCH" if preset == "PRESET_C_CRASH_GRIT" else preset
    styled_sheets: dict[str, Image.Image] = {}
    for part in PART_NAMES:
        raw_im = Image.open(PLAYER_PARTS_DIR / f"{part}_9_sheet.png").convert("RGBA")
        styled_sheets[part] = restyle_player_sheet(raw_im, part, base_preset)

    if base_preset == "SPINEBRUTE_MATCH":
        styled_sheets = quantize_preset_sheets(styled_sheets, max_colors=28)
    if preset == "PRESET_C_CRASH_GRIT":
        styled_sheets = apply_crash_grit_to_sheets(styled_sheets)

    out: dict[str, list[Image.Image]] = {}
    for part, styled in styled_sheets.items():
        cw = styled.width // 9
        ch = styled.height
        out[part] = [styled.crop((ci * cw, 0, (ci + 1) * cw, ch)) for ci in range(9)]
    return out


def darken_far_limb(im: Image.Image, factor: float = 0.78) -> Image.Image:
    arr = np.array(im).copy()
    op = arr[:, :, 3] >= 128
    if np.any(op):
        rgb = arr[op, :3].astype(np.float32)
        ink = np.mean(rgb, axis=1) <= 18.0
        dark = np.clip(np.round(rgb * factor), 8, 255).astype(np.uint8)
        dark[ink] = arr[op, :3][ink]
        arr[op, :3] = dark
    return Image.fromarray(arr, mode="RGBA")


def assemble_player16_angle(parts: dict[str, list[Image.Image]], col: int, flip: bool = False) -> Image.Image:
    """
    Assemble Player16 full-body in native pixels for ANY 16-DIR column (`col=0..8`, `flip=False/True`),
    matching Player16.tscn proportions (head 0.93x, weapon 0.91x, boots at fy=108).
    """
    canvas = Image.new("RGBA", (88, 120), (0, 0, 0, 0))
    cx, fy = 44, 108

    boot = parts["boot_only"][col]
    shin = parts["shin_only"][col]
    thigh_clean = parts["thigh"][col]
    thigh_torn = parts.get("thigh_torn", parts["thigh"])[col]
    pelvis = parts["pelvis"][col]
    torso_right = parts["torso"][col]
    torso_clean = parts.get("torso_clean", parts["torso"])[col]
    pack = parts["backpack"][col]
    # Anatomical right-cheek lock:
    # - 00..04 (S..E, flip=False): `head` (right cheek cut)
    # - 15 SSW (col==1, flip=True): `head_ssw` (right cheek edge peeks on screen-left after flip)
    # - 14..09 (SW..NNW, flip=True) & 05..08 (ENE..N): `head_clean` (no front cheek cut)
    if flip and col == 1 and "head_ssw" in parts:
        head_raw = parts["head_ssw"][col]
    elif flip or col >= 5:
        head_raw = parts.get("head_clean", parts["head"])[col]
    else:
        head_raw = parts["head"][col]
    head = head_raw.resize((int(round(head_raw.width * 0.93)), int(round(head_raw.height * 0.93))), Image.Resampling.NEAREST)
    uarm_right = parts["upper_arm"][col]
    uarm_clean = parts.get("upper_arm_clean", parts["upper_arm"])[col]
    farm_right = parts["forearm"][col]
    farm_clean = parts.get("forearm_clean", parts["forearm"])[col]
    wpn_raw = parts["weapon"][col]
    wpn = wpn_raw.resize((int(round(wpn_raw.width * 0.91)), int(round(wpn_raw.height * 0.91))), Image.Resampling.NEAREST)

    torso = torso_clean if flip else torso_right

    if col == 0:  # S (Front facing viewer)
        boot_d = darken_far_limb(boot, 0.92)
        # Anatomical RIGHT leg at sx=-6 (clean), anatomical LEFT leg at sx=+6 (torn knee!)
        for sx, th_sp in [(-6, thigh_clean), (+6, thigh_torn)]:
            canvas.alpha_composite(boot_d, (cx + sx - boot.width // 2, fy - boot.height))
            canvas.alpha_composite(shin, (cx + sx - shin.width // 2, fy - 22))
            canvas.alpha_composite(th_sp, (cx + sx - thigh_clean.width // 2, fy - 35))
        canvas.alpha_composite(pelvis, (cx - pelvis.width // 2, fy - 42))
        canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
        canvas.alpha_composite(head, (cx - head.width // 2, fy - 91))
        uarm_l = uarm_clean.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        farm_l = farm_clean.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # Screen-left = anatomical RIGHT arm (slashed); screen-right = anatomical LEFT arm (clean)
        canvas.alpha_composite(uarm_right, (cx - 8 - uarm_right.width // 2, fy - 58))
        canvas.alpha_composite(uarm_l, (cx + 8 - uarm_l.width // 2, fy - 58))
        canvas.alpha_composite(farm_right, (cx - 7 - farm_right.width // 2, fy - 45))
        canvas.alpha_composite(farm_l, (cx + 7 - farm_l.width // 2, fy - 45))
        canvas.alpha_composite(wpn, (cx - wpn.width // 2, fy - 43))

    elif col == 8:  # N (Back facing away)
        for sx in (-6, +6):
            canvas.alpha_composite(boot, (cx + sx - boot.width // 2, fy - boot.height))
            canvas.alpha_composite(shin, (cx + sx - shin.width // 2, fy - 22))
            canvas.alpha_composite(thigh_clean, (cx + sx - thigh_clean.width // 2, fy - 35))
        canvas.alpha_composite(pelvis, (cx - pelvis.width // 2, fy - 42))
        uarm_l = uarm_clean.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        canvas.alpha_composite(uarm_right, (cx - 8 - uarm_right.width // 2, fy - 58))
        canvas.alpha_composite(uarm_l, (cx + 8 - uarm_l.width // 2, fy - 58))
        canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
        canvas.alpha_composite(pack, (cx - pack.width // 2, fy - 62))
        canvas.alpha_composite(head, (cx - head.width // 2, fy - 91))

    else:  # Smooth parametric interpolation across SSE(1), SE(2), ESE(3), E(4), ENE(5), NE(6), NNE(7)
        yaw = math.radians(col * 22.5)
        sin_y = math.sin(yaw)      # 0.38 at SSE/NNE -> 1.0 at E
        cos_y = math.cos(yaw)      # +0.92 SSE, 0.0 E, -0.92 NNE
        abs_c = abs(cos_y)

        # Keep torn knee strictly on anatomical LEFT leg:
        # - 15 SSW..12 W (`flip=True, col<=4`): near leg is LEFT -> `thigh_torn`
        # - 01 SSE..02 SE (`flip=False, col<=2`): far leg is LEFT (peeks right of right leg) -> `thigh_torn`
        # - 03 ESE..04 E & rear angles: both `thigh_clean` (no skin-peek tear on right leg!)
        if flip and col <= 4:
            near_th = thigh_torn
            far_th = thigh_clean
        elif (not flip) and col <= 2:
            near_th = thigh_clean
            far_th = thigh_torn
        else:
            near_th = thigh_clean
            far_th = thigh_clean

        if abs_c > 0.15:
            leg_off = int(round(5.2 * abs_c))
            boot_f = darken_far_limb(boot, 0.78)
            shin_f = darken_far_limb(shin, 0.78)
            thigh_f = darken_far_limb(far_th, 0.84 if far_th is thigh_torn else 0.78)
            far_dx = +leg_off if cos_y >= 0 else -leg_off
            near_dx = -leg_off // 2 if cos_y >= 0 else +leg_off // 2
            canvas.alpha_composite(boot_f, (cx + far_dx - boot.width // 2, fy - boot.height - 1))
            canvas.alpha_composite(shin_f, (cx + far_dx - shin.width // 2, fy - 23))
            canvas.alpha_composite(thigh_f, (cx + far_dx - thigh_clean.width // 2, fy - 36))
            canvas.alpha_composite(boot, (cx + near_dx - boot.width // 2, fy - boot.height))
            canvas.alpha_composite(shin, (cx + near_dx - shin.width // 2, fy - 22))
            canvas.alpha_composite(near_th, (cx + near_dx - thigh_clean.width // 2, fy - 35))
        else:
            canvas.alpha_composite(boot, (cx - boot.width // 2 + 1, fy - boot.height))
            canvas.alpha_composite(shin, (cx - shin.width // 2, fy - 22))
            canvas.alpha_composite(near_th, (cx - thigh_clean.width // 2, fy - 35))

        canvas.alpha_composite(pelvis, (cx - pelvis.width // 2, fy - 42))

        pack_x = cx - pack.width // 2 - int(round(8.0 * sin_y))
        head_x = cx - head.width // 2 + int(round(1.0 * sin_y))
        # Anatomical arm lock:
        # - Near arm is RIGHT arm when `not flip` (slashed on cols 1..5); when `flip`, near arm is LEFT (clean!)
        uarm = uarm_clean if flip else uarm_right
        farm = farm_clean if flip else farm_right
        uarm_x = cx - uarm.width // 2 + int(round(2.0 * sin_y - 5.0 * max(0.0, cos_y)))
        wpn_x = cx - int(round(9.0 * sin_y + 2.0 * max(0.0, cos_y)))
        wpn_y = fy - int(round(50.0 - 5.0 * max(0.0, cos_y)))
        farm_x = cx - farm.width // 2 + int(round(8.0 * sin_y - 7.0 * max(0.0, cos_y)))
        farm_y = fy - int(round(48.0 - 2.0 * max(0.0, cos_y)))

        if col <= 4:  # SSE..E: Backpack behind Torso; Weapon & Near arm in front
            if col >= 2:
                canvas.alpha_composite(pack, (pack_x, fy - 62))
            # At col==1 (SSE / SSW), hug far arm neatly to vest side so anatomical RIGHT arm peeks cleanly in 15 SSW
            if col == 1:
                far_ua = darken_far_limb(uarm_right if flip else uarm_clean, 0.88).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                far_fa = darken_far_limb(farm_right if flip else farm_clean, 0.88).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
                canvas.alpha_composite(far_ua, (cx + 9 - far_ua.width // 2, fy - 58))
                canvas.alpha_composite(far_fa, (cx + 8 - far_fa.width // 2, fy - 47))
            canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
            canvas.alpha_composite(head, (head_x, fy - 91))
            canvas.alpha_composite(uarm, (uarm_x, fy - 58))
            canvas.alpha_composite(wpn, (wpn_x, wpn_y))
            canvas.alpha_composite(farm, (farm_x, farm_y))
        else:  # ENE..NNE: Weapon tucked behind Torso, Backpack IN FRONT OF Torso back!
            if col == 5:
                canvas.alpha_composite(wpn, (wpn_x + 2, wpn_y))
                canvas.alpha_composite(uarm, (uarm_x + 4, fy - 58))
                canvas.alpha_composite(farm, (farm_x + 3, farm_y))
                canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
            else:
                canvas.alpha_composite(uarm, (uarm_x + 3, fy - 58))
                canvas.alpha_composite(farm, (farm_x, farm_y))
                canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
            canvas.alpha_composite(pack, (pack_x, fy - 62))
            canvas.alpha_composite(head, (head_x, fy - 91))

    if flip:
        canvas = canvas.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
    return canvas


def draw_label(draw: ImageDraw.ImageDraw, x: int, y: int, text: str, col: tuple[int, int, int, int]) -> None:
    tw = max(140, len(text) * 7 + 18)
    draw.rectangle([x, y, x + tw, y + 24], fill=(20, 22, 26, 230), outline=(72, 76, 86, 255))
    draw.text((x + 8, y + 6), text, fill=col)


def main() -> None:
    PLAYER_PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    gdignore = PLAYER_PREVIEW_DIR / ".gdignore"
    if not gdignore.exists():
        gdignore.write_text("", encoding="utf-8")

    presets = [
        ("ORIGINAL", "ORIGINAL Player16", (165, 215, 255, 255)),
        ("GRITTY_BALANCED", "PRESET A: GRITTY_BALANCED", (155, 235, 175, 255)),
        ("DARK_COMIC_HEAVY", "PRESET B: DARK_COMIC_HEAVY", (245, 200, 145, 255)),
        ("SPINEBRUTE_MATCH", "PRESET C: SPINEBRUTE_MATCH (28-Color + Ink Grit)", (255, 145, 135, 255)),
    ]
    loaded_presets = {key: load_player_parts_preset(key) for key, _, _ in presets}

    # Load SpineBrute IDLE E exactly at world scale ratio 1.06x
    near_sb, far_sb, meta_sb = sb.load_6_parts_no_rebake()
    sb_idle_raw, _ = sb.render_brute_16dir(216, 126, 108, 108, 4, "IDLE", 0.25, near_sb, far_sb, meta_sb, (0, 0, 0, 0))
    sb_world_mult = 1.06
    sb_idle = sb_idle_raw.resize(
        (int(round(sb_idle_raw.width * sb_world_mult)), int(round(sb_idle_raw.height * sb_world_mult))),
        Image.Resampling.NEAREST,
    )
    sb_arr = np.array(sb_idle)
    sb_ys, _ = np.where(sb_arr[:, :, 3] >= 240)
    sb_foot_y = int(sb_ys.max()) if len(sb_ys) else sb_idle.height - 1

    # ------------------------------------------------------------------
    # Image 1: player16_restyle_vs_spine_brute.png (4 stacked panels, 3x Nearest)
    # ------------------------------------------------------------------
    row_w, row_h = 370, 142
    fy_row = 126
    zoom = 3
    n_rows = len(presets)
    comp1 = Image.new("RGBA", (row_w, row_h * n_rows), BG_COLOR)
    for ri, (key, _, _) in enumerate(presets):
        y_off = ri * row_h
        pl_s = assemble_player16_angle(loaded_presets[key], 0)
        pl_e = assemble_player16_angle(loaded_presets[key], 4)
        # Ground players on exact same floor line
        for pl_im, dx in [(pl_s, 14), (pl_e, 92)]:
            parr = np.array(pl_im)
            pys, _ = np.where(parr[:, :, 3] > 0)
            pfoot = int(pys.max()) if len(pys) else pl_im.height - 1
            dr_native = ImageDraw.Draw(comp1)
            dr_native.ellipse([dx + 28, y_off + fy_row - 4, dx + 60, y_off + fy_row + 5], fill=(22, 23, 27, 255))
            comp1.alpha_composite(pl_im, (dx, y_off + fy_row - pfoot))

        comp1.alpha_composite(sb_idle, (152, y_off + fy_row - sb_foot_y))

    z1 = comp1.resize((row_w * zoom, row_h * n_rows * zoom), Image.Resampling.NEAREST)
    dr1 = ImageDraw.Draw(z1)
    for ri, (key, title, col) in enumerate(presets):
        y_z = ri * row_h * zoom
        if ri > 0:
            dr1.line([(0, y_z), (z1.width, y_z)], fill=(62, 66, 76, 255), width=2)
        dr1.line([(0, y_z + fy_row * zoom), (z1.width, y_z + fy_row * zoom)], fill=(75, 80, 92, 160), width=1)
        draw_label(dr1, 14, y_z + 10, f"PANEL {ri + 1}: {title}  vs  SpineBrute (IDLE E)", col)

    out1 = PLAYER_PREVIEW_DIR / "player16_restyle_vs_spine_brute.png"
    z1.save(out1)
    print(f"[PNG] Saved {out1} ({z1.size})")

    # ------------------------------------------------------------------
    # Image 2: player16_restyle_sheet_preview.png (Before vs A vs B vs C across S, SE, E, N)
    # ------------------------------------------------------------------
    cols_4 = [(0, "S (0)"), (2, "SE (45)"), (4, "E (90)"), (8, "N (180)")]
    cell_w, cell_h = 96, 128
    nat_w, nat_h = cell_w * 4, cell_h * n_rows
    comp2 = Image.new("RGBA", (nat_w, nat_h), BG_COLOR)
    for ri, (key, _, _) in enumerate(presets):
        for ci, (col_idx, _) in enumerate(cols_4):
            pl_im = assemble_player16_angle(loaded_presets[key], col_idx)
            dx = ci * cell_w + (cell_w - pl_im.width) // 2
            dy = ri * cell_h + 14
            dr_n = ImageDraw.Draw(comp2)
            dr_n.ellipse([dx + 28, dy + 104, dx + 60, dy + 112], fill=(22, 23, 27, 255))
            comp2.alpha_composite(pl_im, (dx, dy))

    z2 = comp2.resize((nat_w * zoom, nat_h * zoom), Image.Resampling.NEAREST)
    dr2 = ImageDraw.Draw(z2)
    for ri, (key, title, col) in enumerate(presets):
        y_z = ri * cell_h * zoom
        if ri > 0:
            dr2.line([(0, y_z), (z2.width, y_z)], fill=(62, 66, 76, 255), width=2)
        draw_label(dr2, 12, y_z + 10, f"{title}", col)
    for ci, (_, c_lbl) in enumerate(cols_4):
        x_z = ci * cell_w * zoom
        if ci > 0:
            dr2.line([(x_z, 0), (x_z, z2.height)], fill=(50, 54, 62, 255), width=1)
        dr2.text((x_z + cell_w * zoom // 2 - 20, 38), c_lbl, fill=(210, 215, 225, 255))

    out2 = PLAYER_PREVIEW_DIR / "player16_restyle_sheet_preview.png"
    z2.save(out2)
    print(f"[PNG] Saved {out2} ({z2.size})")

    # ------------------------------------------------------------------
    # Image 3-5: PRESET_C_CRASH_GRIT isolated previews (2 PNGs + 16-DIR GIF)
    # ------------------------------------------------------------------
    crash_presets = [
        ("SPINEBRUTE_MATCH", "PRESET C (POLOS)", (255, 175, 145, 255)),
        ("PRESET_C_CRASH_GRIT", "PRESET C + CRASH GRIT (FINAL POLISH)", (235, 120, 115, 255)),
    ]
    loaded_crash = {
        "SPINEBRUTE_MATCH": loaded_presets["SPINEBRUTE_MATCH"],
        "PRESET_C_CRASH_GRIT": load_player_parts_preset("PRESET_C_CRASH_GRIT"),
    }

    # 3A. player16_preset_c_crash_vs_spine_brute.png (2 rows, S, E, & N vs SpineBrute IDLE E, 3x Nearest)
    row_cw = 448
    comp_cv = Image.new("RGBA", (row_cw, row_h * 2), BG_COLOR)
    for ri, (key, _, _) in enumerate(crash_presets):
        y_off = ri * row_h
        pl_s = assemble_player16_angle(loaded_crash[key], 0)
        pl_e = assemble_player16_angle(loaded_crash[key], 4)
        pl_n = assemble_player16_angle(loaded_crash[key], 8)
        for pl_im, dx in [(pl_s, 10), (pl_e, 86), (pl_n, 162)]:
            parr = np.array(pl_im)
            pys, _ = np.where(parr[:, :, 3] > 0)
            pfoot = int(pys.max()) if len(pys) else pl_im.height - 1
            dr_native = ImageDraw.Draw(comp_cv)
            dr_native.ellipse([dx + 28, y_off + fy_row - 4, dx + 60, y_off + fy_row + 5], fill=(22, 23, 27, 255))
            comp_cv.alpha_composite(pl_im, (dx, y_off + fy_row - pfoot))
        comp_cv.alpha_composite(sb_idle, (226, y_off + fy_row - sb_foot_y))

    z_cv = comp_cv.resize((row_cw * zoom, row_h * 2 * zoom), Image.Resampling.NEAREST)
    dr_cv = ImageDraw.Draw(z_cv)
    for ri, (key, title, col) in enumerate(crash_presets):
        y_z = ri * row_h * zoom
        if ri > 0:
            dr_cv.line([(0, y_z), (z_cv.width, y_z)], fill=(62, 66, 76, 255), width=2)
        dr_cv.line([(0, y_z + fy_row * zoom), (z_cv.width, y_z + fy_row * zoom)], fill=(75, 80, 92, 160), width=1)
        draw_label(dr_cv, 14, y_z + 10, f"PANEL {ri + 1}: {title}  (S / E / N)  vs  SpineBrute (IDLE E)", col)
    out_cv = PLAYER_PREVIEW_DIR / "player16_preset_c_crash_vs_spine_brute.png"
    z_cv.save(out_cv)
    print(f"[PNG] Saved {out_cv} ({z_cv.size})")

    # 3B. player16_preset_c_crash_sheet.png (2 rows: PRESET C POLOS vs PRESET C + CRASH GRIT across S, SE, E, N)
    comp_cs = Image.new("RGBA", (cell_w * 4, cell_h * 2), BG_COLOR)
    for ri, (key, _, _) in enumerate(crash_presets):
        for ci, (col_idx, _) in enumerate(cols_4):
            pl_im = assemble_player16_angle(loaded_crash[key], col_idx)
            dx = ci * cell_w + (cell_w - pl_im.width) // 2
            dy = ri * cell_h + 14
            dr_n = ImageDraw.Draw(comp_cs)
            dr_n.ellipse([dx + 28, dy + 104, dx + 60, dy + 112], fill=(22, 23, 27, 255))
            comp_cs.alpha_composite(pl_im, (dx, dy))
    z_cs = comp_cs.resize((cell_w * 4 * zoom, cell_h * 2 * zoom), Image.Resampling.NEAREST)
    dr_cs = ImageDraw.Draw(z_cs)
    for ri, (key, title, col) in enumerate(crash_presets):
        y_z = ri * cell_h * zoom
        if ri > 0:
            dr_cs.line([(0, y_z), (z_cs.width, y_z)], fill=(62, 66, 76, 255), width=2)
        draw_label(dr_cs, 12, y_z + 10, title, col)
    for ci, (_, c_lbl) in enumerate(cols_4):
        x_z = ci * cell_w * zoom
        if ci > 0:
            dr_cs.line([(x_z, 0), (x_z, z_cs.height)], fill=(50, 54, 62, 255), width=1)
        dr_cs.text((x_z + cell_w * zoom // 2 - 20, 38), c_lbl, fill=(210, 215, 225, 255))
    out_cs = PLAYER_PREVIEW_DIR / "player16_preset_c_crash_sheet.png"
    z_cs.save(out_cs)
    print(f"[PNG] Saved {out_cs} ({z_cs.size})")

    # 3C. player16_preset_c_crash_16dir_audit.png (4x4 grid of all 16 angles 00 S .. 15 SSW for ANATOMY LOCKED)
    dir_labels_16 = ["S", "SSE", "SE", "ESE", "E", "ENE", "NE", "NNE", "N", "NNW", "NW", "WNW", "W", "WSW", "SW", "SSW"]
    au_w, au_h = 104, 134
    hdr_h = 20  # Native pixels (60px zoomed) for top title banner
    comp_au = Image.new("RGBA", (au_w * 4, hdr_h + au_h * 4), BG_COLOR)
    dr_au_n = ImageDraw.Draw(comp_au)
    for d_idx in range(16):
        col_9 = d_idx if d_idx <= 8 else (16 - d_idx)
        flp = d_idx > 8
        gx = d_idx % 4
        gy = d_idx // 4
        ox = gx * au_w
        oy = hdr_h + gy * au_h
        pl_im = assemble_player16_angle(loaded_crash["PRESET_C_CRASH_GRIT"], col_9, flp)
        dx = ox + (au_w - pl_im.width) // 2
        dy = oy + 14
        dr_au_n.ellipse([dx + 28, dy + 104, dx + 60, dy + 112], fill=(22, 23, 27, 255))
        comp_au.alpha_composite(pl_im, (dx, dy))

    z_au = comp_au.resize((comp_au.width * zoom, comp_au.height * zoom), Image.Resampling.NEAREST)
    dr_au = ImageDraw.Draw(z_au)
    draw_label(dr_au, 12, 10, "PRESET C + CRASH GRIT (ANATOMY LOCKED)  —  16-DIR AUDIT (00 S -> 15 SSW)", (235, 120, 115, 255))
    hdr_z = hdr_h * zoom
    dr_au.line([(0, hdr_z), (z_au.width, hdr_z)], fill=(68, 72, 82, 255), width=2)
    for i in range(1, 4):
        dr_au.line([(i * au_w * zoom, hdr_z), (i * au_w * zoom, z_au.height)], fill=(50, 54, 62, 255), width=1)
        dr_au.line([(0, hdr_z + i * au_h * zoom), (z_au.width, hdr_z + i * au_h * zoom)], fill=(50, 54, 62, 255), width=1)
    for d_idx in range(16):
        gx = d_idx % 4
        gy = d_idx // 4
        xz = gx * au_w * zoom
        yz = hdr_z + gy * au_h * zoom
        draw_label(dr_au, xz + 8, yz + 8, f"{d_idx:02d} ({dir_labels_16[d_idx]})", (225, 230, 240, 255))

    out_au = PLAYER_PREVIEW_DIR / "player16_preset_c_crash_16dir_audit.png"
    z_au.save(out_au)
    print(f"[PNG] Saved {out_au} ({z_au.size})")

    # 3D. player16_preset_c_crash_turntable.gif (16-DIR ~9 FPS side-by-side POLOS vs CRASH GRIT, 3x Nearest)
    tt_w, tt_h = 200, 126
    tt_frames: list[Image.Image] = []
    for d_idx in range(16):
        col_9 = d_idx if d_idx <= 8 else (16 - d_idx)
        flp = d_idx > 8
        fr_nat = Image.new("RGBA", (tt_w, tt_h), BG_COLOR)
        dr_t = ImageDraw.Draw(fr_nat)
        for dx, key in [(6, "SPINEBRUTE_MATCH"), (106, "PRESET_C_CRASH_GRIT")]:
            pl_im = assemble_player16_angle(loaded_crash[key], col_9, flp)
            dr_t.ellipse([dx + 28, 102 + 12, dx + 60, 102 + 20], fill=(22, 23, 27, 255))
            fr_nat.alpha_composite(pl_im, (dx, 10))
        z_fr = fr_nat.resize((tt_w * zoom, tt_h * zoom), Image.Resampling.NEAREST)
        dr_z = ImageDraw.Draw(z_fr)
        mid_x = (tt_w // 2) * zoom
        dr_z.line([(mid_x, 0), (mid_x, z_fr.height)], fill=(54, 58, 66, 255), width=2)
        draw_label(dr_z, 10, 8, f"PRESET C POLOS | {d_idx:02d} ({dir_labels_16[d_idx]})", (255, 175, 145, 255))
        draw_label(dr_z, mid_x + 10, 8, f"CRASH GRIT | {d_idx:02d} ({dir_labels_16[d_idx]})", (235, 120, 115, 255))
        tt_frames.append(z_fr.convert("RGB"))
    out_gif = PLAYER_PREVIEW_DIR / "player16_preset_c_crash_turntable.gif"
    tt_frames[0].save(out_gif, save_all=True, append_images=tt_frames[1:], duration=115, loop=0)
    print(f"[GIF] Saved {out_gif} ({len(tt_frames)} frames @ ~8.7 FPS, {tt_frames[0].size})")


if __name__ == "__main__":
    main()
