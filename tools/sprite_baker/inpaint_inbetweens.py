from pathlib import Path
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


def extract_interior_and_mask(cell_img):
    """Separate 1px dark outer boundary from interior fill without losing interior dark features."""
    arr = np.array(cell_img.convert("RGBA"), dtype=np.uint8)
    h, w, _ = arr.shape
    mask = arr[:, :, 3] > 0

    # 4-connected boundary pixels
    pad = np.pad(mask, 1, mode="constant", constant_values=False)
    is_4_edge = mask & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])

    luma = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
    is_outline = is_4_edge & (luma < 82.0)

    # Also catch 1px inner-corner dark outline pixels adjacent to outer outline & transparent diagonal
    pad_out = np.pad(is_outline, 1, mode="constant", constant_values=False)
    pad_trans = ~pad
    diag_trans = pad_trans[:-2, :-2] | pad_trans[:-2, 2:] | pad_trans[2:, :-2] | pad_trans[2:, 2:]
    adj_out = pad_out[:-2, 1:-1] | pad_out[2:, 1:-1] | pad_out[1:-1, :-2] | pad_out[1:-1, 2:]
    is_outline = is_outline | (mask & diag_trans & adj_out & (luma < 72.0))

    # Build clean interior RGB by dilating non-outline interior pixels into peeled outline positions
    interior_valid = mask & (~is_outline)
    rgb = arr[:, :, :3].copy()

    # 2 passes of 4-neighbor + 8-neighbor nearest fill into peeled outline spots inside mask
    for _ in range(3):
        need = mask & (~interior_valid)
        if not np.any(need):
            break
        new_valid = interior_valid.copy()
        ys, xs = np.where(need)
        for y, x in zip(ys, xs):
            found = False
            for dy, dx in ((0, -1), (0, 1), (-1, 0), (1, 0), (-1, -1), (-1, 1), (1, -1), (1, 1)):
                ny, nx = y + dy, x + dx
                if 0 <= ny < h and 0 <= nx < w and interior_valid[ny, nx]:
                    rgb[y, x] = rgb[ny, nx]
                    new_valid[y, x] = True
                    found = True
                    break
        interior_valid = new_valid

    return mask, is_outline, rgb


def row_spans(mask):
    h, w = mask.shape
    spans = []
    for y in range(h):
        xs = np.where(mask[y])[0]
        if len(xs) == 0:
            spans.append(None)
        else:
            spans.append((int(xs[0]), int(xs[-1])))
    return spans


def smooth_midpoint_mask(mask_a, mask_b, target_top, target_bottom):
    """Interpolate silhouette row-by-row cleanly and lock baseline/top within <= 1px of neighbors."""
    h, w = mask_a.shape
    spans_a = row_spans(mask_a)
    spans_b = row_spans(mask_b)

    active_a = [y for y, s in enumerate(spans_a) if s is not None]
    active_b = [y for y, s in enumerate(spans_b) if s is not None]
    top_a, bot_a = active_a[0], active_a[-1]
    top_b, bot_b = active_b[0], active_b[-1]

    out_mask = np.zeros((h, w), dtype=bool)
    out_spans = [None] * h

    for y in range(target_top, target_bottom + 1):
        # Normalized vertical coordinate mapped into both A and B active spans
        t_y = (y - target_top) / max(1, (target_bottom - target_top))
        ya = int(round(top_a + t_y * (bot_a - top_a)))
        yb = int(round(top_b + t_y * (bot_b - top_b)))
        sa = spans_a[np.clip(ya, top_a, bot_a)]
        sb = spans_b[np.clip(yb, top_b, bot_b)]
        if sa is None and sb is None:
            continue
        if sa is None:
            sa = sb
        if sb is None:
            sb = sa
        l_mid = int(round(0.5 * (sa[0] + sb[0])))
        r_mid = int(round(0.5 * (sa[1] + sb[1])))
        l_mid = max(0, min(w - 1, l_mid))
        r_mid = max(l_mid, min(w - 1, r_mid))
        out_spans[y] = (l_mid, r_mid)
        out_mask[y, l_mid : r_mid + 1] = True

    # Smooth isolated 1px horizontal spikes relative to upper/lower neighbors (keeps pixel-art curves clean)
    cleaned = out_mask.copy()
    for y in range(target_top + 1, target_bottom):
        if out_spans[y - 1] is None or out_spans[y] is None or out_spans[y + 1] is None:
            continue
        la, ra = out_spans[y - 1]
        lc, rc = out_spans[y]
        lb, rb = out_spans[y + 1]
        if (lc < la and lc < lb and (min(la, lb) - lc) >= 2):
            lc = min(la, lb)
        elif (lc > la and lc > lb and (lc - max(la, lb)) >= 2):
            lc = max(la, lb)
        if (rc > ra and rc > rb and (rc - max(ra, rb)) >= 2):
            rc = max(ra, rb)
        elif (rc < ra and rc < rb and (min(ra, rb) - rc) >= 2):
            rc = min(ra, rb)
        cleaned[y, :] = False
        cleaned[y, lc : rc + 1] = True

    return cleaned


def strip_warp_interior(part_name, odd_col, cell_a, cell_b):
    """
    Create crisp grid-locked in-between using single-perspective strip-wise NN warp
    (no alpha cross-fade, no pixel averaging).
    """
    mask_a, out_a, rgb_a = extract_interior_and_mask(cell_a)
    mask_b, out_b, rgb_b = extract_interior_and_mask(cell_b)
    h, w = mask_a.shape

    spans_a = row_spans(mask_a)
    spans_b = row_spans(mask_b)
    active_a = [y for y, s in enumerate(spans_a) if s is not None]
    active_b = [y for y, s in enumerate(spans_b) if s is not None]
    top_a, bot_a = active_a[0], active_a[-1]
    top_b, bot_b = active_b[0], active_b[-1]

    # Lock height & baseline <= 1px difference from neighbors
    target_bot = max(bot_a, bot_b) if abs(bot_a - bot_b) <= 1 else int(round(0.5 * (bot_a + bot_b)))
    target_top = int(round(0.5 * (top_a + top_b)))
    out_mask = smooth_midpoint_mask(mask_a, mask_b, target_top, target_bot)
    out_spans = row_spans(out_mask)

    # Select perspective-consistent primary source + slight warp bias so asymmetric features never double
    # odd_col: 1=SSE(S<->SE), 3=ESE(SE<->E), 5=ENE(E<->NE), 7=NNE(NE<->N)
    preserve_holes = False
    if part_name == "head":
        if odd_col in (1, 3):
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            # +u_bias shifts interior features LEFT (toward S center); -u_bias shifts features RIGHT (toward E profile)
            u_bias = 0.16 if odd_col == 1 else -0.10
        elif odd_col == 5:
            # ENE(5) between E(4) and NE(6): +u_bias on NE pulls earcup LEFT (26 -> ~20) cleanly!
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            u_bias = 0.24
        else:
            # NNE(7) between NE(6) and N(8): -u_bias on NE slides earcup RIGHT toward N edge (26 -> ~29 -> 34)
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_a, rgb_a, spans_a, top_a, bot_a
            u_bias = -0.10
    elif part_name == "torso":
        if odd_col in (1, 3):
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            u_bias = -0.12 if odd_col == 1 else 0.10
        elif odd_col == 5:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            u_bias = -0.08
        else:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_a, rgb_a, spans_a, top_a, bot_a
            u_bias = -0.12
    else:
        # Backpack: SE(2) for SSE/ESE keeps leather pack solid; NE(6) for ENE/NNE preserves clean strap loop!
        if odd_col == 1:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            u_bias = -0.10
        elif odd_col == 3:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_a, rgb_a, spans_a, top_a, bot_a
            u_bias = 0.10
        elif odd_col == 5:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_b, rgb_b, spans_b, top_b, bot_b
            u_bias = -0.10
            preserve_holes = True
        else:
            src_mask, src_rgb, src_spans, s_top, s_bot = mask_a, rgb_a, spans_a, top_a, bot_a
            u_bias = -0.10

    out_rgb = np.zeros((h, w, 3), dtype=np.uint8)
    for y in range(target_top, target_bot + 1):
        sp = out_spans[y]
        if sp is None:
            continue
        lm, rm = sp
        t_y = (y - target_top) / max(1, (target_bot - target_top))
        sy = int(round(s_top + t_y * (s_bot - s_top)))
        sy = int(np.clip(sy, s_top, s_bot))
        ssp = src_spans[sy]
        if ssp is None:
            for d in range(1, 4):
                if sy - d >= s_top and src_spans[sy - d] is not None:
                    sy = sy - d
                    ssp = src_spans[sy]
                    break
                if sy + d <= s_bot and src_spans[sy + d] is not None:
                    sy = sy + d
                    ssp = src_spans[sy]
                    break
        if ssp is None:
            continue
        ls, rs = ssp
        mw = max(1, rm - lm)
        sw = max(0, rs - ls)
        for x in range(lm, rm + 1):
            u = (x - lm) / mw
            if u_bias != 0.0:
                u = np.clip(u + u_bias * (4.0 * u * (1.0 - u)), 0.0, 1.0)
            sx = int(round(ls + u * sw))
            sx = int(np.clip(sx, ls, rs))
            if not src_mask[sy, sx]:
                if preserve_holes:
                    out_mask[y, x] = False
                    continue
                for step in range(1, w):
                    if sx - step >= ls and src_mask[sy, sx - step]:
                        sx = sx - step
                        break
                    if sx + step <= rs and src_mask[sy, sx + step]:
                        sx = sx + step
                        break
            out_rgb[y, x] = src_rgb[sy, sx]

    # Snap every interior pixel strictly to master palette (exact NN color lookup for safety, though already exact)
    # Apply clean 4-connected 1px outer outline
    return out_mask, out_rgb, target_top, target_bot


def apply_clean_reoutline(part_name, mask, rgb, top_y, outline_rgb, palette_set):
    h, w = mask.shape
    pad = np.pad(mask, 1, mode="constant", constant_values=False)
    is_4_edge = mask & ~(pad[:-2, 1:-1] & pad[2:, 1:-1] & pad[1:-1, :-2] & pad[1:-1, 2:])

    # Keep open neck cut on torso top rows (no horizontal dark line slicing neck-to-head connection)
    if part_name == "torso":
        # Top neck skin edge: where pixels are warm skin tone in top 3 rows of torso
        is_skin_top = np.zeros_like(mask)
        for y in range(top_y, min(h, top_y + 3)):
            for x in range(w):
                if mask[y, x]:
                    r, g, b = int(rgb[y, x, 0]), int(rgb[y, x, 1]), int(rgb[y, x, 2])
                    if r > b + 28 and r > 140:
                        # Only remove top horizontal outline pixel if pixel above is transparent AND below is skin
                        if y == 0 or not mask[y - 1, x]:
                            is_skin_top[y, x] = True
        is_4_edge = is_4_edge & (~is_skin_top)

    # Remove 2x2 L-corner doubled outline pixels so outline remains crisp 1px
    outline_mask = is_4_edge.copy()
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            if not outline_mask[y, x]:
                continue
            # If pixel is only touching transparent diagonally (actually is_4_edge already touches 4-neighbor transparent),
            # check if keeping it creates a 2x2 block of outline where interior pixel sits opposite transparent
            in_n = int(mask[y - 1, x]) + int(mask[y + 1, x]) + int(mask[y, x - 1]) + int(mask[y, x + 1])
            if in_n == 3:
                # Touches 1 transparent neighbor & 3 opaque neighbors; check if both flanking edge pixels are already outline
                if not mask[y - 1, x] and outline_mask[y, x - 1] and outline_mask[y, x + 1] and outline_mask[y + 1, x]:
                    outline_mask[y, x] = False

    out_rgba = np.zeros((h, w, 4), dtype=np.uint8)
    pal_arr = np.array(sorted(palette_set), dtype=np.int32)

    for y in range(h):
        for x in range(w):
            if not mask[y, x]:
                continue
            if outline_mask[y, x]:
                out_rgba[y, x, :3] = outline_rgb
            else:
                c = tuple(int(v) for v in rgb[y, x])
                if c in palette_set:
                    out_rgba[y, x, :3] = c
                else:
                    d2 = np.sum((pal_arr - np.array(c, dtype=np.int32)) ** 2, axis=1)
                    out_rgba[y, x, :3] = pal_arr[int(np.argmin(d2))]
            out_rgba[y, x, 3] = 255

    return Image.fromarray(out_rgba, "RGBA")


def main():
    ensure_draft_dir()
    sheets = {}
    palettes = {}
    cell_sizes = {}

    for pname in PART_NAMES:
        info = analyze_part(pname)
        cw, ch = info["cell_size"]
        cell_sizes[pname] = (cw, ch)
        palette_set = set(info["palette"])
        palettes[pname] = palette_set
        outline_rgb = info["outline_rgb"]

        cells_9 = [None] * 9
        for e in range(5):
            cells_9[e * 2] = info["cells"][e]  # 100% untouched even columns

        for odd_col in (1, 3, 5, 7):
            cell_a = cells_9[odd_col - 1]
            cell_b = cells_9[odd_col + 1]
            out_mask, out_rgb, t_top, t_bot = strip_warp_interior(pname, odd_col, cell_a, cell_b)
            cells_9[odd_col] = apply_clean_reoutline(pname, out_mask, out_rgb, t_top, outline_rgb, palette_set)

            # Strict audit: binary alpha & 100% palette membership
            arr = np.array(cells_9[odd_col])
            alphas = set(np.unique(arr[:, :, 3]).tolist())
            assert alphas <= {0, 255}, f"{pname} col {odd_col} has non-binary alpha {alphas}"
            ys, xs = np.where(arr[:, :, 3] > 0)
            for py, px in zip(ys, xs):
                assert tuple(int(v) for v in arr[py, px, :3]) in palette_set, f"{pname} col {odd_col} off-palette pixel!"

        out_sheet = Image.new("RGBA", (cw * 9, ch), (0, 0, 0, 0))
        for i in range(9):
            out_sheet.paste(cells_9[i], (i * cw, 0))
        out_path = DRAFT_DIR / f"{pname}_9_sheet.png"
        out_sheet.save(out_path, optimize=False)
        sheets[pname] = cells_9
        print(f"Saved {out_path} ({cw*9}x{ch}, 9x1)")

    # Build parts_9angle_draft.png (4x NN, #7A7D82 background, [NEW] badge on odd columns)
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
            raw_combo.paste(sheets[pname][c_idx], (c_idx * GRID_CW + x_off, r_idx * GRID_CH + y_off))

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
    print(f"Saved preview draft: {draft_path}")


if __name__ == "__main__":
    main()
