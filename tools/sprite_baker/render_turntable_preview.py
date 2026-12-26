import math
from pathlib import Path
from PIL import Image, ImageDraw
from build_9angle_blueprint import (
    PARTS_DIR,
    DRAFT_DIR,
    COL_LABELS_9,
    ensure_draft_dir,
    read_rig_config,
)

ANGLES_16_SPEC = [
    ("S", 0, False, 0.0),
    ("SSE", 1, False, 22.5),
    ("SE", 2, False, 45.0),
    ("ESE", 3, False, 67.5),
    ("E", 4, False, 90.0),
    ("ENE", 5, False, 112.5),
    ("NE", 6, False, 135.0),
    ("NNE", 7, False, 157.5),
    ("N", 8, False, 180.0),
    ("NNW", 7, True, 202.5),
    ("NW", 6, True, 225.0),
    ("WNW", 5, True, 247.5),
    ("W", 4, True, 270.0),
    ("WSW", 3, True, 292.5),
    ("SW", 2, True, 315.0),
    ("SSW", 1, True, 337.5),
]


def slice_sheet(path, cols):
    im = Image.open(path).convert("RGBA")
    w, h = im.size
    cw = w // cols
    return [im.crop((c * cw, 0, (c + 1) * cw, h)) for c in range(cols)]


def assemble_frame(head_cell, torso_cell, pack_cell, col_9, flip_h, deg, rig_cfg, out_scale):
    """
    Assemble head + torso + backpack at exact Godot anchor offsets and depth_order
    onto a scaled pixel canvas (64x64 logical units @ MODULAR_PIXEL_SIZE=0.017).
    """
    ps_mod = rig_cfg["constants"]["MODULAR_PIXEL_SIZE"]  # 0.017
    ps_head = rig_cfg["constants"]["HEAD_PIXEL_SIZE"]   # 0.0158
    head_offset_y = rig_cfg["nodes"]["HeadSprite"]["offset_px"][1]        # +14.0
    torso_offset_y = rig_cfg["nodes"]["TorsoSprite"]["offset_px"][1]      # +15.5
    pack_offset_y = rig_cfg["nodes"]["BackpackSprite"]["offset_px"][1]    # -8.0
    head_torso_off_m = rig_cfg["constants"]["HEAD_TORSO_OFFSET_Y"]        # 0.505

    h_cell = head_cell.transpose(Image.FLIP_LEFT_RIGHT) if flip_h else head_cell
    t_cell = torso_cell.transpose(Image.FLIP_LEFT_RIGHT) if flip_h else torso_cell
    p_cell = pack_cell.transpose(Image.FLIP_LEFT_RIGHT) if flip_h else pack_cell

    # Canvas size in torso-pixel units (64x68 covers head + torso + pack cleanly)
    base_w, base_h = 64, 68
    canvas = Image.new("RGBA", (base_w * out_scale, base_h * out_scale), (0, 0, 0, 0))

    # TorsoPivot origin in canvas pixel coordinates (centered X, near bottom)
    cx = base_w * 0.5
    torso_pivot_y = 56.0  # in 1x torso px from top

    # facing in XZ: +Z is toward viewer (S=0 deg), +X is E (90 deg), -Z is N (180 deg)
    rad = math.radians(deg)
    face_x = math.sin(rad)
    side_w = min(1.0, abs(face_x))

    # Backpack anchor relative to TorsoPivot (pulled ~2-3px inward at ESE/E/ENE)
    pack_reach_table = [0.110, 0.150, 0.180, 0.162, 0.171, 0.162, 0.180, 0.150, 0.110]
    pack_anchor_x_m = -face_x * pack_reach_table[col_9]
    pack_anchor_y_m = 0.365 + 0.025 * side_w

    def paste_part(cell_im, cx_m, cy_m, cy_sprite_off_px, ps_sprite, lock_cx_px=None):
        cw, ch = cell_im.size
        # Optional horizontal centerline lock keeps neck-torso rotation axis rock solid across 16 angles
        cx_shift_m = 0.0
        if lock_cx_px is not None:
            from build_9angle_blueprint import get_bbox
            bb = get_bbox(cell_im)
            if bb is not None:
                actual_cx = 0.5 * (bb["left"] + bb["right"])
                # Target center is cw*0.5; apply subtle <=1px snapped offset to eliminate side sway
                target_cx = lock_cx_px
                dx_px = round(target_cx - actual_cx)
                cx_shift_m = dx_px * ps_sprite
        center_y_m = cy_m + cy_sprite_off_px * ps_sprite
        top_y_m = center_y_m + (ch * 0.5) * ps_sprite
        left_x_m = (cx_m + cx_shift_m) - (cw * 0.5) * ps_sprite

        px_per_m = out_scale / ps_mod
        dest_x = int(round(cx * out_scale + left_x_m * px_per_m))
        dest_y = int(round(torso_pivot_y * out_scale - top_y_m * px_per_m))
        dest_w = max(1, int(round(cw * ps_sprite * px_per_m)))
        dest_h = max(1, int(round(ch * ps_sprite * px_per_m)))
        scaled = cell_im.resize((dest_w, dest_h), Image.NEAREST)
        canvas.alpha_composite(scaled, (dest_x, dest_y))

    # Depth order from Player.gd: S/SSE/SE/ESE/E (col 0..4) -> pack behind torso; ENE/NE/NNE/N (col 5..8) -> pack on back
    if col_9 <= 4:
        order = ("backpack", "torso", "head")
    else:
        order = ("torso", "backpack", "head")

    for layer in order:
        if layer == "backpack":
            paste_part(p_cell, pack_anchor_x_m, pack_anchor_y_m, pack_offset_y, ps_mod)
        elif layer == "torso":
            paste_part(t_cell, 0.0, 0.0, torso_offset_y, ps_mod, lock_cx_px=18.0)
        else:
            paste_part(h_cell, 0.0, head_torso_off_m, head_offset_y, ps_head, lock_cx_px=20.0)

    return canvas


def main():
    ensure_draft_dir()
    rig_cfg = read_rig_config()

    head_9 = slice_sheet(DRAFT_DIR / "head_9_sheet.png", 9)
    torso_9 = slice_sheet(DRAFT_DIR / "torso_9_sheet.png", 9)
    pack_9 = slice_sheet(DRAFT_DIR / "backpack_9_sheet.png", 9)

    # 1. turntable_16dir_strip.png (4x NN, #7A7D82 background, labels above each frame)
    s4 = 4
    frames_4x = [
        assemble_frame(head_9[c], torso_9[c], pack_9[c], c, fl, deg, rig_cfg, s4)
        for (_, c, fl, deg) in ANGLES_16_SPEC
    ]
    fw4, fh4 = frames_4x[0].size
    lbl_h = 26
    strip_img = Image.new("RGBA", (fw4 * 16, fh4 + lbl_h), (122, 125, 130, 255))
    sdraw = ImageDraw.Draw(strip_img)
    for i, (lbl, c, _, _) in enumerate(ANGLES_16_SPEC):
        x0 = i * fw4
        sdraw.rectangle([x0, 0, x0 + fw4 - 1, fh4 + lbl_h - 1], outline=(55, 58, 64, 170))
        txt_col = (255, 224, 110, 255) if (c % 2 == 1) else (240, 242, 245, 255)
        sdraw.text((x0 + fw4 // 2 - len(lbl) * 3, 7), lbl, fill=txt_col)
        strip_img.alpha_composite(frames_4x[i], (x0, lbl_h))

    strip_path = DRAFT_DIR / "turntable_16dir_strip.png"
    strip_img.save(strip_path, optimize=False)
    print(f"Saved 16-dir strip: {strip_path} ({strip_img.size})")

    # 2. turntable_16dir_preview.gif (6x NN, ~6 FPS -> 160 ms/frame, clean disposal=2)
    s6 = 6
    frames_6x_16 = []
    for lbl, c, fl, deg in ANGLES_16_SPEC:
        fr_rgba = assemble_frame(head_9[c], torso_9[c], pack_9[c], c, fl, deg, rig_cfg, s6)
        bg = Image.new("RGBA", (fr_rgba.width, fr_rgba.height + 28), (122, 125, 130, 255))
        d = ImageDraw.Draw(bg)
        txt = f"16-DIR  {lbl} ({deg:.1f}°)"
        d.text((bg.width // 2 - len(txt) * 3, 8), txt, fill=(245, 245, 248, 255))
        bg.alpha_composite(fr_rgba, (0, 28))
        frames_6x_16.append(bg.convert("P", palette=Image.ADAPTIVE))

    gif16_path = DRAFT_DIR / "turntable_16dir_preview.gif"
    frames_6x_16[0].save(
        gif16_path,
        save_all=True,
        append_images=frames_6x_16[1:],
        duration=260,
        loop=0,
        disposal=2,
    )
    print(f"Saved 16-dir GIF:   {gif16_path} ({len(frames_6x_16)} frames @ 260ms / ~3.85 FPS)")

    # 3. turntable_comparison_8vs16.gif (6x NN side-by-side, identical 2.56s full-turn duration)
    head_5 = slice_sheet(PARTS_DIR / "head_sheet.png", 5)
    torso_5 = slice_sheet(PARTS_DIR / "torso_sheet.png", 5)
    pack_5 = slice_sheet(PARTS_DIR / "backpack_sheet.png", 5)

    # 8-direction steps mapped across the same 16 ticks (every 2 ticks steps 45 deg cleanly)
    cmp_frames = []
    cw6, ch6 = frames_6x_16[0].size
    total_w = cw6 * 2 + 12
    for t in range(16):
        lbl16, c16, fl16, deg16 = ANGLES_16_SPEC[t]
        t8 = (t // 2) * 2
        lbl8, c9_for_8, fl8, deg8 = ANGLES_16_SPEC[t8]
        e5 = c9_for_8 // 2

        left_rgba = assemble_frame(head_5[e5], torso_5[e5], pack_5[e5], c9_for_8, fl8, deg8, rig_cfg, s6)
        right_rgba = assemble_frame(head_9[c16], torso_9[c16], pack_9[c16], c16, fl16, deg16, rig_cfg, s6)

        board = Image.new("RGBA", (total_w, ch6 + 6), (122, 125, 130, 255))
        bdraw = ImageDraw.Draw(board)
        bdraw.line([(cw6 + 6, 6), (cw6 + 6, board.height - 6)], fill=(70, 74, 80, 255), width=2)
        t_left = f"8-DIR: {lbl8}"
        t_right = f"16-DIR: {lbl16}"
        bdraw.text((cw6 // 2 - len(t_left) * 3, 8), t_left, fill=(235, 238, 242, 255))
        bdraw.text((cw6 + 12 + cw6 // 2 - len(t_right) * 3, 8), t_right, fill=(255, 224, 110, 255))
        board.alpha_composite(left_rgba, (0, 28))
        board.alpha_composite(right_rgba, (cw6 + 12, 28))
        cmp_frames.append(board.convert("P", palette=Image.ADAPTIVE))

    cmp_path = DRAFT_DIR / "turntable_comparison_8vs16.gif"
    cmp_frames[0].save(
        cmp_path,
        save_all=True,
        append_images=cmp_frames[1:],
        duration=260,
        loop=0,
        disposal=2,
    )
    print(f"Saved 8vs16 GIF:    {cmp_path} ({len(cmp_frames)} frames @ 260ms / ~3.85 FPS)")


if __name__ == "__main__":
    main()
