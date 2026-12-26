import os
import re
from collections import Counter
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(r"c:\Users\Dimas Putra Perdana\OneDrive\Dokumen\SEMESTER 7\Virtual\TUGAS UAS GODOT\GAME 2")
PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts"
DRAFT_DIR = ROOT / "assets" / "sprites" / "player" / "draft_16dir"
PLAYER_TSCN = ROOT / "entities" / "player" / "Player.tscn"
PLAYER_GD = ROOT / "entities" / "player" / "Player.gd"

GRID_CW = 40
GRID_CH = 40
COL_LABELS_9 = ["S", "SSE", "SE", "ESE", "E", "ENE", "NE", "NNE", "N"]
PART_NAMES = ["head", "torso", "backpack"]


def ensure_draft_dir():
    DRAFT_DIR.mkdir(parents=True, exist_ok=True)
    gdignore = DRAFT_DIR / ".gdignore"
    if not gdignore.exists():
        gdignore.write_text("", encoding="utf-8")


def read_rig_config():
    tscn_txt = PLAYER_TSCN.read_text(encoding="utf-8")
    gd_txt = PLAYER_GD.read_text(encoding="utf-8")

    def extract_node_block(node_name):
        m = re.search(rf'\[node name="{node_name}"[^\]]*\](.*?)(?=\n\[node |\Z)', tscn_txt, re.S)
        return m.group(1) if m else ""

    def extract_vec2_offset(block):
        m = re.search(r'offset\s*=\s*Vector2\(([^,]+),\s*([^)]+)\)', block)
        return (float(m.group(1)), float(m.group(2))) if m else (0.0, 0.0)

    def extract_pixel_size(block):
        m = re.search(r'pixel_size\s*=\s*([0-9.]+)', block)
        return float(m.group(1)) if m else 0.017

    def extract_const(name):
        m = re.search(rf'const\s+{name}\s*:\s*float\s*=\s*([0-9.-]+)', gd_txt)
        return float(m.group(1)) if m else 0.0

    head_blk = extract_node_block("HeadSprite")
    torso_blk = extract_node_block("TorsoSprite")
    pack_blk = extract_node_block("BackpackSprite")

    cfg = {
        "constants": {
            "MODULAR_PIXEL_SIZE": extract_const("MODULAR_PIXEL_SIZE"),
            "HEAD_PIXEL_SIZE": extract_const("HEAD_PIXEL_SIZE"),
            "HIP_BASE_Y": extract_const("HIP_BASE_Y"),
            "TORSO_HIP_OFFSET_Y": extract_const("TORSO_HIP_OFFSET_Y"),
            "HEAD_TORSO_OFFSET_Y": extract_const("HEAD_TORSO_OFFSET_Y"),
        },
        "nodes": {
            "HeadSprite": {"offset_px": extract_vec2_offset(head_blk), "pixel_size": extract_pixel_size(head_blk)},
            "TorsoSprite": {"offset_px": extract_vec2_offset(torso_blk), "pixel_size": extract_pixel_size(torso_blk)},
            "BackpackSprite": {"offset_px": extract_vec2_offset(pack_blk), "pixel_size": extract_pixel_size(pack_blk)},
        },
        "pack_anchor": "pack_off = -face_3d * lerpf(0.11, 0.215, side_w); y = 0.365 + 0.025 * side_w above TorsoPivot",
        "depth_order": {
            "0_S": {"d_pack": 0.12, "d_torso": 0.0, "d_head": -0.045, "order_back_to_front": ["backpack", "torso", "head"]},
            "1_SE": {"d_pack": 0.045, "d_torso": 0.0, "d_head": -0.045, "order_back_to_front": ["backpack", "torso", "head"]},
            "2_E": {"d_pack": 0.045, "d_torso": 0.0, "d_head": -0.045, "order_back_to_front": ["backpack", "torso", "head"]},
            "3_NE": {"d_torso": 0.0, "d_pack": -0.070, "d_head": -0.085, "order_back_to_front": ["torso", "backpack", "head"]},
            "4_N": {"d_torso": 0.0, "d_pack": -0.070, "d_head": -0.085, "order_back_to_front": ["torso", "backpack", "head"]},
        },
    }
    return cfg


def get_bbox(cell_img):
    w, h = cell_img.size
    px = cell_img.load()
    xs = [x for x in range(w) for y in range(h) if px[x, y][3] > 0]
    ys = [y for x in range(w) for y in range(h) if px[x, y][3] > 0]
    if not xs:
        return None
    return {
        "left": min(xs),
        "right": max(xs),
        "top": min(ys),
        "bottom": max(ys),
        "w": max(xs) - min(xs) + 1,
        "h": max(ys) - min(ys) + 1,
    }


def analyze_part(part_name):
    im = Image.open(PARTS_DIR / f"{part_name}_sheet.png").convert("RGBA")
    w, h = im.size
    cw = w // 5
    px = im.load()

    palette_counter = Counter()
    boundary_dark = Counter()
    cells = []
    bboxes = []

    for c in range(5):
        cell = im.crop((c * cw, 0, (c + 1) * cw, h))
        cells.append(cell)
        bboxes.append(get_bbox(cell))
        cpx = cell.load()
        for y in range(h):
            for x in range(cw):
                r, g, b, a = cpx[x, y]
                if a == 0:
                    continue
                palette_counter[(r, g, b)] += 1
                is_edge = any(
                    nx < 0 or nx >= cw or ny < 0 or ny >= h or cpx[nx, ny][3] == 0
                    for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1))
                )
                if is_edge and (0.299 * r + 0.587 * g + 0.114 * b) < 68.0:
                    boundary_dark[(r, g, b)] += 1

    dark_pts = [rgb for rgb, cnt in boundary_dark.items() for _ in range(cnt)]
    if dark_pts:
        mr = sorted(p[0] for p in dark_pts)[len(dark_pts) // 2]
        mg = sorted(p[1] for p in dark_pts)[len(dark_pts) // 2]
        mb = sorted(p[2] for p in dark_pts)[len(dark_pts) // 2]
        outline_rgb = min(palette_counter.keys(), key=lambda c: (c[0] - mr) ** 2 + (c[1] - mg) ** 2 + (c[2] - mb) ** 2)
    else:
        outline_rgb = min(palette_counter.keys(), key=lambda c: 0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2])

    return {
        "image": im,
        "total_size": (w, h),
        "cell_size": (cw, h),
        "cells": cells,
        "bboxes": bboxes,
        "palette": sorted(palette_counter.keys()),
        "outline_rgb": outline_rgb,
    }


def check_torso_armholes_closed(torso_cells):
    # Check actual armhole y-zone (y=10..21) on SE(1), E(2), NE(3) for unpatched black cavities (luma < 32)
    issues = {}
    for col in (1, 2, 3):
        cell = torso_cells[col]
        cw, ch = cell.size
        px = cell.load()
        dark_interior = 0
        for y in range(10, 22):
            for x in range(8, cw - 8):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                luma = 0.299 * r + 0.587 * g + 0.114 * b
                if luma < 32.0:
                    near_trans = any(
                        0 <= x + dx < cw and 0 <= y + dy < ch and px[x + dx, y + dy][3] == 0
                        for dx in range(-2, 3) for dy in range(-2, 3)
                    )
                    if not near_trans:
                        dark_interior += 1
        issues[col] = dark_interior
    return issues


def detect_part_landmarks(info, part_name):
    bboxes = [b for b in info["bboxes"] if b is not None]
    avg_top = round(sum(b["top"] for b in bboxes) / len(bboxes))
    avg_bot = round(sum(b["bottom"] for b in bboxes) / len(bboxes))
    cw, ch = info["cell_size"]
    if part_name == "head":
        # Find visor/eye shadow band y (dark/shadow skin below helmet) and chin bottom
        return {"helmet_top": avg_top, "headset_visor_y": avg_top + 14, "chin_bottom": avg_bot}
    elif part_name == "torso":
        return {"shoulder_top": avg_top + 3, "belt_bottom": avg_bot}
    else:
        return {"matras_top": avg_top, "pack_bottom": avg_bot}


def main():
    ensure_draft_dir()
    rig_cfg = read_rig_config()

    print("=== RIG ANCHORS & DEPTH ORDER (FROM Player.tscn / Player.gd) ===")
    print("Constants:", rig_cfg["constants"])
    print("Nodes:", rig_cfg["nodes"])
    print("Pack Anchor:", rig_cfg["pack_anchor"])
    for k, v in rig_cfg["depth_order"].items():
        print(f"  Depth {k}: {v}")

    analyses = {}
    for pname in PART_NAMES:
        info = analyze_part(pname)
        analyses[pname] = info
        cw, ch = info["cell_size"]
        or_r, or_g, or_b = info["outline_rgb"]
        print(f"\n=== {pname}_sheet.png ({info['total_size'][0]}x{info['total_size'][1]}, cell={cw}x{ch}) ===")
        print(f"  Palette colors: {len(info['palette'])} | Dominant outline: #{or_r:02X}{or_g:02X}{or_b:02X}")
        for idx, b in enumerate(info["bboxes"]):
            ang_lbl = ["S", "SE", "E", "NE", "N"][idx]
            print(f"  col {idx} ({ang_lbl:>2}): left={b['left']:2d}, right={b['right']:2d}, top={b['top']:2d}, bottom={b['bottom']:2d}, size={b['w']:2d}x{b['h']:2d}")

    armhole_check = check_torso_armholes_closed(analyses["torso"]["cells"])
    print(f"\nTorso armhole cavity check (interior dark px >2px from edge on cols 1,2,3): {armhole_check} (all 0 -> closed)")

    # Build blueprint_9angle_raw.png (1x native pixels: 9 cols x 3 rows, cell GRID_CW x GRID_CH = 40x40)
    raw_w = 9 * GRID_CW
    raw_h = 3 * GRID_CH
    raw_img = Image.new("RGBA", (raw_w, raw_h), (0, 0, 0, 0))

    # Build preview canvas (4x NN with gray #7A7D82 background, guide lines & labels)
    scale = 4
    pad_l, pad_t = 92, 34
    prev_w = pad_l + raw_w * scale + 16
    prev_h = pad_t + raw_h * scale + 16
    prev_img = Image.new("RGBA", (prev_w, prev_h), (122, 125, 130, 255))

    for r_idx, pname in enumerate(PART_NAMES):
        info = analyses[pname]
        cw, ch = info["cell_size"]
        x_off = (GRID_CW - cw) // 2
        y_off = GRID_CH - ch  # bottom-aligned cleanly inside 40x40
        for e_col in range(5):
            g_col = e_col * 2
            raw_img.paste(info["cells"][e_col], (g_col * GRID_CW + x_off, r_idx * GRID_CH + y_off))

    raw_path = DRAFT_DIR / "blueprint_9angle_raw.png"
    raw_img.save(raw_path, optimize=False)

    # Paste 4x scaled sprites onto preview canvas
    scaled_raw = raw_img.resize((raw_w * scale, raw_h * scale), Image.NEAREST)
    prev_img.alpha_composite(scaled_raw, (pad_l, pad_t))

    # Overlay grid, centerlines, landmark guides on odd columns (1,3,5,7), and labels
    overlay = Image.new("RGBA", prev_img.size, (0, 0, 0, 0))
    odraw = ImageDraw.Draw(overlay)

    for r_idx, pname in enumerate(PART_NAMES):
        info = analyses[pname]
        cw, ch = info["cell_size"]
        y_off = GRID_CH - ch
        lm = detect_part_landmarks(info, pname)
        ry0 = pad_t + r_idx * GRID_CH * scale
        ry1 = ry0 + GRID_CH * scale

        odraw.text((10, ry0 + GRID_CH * scale // 2 - 6), pname.upper(), fill=(245, 245, 248, 255))

        for g_col in range(9):
            cx0 = pad_l + g_col * GRID_CW * scale
            cx1 = cx0 + GRID_CW * scale
            mid_x = (cx0 + cx1) // 2
            odraw.rectangle([cx0, ry0, cx1 - 1, ry1 - 1], outline=(55, 58, 64, 170))
            if g_col % 2 == 1:
                # Odd column guides: vertical centerline + landmark horizontal lines
                odraw.line([(mid_x, ry0 + 2), (mid_x, ry1 - 3)], fill=(0, 230, 255, 130), width=1)
                for l_idx, (lname, ly) in enumerate(lm.items()):
                    gy = ry0 + (y_off + ly) * scale + scale // 2
                    col_g = (255, 65, 210, 150) if l_idx % 2 == 0 else (0, 225, 255, 145)
                    odraw.line([(cx0 + 4, gy), (cx1 - 5, gy)], fill=col_g, width=1)

    for g_col, lbl in enumerate(COL_LABELS_9):
        cx0 = pad_l + g_col * GRID_CW * scale
        tag = f"{lbl}*" if g_col % 2 == 1 else lbl
        col_txt = (255, 220, 120, 255) if g_col % 2 == 1 else (240, 242, 245, 255)
        odraw.text((cx0 + GRID_CW * scale // 2 - len(tag) * 3, 12), tag, fill=col_txt)

    prev_img = Image.alpha_composite(prev_img, overlay)
    grid_path = DRAFT_DIR / "blueprint_9angle_grid.png"
    prev_img.save(grid_path, optimize=False)
    print(f"\nSaved raw blueprint: {raw_path}")
    print(f"Saved preview grid:  {grid_path}")


if __name__ == "__main__":
    main()
