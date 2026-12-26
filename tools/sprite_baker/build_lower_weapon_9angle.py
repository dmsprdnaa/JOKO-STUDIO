import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, PARTS_DIR, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir
from polish_pass4_16dir import PARTS_16_DIR
from render_turntable_preview import slice_sheet

ALL_16_DIRS = [
    ("S",   0, False),
    ("SSE", 1, False),
    ("SE",  2, False),
    ("ESE", 3, False),
    ("E",   4, False),
    ("ENE", 5, False),
    ("NE",  6, False),
    ("NNE", 7, False),
    ("N",   8, False),
    ("NNW", 7, True),
    ("NW",  6, True),
    ("WNW", 5, True),
    ("W",   4, True),
    ("WSW", 3, True),
    ("SW",  2, True),
    ("SSW", 1, True),
]


def load_cols(path: Path, n_cols: int) -> list[np.ndarray]:
    im = Image.open(path).convert("RGBA")
    arr = np.array(im)
    cw = arr.shape[1] // n_cols
    return [arr[:, i * cw : (i + 1) * cw].copy() for i in range(n_cols)]


def extract_palette(cols: list[np.ndarray]) -> np.ndarray:
    pts = []
    for c in cols:
        m = c[:, :, 3] >= 128
        if np.any(m):
            pts.append(c[m][:, :3])
    all_rgb = np.vstack(pts)
    return np.unique(all_rgb, axis=0)


def quantize_to_palette(rgb: np.ndarray, palette: np.ndarray) -> tuple[int, int, int, int]:
    diffs = palette.astype(np.int32) - rgb.astype(np.int32)
    idx = int(np.argmin(np.sum(diffs * diffs, axis=1)))
    r, g, b = [int(v) for v in palette[idx]]
    return (r, g, b, 255)


def bbox_info(cell: np.ndarray) -> dict:
    ys, xs = np.where(cell[:, :, 3] > 0)
    if len(xs) == 0:
        return {"w": 0, "h": 0, "top": -1, "bottom": -1, "left": -1, "right": -1, "center_x": 0.0}
    left, right = int(xs.min()), int(xs.max())
    top, bottom = int(ys.min()), int(ys.max())
    return {
        "w": right - left + 1,
        "h": bottom - top + 1,
        "top": top,
        "bottom": bottom,
        "left": left,
        "right": right,
        "center_x": (left + right) / 2.0,
    }


def apply_binary_outline(cell: np.ndarray, outline_rgb: tuple[int, int, int], skip_top_interior: bool = False) -> np.ndarray:
    """Ensure crisp 1px outer silhouette border while preserving open upper cuff/seam when requested."""
    out = cell.copy()
    h, w, _ = out.shape
    mask = out[:, :, 3] >= 128
    out[~mask] = (0, 0, 0, 0)
    out[mask, 3] = 255
    ys, xs = np.where(mask)
    if len(ys) == 0:
        return out
    y_min = int(ys.min())
    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            is_edge = (x == 0 or x == w - 1 or y == 0 or y == h - 1 or
                       not mask[y, x - 1] or not mask[y, x + 1] or
                       not mask[y - 1, x] or not mask[y + 1, x])
            if not is_edge:
                continue
            if skip_top_interior and y == y_min:
                continue
            # Keep existing dark outline pixels if already dark enough; otherwise darken to clean outline_rgb
            r, g, b, _ = [int(v) for v in out[y, x]]
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            if lum > 58:
                out[y, x] = (*outline_rgb, 255)
    return out


def morph_span_cell(
    cell_a: np.ndarray,
    cell_b: np.ndarray,
    palette: np.ndarray,
    outline_rgb: tuple[int, int, int],
    alpha_t: float = 0.5,
    lock_top_bottom: tuple[int, int] | None = None,
    open_top_cuff: bool = False,
    target_w_clamp: tuple[int, int] | None = None,
) -> np.ndarray:
    """Scanline span morph between keyframe A and B with locked palette, binary alpha, and 2-way bbox clamp."""
    h, w, _ = cell_a.shape
    out = np.zeros_like(cell_a)

    # Row-by-row horizontal span morph
    row_spans: list[tuple[int, int] | None] = [None] * h
    for y in range(h):
        xa = np.where(cell_a[y, :, 3] >= 128)[0]
        xb = np.where(cell_b[y, :, 3] >= 128)[0]
        if len(xa) == 0 and len(xb) == 0:
            continue
        if lock_top_bottom is not None and (y < lock_top_bottom[0] or y > lock_top_bottom[1]):
            continue
        if len(xa) > 0 and len(xb) > 0:
            la, ra = int(xa.min()), int(xa.max())
            lb, rb = int(xb.min()), int(xb.max())
            # Open top cuff handling (row y == lock_top_bottom[0]): only keep left & right vertical borders if either side is open
            if open_top_cuff and lock_top_bottom is not None and y == lock_top_bottom[0]:
                lx = int(round((1.0 - alpha_t) * la + alpha_t * lb))
                rx = int(round((1.0 - alpha_t) * ra + alpha_t * rb))
                out[y, lx] = (*outline_rgb, 255)
                out[y, rx] = (*outline_rgb, 255)
                continue

            lx = int(round((1.0 - alpha_t) * la + alpha_t * lb))
            rx = int(round((1.0 - alpha_t) * ra + alpha_t * rb))
            if target_w_clamp is not None:
                cur_row_w = rx - lx + 1
                min_w = min(ra - la + 1, rb - lb + 1)
                max_w = max(ra - la + 1, rb - lb + 1)
                if cur_row_w < min_w:
                    rx = min(w - 1, lx + min_w - 1)
                elif cur_row_w > max_w:
                    rx = max(lx, lx + max_w - 1)
            row_spans[y] = (lx, rx)
            span_len = max(1, rx - lx)
            for x in range(lx, rx + 1):
                u = (x - lx) / span_len if rx > lx else 0.5
                sx_a = int(round(la + u * (ra - la)))
                sx_b = int(round(lb + u * (rb - lb)))
                pa = cell_a[y, sx_a]
                pb = cell_b[y, sx_b]
                if pa[3] >= 128 and pb[3] >= 128:
                    mix_rgb = (1.0 - alpha_t) * pa[:3].astype(np.float32) + alpha_t * pb[:3].astype(np.float32)
                    out[y, x] = quantize_to_palette(mix_rgb, palette)
                elif pa[3] >= 128:
                    out[y, x] = pa
                elif pb[3] >= 128:
                    out[y, x] = pb

    # Smooth subtle 2-lobe crotch/notch only at bottom-most rows of pelvis NNE if A has 1 bottom lobe and B has 2
    if not open_top_cuff:
        for y in range(h - 3, h):
            xa = np.where(cell_a[y, :, 3] >= 128)[0]
            xb = np.where(cell_b[y, :, 3] >= 128)[0]
            if len(xa) > 0 and len(xb) > 0:
                gaps_b = np.where((cell_b[y, int(xb.min()):int(xb.max()) + 1, 3] < 128))[0]
                if len(gaps_b) >= 2 and y >= 17:
                    # Carve gentle center 1-2px notch at bottom-most row of NNE
                    mid_x = int(round(0.5 * (int(xb.min()) + int(xb.max()))))
                    out[y, mid_x] = (0, 0, 0, 0)
                    if y == 18:
                        out[y, mid_x + 1] = (0, 0, 0, 0)

    out = apply_binary_outline(out, outline_rgb, skip_top_interior=open_top_cuff)
    return out


def build_pelvis_9(cols_5: list[np.ndarray]) -> list[np.ndarray]:
    pal = extract_palette(cols_5)
    # Darkest outline pixel from pelvis_sheet
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])

    c0, c2, c4, c6, c8 = cols_5[0], cols_5[1], cols_5[2], cols_5[3], cols_5[4]
    c1 = morph_span_cell(c0, c2, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 18))
    c3 = morph_span_cell(c2, c4, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 18))
    c5 = morph_span_cell(c4, c6, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 18))
    c7 = morph_span_cell(c6, c8, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 18))
    return [c0, c1, c2, c3, c4, c5, c6, c7, c8]


def build_boot_9(cols_5: list[np.ndarray]) -> list[np.ndarray]:
    pal = extract_palette(cols_5)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])

    c0, c2, c4, c6, c8 = cols_5[0], cols_5[1], cols_5[2], cols_5[3], cols_5[4]
    c1 = morph_span_cell(c0, c2, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 10), open_top_cuff=True)
    c3 = morph_span_cell(c2, c4, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 10), open_top_cuff=True)
    c5 = morph_span_cell(c4, c6, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 10), open_top_cuff=True)
    c7 = morph_span_cell(c6, c8, pal, dark_rgb, alpha_t=0.50, lock_top_bottom=(1, 10), open_top_cuff=True)
    # Lock uniform bottom = 10 across all 9
    res = [c0, c1, c2, c3, c4, c5, c6, c7, c8]
    return res


def foreshorten_weapon_from_template(
    tmpl: np.ndarray,
    pal: np.ndarray,
    dark_rgb: tuple[int, int, int],
    anchor_x: float,
    scale_right_x: float,
    y_shift: int = 0,
    blend_tmpl: np.ndarray | None = None,
    blend_t: float = 0.0,
) -> np.ndarray:
    """
    Foreshorten a crisp weapon template horizontally around grip/frame anchor_x (keeping height intact,
    preserving crisp 1px edges & under-barrel module without double-ghosting).
    """
    h, w, _ = tmpl.shape
    out = np.zeros_like(tmpl)
    src = tmpl.copy()
    if blend_tmpl is not None:
        # Only borrow shading inside overlapping pixel support; silhouette comes from NN-warped profile!
        src = tmpl.copy()

    ys, xs = np.where(src[:, :, 3] >= 128)
    x_min, x_max = int(xs.min()), int(xs.max())
    new_x_max = int(round(anchor_x + (x_max - anchor_x) * scale_right_x))
    new_x_min = int(round(anchor_x - (anchor_x - x_min) * max(0.85, scale_right_x if scale_right_x > 0.7 else 0.90)))

    for y in range(h):
        sy = y - y_shift
        if sy < 0 or sy >= h:
            continue
        for x in range(max(0, new_x_min), min(w, new_x_max + 1)):
            if x >= anchor_x:
                ux = anchor_x + (x - anchor_x) / max(scale_right_x, 0.25)
            else:
                left_s = max(0.85, scale_right_x if scale_right_x > 0.7 else 0.90)
                ux = anchor_x - (anchor_x - x) / left_s
            sx = int(round(ux))
            if 0 <= sx < w and src[sy, sx, 3] >= 128:
                rgb = src[sy, sx, :3].copy()
                if blend_tmpl is not None and blend_t > 0.0:
                    # Slight lighting blend from secondary keyframe where non-empty
                    bsx = min(w - 1, max(0, sx))
                    if blend_tmpl[sy, bsx, 3] >= 128:
                        rgb_f = (1.0 - blend_t) * rgb.astype(np.float32) + blend_t * blend_tmpl[sy, bsx, :3].astype(np.float32)
                        out[y, x] = quantize_to_palette(rgb_f, pal)
                        continue
                out[y, x] = (int(rgb[0]), int(rgb[1]), int(rgb[2]), 255)

    # Restore solid grip/trigger guard & frame pixels left of anchor + crisp muzzle crown/under-barrel outline
    out = apply_binary_outline(out, dark_rgb, skip_top_interior=False)
    # Remove 1px isolated floating stray pixels if any
    mask = out[:, :, 3] >= 128
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if mask[y, x]:
                nbrs = int(mask[y - 1, x]) + int(mask[y + 1, x]) + int(mask[y, x - 1]) + int(mask[y, x + 1])
                if nbrs == 0:
                    out[y, x] = (0, 0, 0, 0)
    return out


def build_weapon_9(cols_5: list[np.ndarray]) -> tuple[list[np.ndarray], list[dict]]:
    pal = extract_palette(cols_5)
    lums = 0.299 * pal[:, 0] + 0.587 * pal[:, 1] + 0.114 * pal[:, 2]
    dark_rgb = tuple(int(v) for v in pal[int(np.argmin(lums))])

    c0, c2, c4, c6, c8 = cols_5[0], cols_5[1], cols_5[2], cols_5[3], cols_5[4]

    # Build sharp foreshortened odd frames:
    # col 1 (SSE): SE width is 19 (20..38), S is 6 (20..25) -> anchor_x=23.0, scale_right=0.52 -> tip x~31, w~12
    c1 = foreshorten_weapon_from_template(c2, pal, dark_rgb, anchor_x=22.5, scale_right_x=0.52, y_shift=0)
    # Ensure S/SSE muzzle tip & sight at y=6..10 is connected cleanly without stray detached pixel
    # col 3 (ESE): between SE (19, x=20..38) and E (22, x=19..40) -> E scaled 0.94 around anchor_x=21.0 -> tip x=39, w=20..21
    c3 = foreshorten_weapon_from_template(c4, pal, dark_rgb, anchor_x=21.0, scale_right_x=0.94, y_shift=0, blend_tmpl=c2, blend_t=0.25)
    # col 5 (ENE): between E (22, x=19..40) and NE (19, x=19..37) -> NE scaled 1.08 around anchor_x=21.0 (or E scaled 0.93 tilted +0..1px)
    c5 = foreshorten_weapon_from_template(c4, pal, dark_rgb, anchor_x=21.0, scale_right_x=0.92, y_shift=0, blend_tmpl=c6, blend_t=0.45)
    # col 7 (NNE): between NE (19, x=19..37) and N (6, x=20..25) -> NE foreshortened scale_right=0.50 -> tip x~30..31, w~12
    c7 = foreshorten_weapon_from_template(c6, pal, dark_rgb, anchor_x=22.5, scale_right_x=0.50, y_shift=0)

    cols_9 = [c0, c1, c2, c3, c4, c5, c6, c7, c8]

    # Exact feature anchor coords matching Player.gd WEAPON_*_PX at 0,2,4,6,8 + proportional geometry on 1,3,5,7
    # Base coordinates from Player.gd lines 74-94 & 2755-2760:
    coords = []
    anchors_key = {
        0: {"grip": (22.5, 17.0), "muzzle": (22.5, 7.5), "cylinder": (22.5, 8.5), "flashlight": (22.5, 10.3)},
        2: {"grip": (21.0, 17.2), "muzzle": (38.5, 7.5), "cylinder": (26.5, 8.5), "flashlight": (30.9, 10.2)},
        4: {"grip": (20.8, 16.6), "muzzle": (40.5, 7.5), "cylinder": (27.5, 8.5), "flashlight": (32.9, 10.2)},
        6: {"grip": (21.0, 16.8), "muzzle": (37.5, 8.5), "cylinder": (26.0, 9.5), "flashlight": (29.9, 11.2)},
        8: {"grip": (22.5, 16.4), "muzzle": (22.5, 6.0), "cylinder": (22.5, 8.5), "flashlight": (22.5, 8.8)},
    }
    for idx, cell in enumerate(cols_9):
        if idx in anchors_key:
            d = anchors_key[idx].copy()
        else:
            b = bbox_info(cell)
            if idx == 1:
                mx, my = float(b["right"]) + 0.3, 7.5
                d = {"grip": (21.8, 17.1), "muzzle": (mx, my), "cylinder": (24.8, 8.5), "flashlight": (mx - 3.6, 10.2)}
            elif idx == 3:
                mx, my = float(b["right"]) + 0.3, 7.5
                d = {"grip": (20.9, 16.9), "muzzle": (mx, my), "cylinder": (27.0, 8.5), "flashlight": (mx - 7.4, 10.2)}
            elif idx == 5:
                mx, my = float(b["right"]) + 0.3, 8.0
                d = {"grip": (20.9, 16.7), "muzzle": (mx, my), "cylinder": (26.8, 9.0), "flashlight": (mx - 7.2, 10.7)}
            else:  # 7 NNE
                mx, my = float(b["right"]) + 0.2, 8.5
                d = {"grip": (21.8, 16.6), "muzzle": (mx, my), "cylinder": (24.5, 9.0), "flashlight": (mx - 3.5, 11.0)}
        coords.append(d)

    return cols_9, coords


def save_sheet(cols: list[np.ndarray], out_path: Path) -> None:
    strip = np.hstack(cols)
    Image.fromarray(strip, "RGBA").save(out_path, optimize=False)


def build_draft_board(
    pelvis_9: list[np.ndarray],
    boot_9: list[np.ndarray],
    weapon_9: list[np.ndarray],
    weapon_coords: list[dict],
) -> None:
    scale = 4
    cell_w, cell_h = 46 * scale, 28 * scale
    lbl_w = 96
    top_h = 56
    bot_h = 34
    rows = [("PELVIS", pelvis_9, (30, 20)), ("BOOT_ONLY", boot_9, (16, 14)), ("WEAPON", weapon_9, (44, 24))]
    board = Image.new("RGBA", (lbl_w + 9 * cell_w, top_h + len(rows) * cell_h + bot_h), (122, 125, 130, 255))
    draw = ImageDraw.Draw(board)

    # Header
    for c in range(9):
        x0 = lbl_w + c * cell_w
        is_new = (c % 2 == 1)
        tag = f"{COL_LABELS_9[c]} [NEW]" if is_new else COL_LABELS_9[c]
        draw.text((x0 + 16, 18), tag, fill=(255, 224, 112, 255) if is_new else (238, 240, 244, 255))

    for r_i, (r_name, cols, (orig_w, orig_h)) in enumerate(rows):
        y0 = top_h + r_i * cell_h
        draw.text((12, y0 + cell_h // 2 - 6), r_name, fill=(242, 244, 248, 255))
        for c in range(9):
            x0 = lbl_w + c * cell_w
            is_new = (c % 2 == 1)
            if is_new:
                draw.rectangle([x0 + 3, y0 + 3, x0 + cell_w - 4, y0 + cell_h - 4], outline=(232, 205, 116, 255), width=1)
            else:
                draw.rectangle([x0 + 2, y0 + 2, x0 + cell_w - 3, y0 + cell_h - 3], outline=(105, 108, 114, 255), width=1)

            im = Image.fromarray(cols[c], "RGBA").resize((orig_w * scale, orig_h * scale), Image.Resampling.NEAREST)
            ox = x0 + (cell_w - orig_w * scale) // 2
            oy = y0 + (cell_h - orig_h * scale) // 2
            board.alpha_composite(im, (ox, oy))

            if r_name == "WEAPON":
                cd = weapon_coords[c]
                markers = [
                    ("grip", (0, 230, 255, 255)),
                    ("muzzle", (255, 70, 60, 255)),
                    ("cylinder", (255, 230, 40, 255)),
                    ("flashlight", (60, 255, 110, 255)),
                ]
                for key, col in markers:
                    px, py = cd[key]
                    mx = int(round(ox + px * scale))
                    my = int(round(oy + py * scale))
                    draw.ellipse([mx - 3, my - 3, mx + 3, my + 3], fill=col, outline=(20, 20, 24, 255))

    # Legend at bottom
    ly = top_h + len(rows) * cell_h + 10
    legend = [
        ("GRIP", (0, 230, 255, 255)),
        ("MUZZLE", (255, 70, 60, 255)),
        ("CYLINDER", (255, 230, 40, 255)),
        ("FLASHLIGHT", (60, 255, 110, 255)),
    ]
    lx = lbl_w + 16
    for txt, col in legend:
        draw.ellipse([lx, ly + 2, lx + 9, ly + 11], fill=col, outline=(20, 20, 24, 255))
        draw.text((lx + 14, ly), txt, fill=(242, 244, 248, 255))
        lx += 130

    out_board = DRAFT_DIR / "lower_weapon_9angle_draft.png"
    board.save(out_board, optimize=False)
    print(f"Saved draft board: {out_board}")


def build_fullbody_gif(pelvis_9: list[np.ndarray], boot_9: list[np.ndarray], weapon_9: list[np.ndarray] | None = None, weapon_coords: list[dict] | None = None) -> None:
    head_9 = slice_sheet(PARTS_16_DIR / "head_9_sheet.png", 9)
    torso_9 = slice_sheet(PARTS_16_DIR / "torso_9_sheet.png", 9)
    pack_9 = slice_sheet(PARTS_16_DIR / "backpack_9_sheet.png", 9)
    thigh_5 = slice_sheet(PARTS_DIR / "thigh_sheet.png", 5)
    shin_5 = slice_sheet(PARTS_DIR / "shin_only_sheet.png", 5)
    if weapon_9 is None and (PARTS_16_DIR / "weapon_9_sheet.png").exists():
        weapon_9 = load_cols(PARTS_16_DIR / "weapon_9_sheet.png", 9)

    # Assemble 64x88 native frame per angle (full helmet crown + boot sole padding) then upscale 6x
    scale = 6
    cw, ch = 64, 88
    frames = []
    limb_map_5 = [0, 1, 1, 2, 2, 2, 3, 3, 4]

    for lbl, col9, flip in ALL_16_DIRS:
        canvas = Image.new("RGBA", (cw, ch), (112, 116, 122, 255))
        hd = head_9[col9].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else head_9[col9]
        tr = torso_9[col9].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else torso_9[col9]
        pk = pack_9[col9].transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else pack_9[col9]
        pv = Image.fromarray(pelvis_9[col9], "RGBA")
        bt = Image.fromarray(boot_9[col9], "RGBA")
        th = thigh_5[limb_map_5[col9]]
        sh = shin_5[limb_map_5[col9]]
        if flip:
            pv = pv.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            bt = bt.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            th = th.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            sh = sh.transpose(Image.Transpose.FLIP_LEFT_RIGHT)

        deg = ALL_16_DIRS.index((lbl, col9, flip)) * 22.5
        rad = math.radians(deg)
        fx = math.sin(rad)
        fz = math.cos(rad)
        rx = -fz
        side_w = min(1.0, abs(fx))

        # Horizontal spread between legs L/R: wide at S/N (~5.5px each), stacked at E/W (~0..1.5px)
        hip_spread = int(round(5.2 * (0.20 + 0.80 * (1.0 - side_w))))
        stride_dx = int(round(2.0 * abs(fx)))
        cx = 32
        foot_y = 84
        boot_pos_y = foot_y - 11
        shin_pos_y = boot_pos_y - 7
        thigh_pos_y = shin_pos_y - 9
        pelvis_y = thigh_pos_y - 7
        torso_y = pelvis_y - 25
        head_y = torso_y - 21

        # Draw far/near legs cleanly
        lx = cx - hip_spread - stride_dx // 2
        rx_pos = cx + hip_spread + stride_dx // 2
        if col9 == 4:  # E / W stacked profile
            lx, rx_pos = cx - 1, cx + 1
        elif fx > 0.2:  # facing East -> Left leg is further (-X slightly back)
            lx, rx_pos = cx - hip_spread + 1, cx + hip_spread - 1
        elif fx < -0.2:
            lx, rx_pos = cx - hip_spread + 1, cx + hip_spread - 1

        def paste_centered(im_part: Image.Image, px: int, py: int):
            canvas.alpha_composite(im_part, (px - im_part.width // 2, py))

        pack_dx = int(round(-fx * 7.0))
        wp_im = Image.fromarray(weapon_9[col9], "RGBA") if weapon_9 is not None else None
        if wp_im is not None and flip:
            wp_im = wp_im.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        # Anchor weapon cleanly around hand/chest forward-right (in front for S..ENE, tucked behind pack/torso for NE..N)
        wp_x = cx + int(round(fx * 6.0)) + (-2 if col9 == 0 else 0)
        wp_y = torso_y + 6

        # Layering order
        if col9 <= 4:  # S..E (backpack behind -> legs -> pelvis -> torso -> weapon -> head)
            paste_centered(pk, cx + pack_dx, torso_y + 1)
            paste_centered(th, lx, thigh_pos_y)
            paste_centered(sh, lx, shin_pos_y)
            paste_centered(bt, lx, boot_pos_y)
            paste_centered(th, rx_pos, thigh_pos_y)
            paste_centered(sh, rx_pos, shin_pos_y)
            paste_centered(bt, rx_pos, boot_pos_y)
            paste_centered(pv, cx, pelvis_y)
            paste_centered(tr, cx, torso_y)
            paste_centered(hd, cx, head_y)
            if wp_im is not None:
                paste_centered(wp_im, wp_x, wp_y)
        elif col9 == 5:  # ENE (backpack -> torso -> weapon -> head)
            paste_centered(th, lx, thigh_pos_y)
            paste_centered(sh, lx, shin_pos_y)
            paste_centered(bt, lx, boot_pos_y)
            paste_centered(th, rx_pos, thigh_pos_y)
            paste_centered(sh, rx_pos, shin_pos_y)
            paste_centered(bt, rx_pos, boot_pos_y)
            paste_centered(pv, cx, pelvis_y)
            paste_centered(pk, cx + pack_dx, torso_y + 1)
            paste_centered(tr, cx, torso_y)
            if wp_im is not None:
                paste_centered(wp_im, wp_x, wp_y)
            paste_centered(hd, cx, head_y)
        else:  # NE..N (weapon behind torso & backpack)
            if wp_im is not None:
                paste_centered(wp_im, wp_x, wp_y)
            paste_centered(th, lx, thigh_pos_y)
            paste_centered(sh, lx, shin_pos_y)
            paste_centered(bt, lx, boot_pos_y)
            paste_centered(th, rx_pos, thigh_pos_y)
            paste_centered(sh, rx_pos, shin_pos_y)
            paste_centered(bt, rx_pos, boot_pos_y)
            paste_centered(pv, cx, pelvis_y)
            paste_centered(tr, cx, torso_y)
            paste_centered(pk, cx + pack_dx, torso_y + 1)
            paste_centered(hd, cx, head_y)

        up = canvas.resize((cw * scale, ch * scale), Image.Resampling.NEAREST)
        d = ImageDraw.Draw(up)
        d.text((12, 10), f"{lbl} ({col9})", fill=(255, 224, 112, 255))
        frames.append(up.convert("P", palette=Image.Palette.ADAPTIVE))

    gif_path = DRAFT_DIR / "fullbody_16dir_preview.gif"
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=250, loop=0)
    print(f"Saved fullbody preview GIF: {gif_path} (16 frames, 4 FPS, 6x NN)")


def print_bbox_table(name: str, cols: list[np.ndarray]) -> None:
    print(f"\n=== BBOX AUDIT: {name} (9 cols: 0..8) ===")
    print("  col | dir |  w  |  h  | top | bot | center_x | status")
    infos = [bbox_info(c) for c in cols]
    for i, b in enumerate(infos):
        status = "KEY"
        if i % 2 == 1:
            l_b, r_b = infos[i - 1], infos[i + 1]
            w_ok = (min(l_b["w"], r_b["w"]) - 1) <= b["w"] <= (max(l_b["w"], r_b["w"]) + 1)
            h_ok = (min(l_b["h"], r_b["h"]) - 1) <= b["h"] <= (max(l_b["h"], r_b["h"]) + 1)
            status = "PASS" if (w_ok and h_ok) else "[FAIL]"
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | {b['w']:3d} | {b['h']:3d} | {b['top']:3d} | {b['bottom']:3d} |  {b['center_x']:5.1f}   | {status}")


def main():
    ensure_draft_dir()
    pelvis_5 = load_cols(PARTS_DIR / "pelvis_sheet.png", 5)
    boot_5 = load_cols(PARTS_DIR / "boot_sheet.png", 5)
    weapon_5 = load_cols(PARTS_DIR / "weapon_sheet.png", 5)

    pelvis_9 = build_pelvis_9(pelvis_5)
    boot_9 = build_boot_9(boot_5)
    weapon_9, weapon_coords = build_weapon_9(weapon_5)

    save_sheet(pelvis_9, DRAFT_DIR / "pelvis_9_sheet.png")
    save_sheet(boot_9, DRAFT_DIR / "boot_only_9_sheet.png")
    save_sheet(weapon_9, DRAFT_DIR / "weapon_9_sheet.png")

    build_draft_board(pelvis_9, boot_9, weapon_9, weapon_coords)
    build_fullbody_gif(pelvis_9, boot_9)

    print_bbox_table("PELVIS", pelvis_9)
    print_bbox_table("BOOT_ONLY", boot_9)
    print_bbox_table("WEAPON", weapon_9)

    print("\n=== WEAPON FEATURE COORDS (0..8, 44x24 cell) ===")
    print("  col | dir |    grip_px    |   muzzle_px   |  cylinder_px  | flashlight_px")
    for i, cd in enumerate(weapon_coords):
        g = cd["grip"]; m = cd["muzzle"]; c = cd["cylinder"]; f = cd["flashlight"]
        print(f"   {i}  | {COL_LABELS_9[i]:3s} | ({g[0]:4.1f}, {g[1]:4.1f}) | ({m[0]:4.1f}, {m[1]:4.1f}) | ({c[0]:4.1f}, {c[1]:4.1f}) | ({f[0]:4.1f}, {f[1]:4.1f})")


if __name__ == "__main__":
    main()
