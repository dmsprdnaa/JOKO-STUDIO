import json
import math
from pathlib import Path
from PIL import Image, ImageDraw
from build_9angle_blueprint import ROOT, PARTS_DIR, DRAFT_DIR, COL_LABELS_9, ensure_draft_dir, read_rig_config
from render_turntable_preview import slice_sheet, assemble_frame

PARTS_16_DIR = ROOT / "assets" / "sprites" / "player" / "parts_16dir"


def main():
    ensure_draft_dir()
    PARTS_16_DIR.mkdir(parents=True, exist_ok=True)
    rig_cfg = read_rig_config()

    ps_mod = rig_cfg["constants"]["MODULAR_PIXEL_SIZE"]      # 0.017
    ps_head = rig_cfg["constants"]["HEAD_PIXEL_SIZE"]       # 0.0158
    ps_weap = 0.0155
    hip_base_y = rig_cfg["constants"]["HIP_BASE_Y"]         # 0.490
    torso_hip_off_y = rig_cfg["constants"]["TORSO_HIP_OFFSET_Y"]   # 0.034
    head_torso_off_y = rig_cfg["constants"]["HEAD_TORSO_OFFSET_Y"] # 0.505

    angles_dict = {}
    for col in range(9):
        deg = col * 22.5
        rad = math.radians(deg)
        # World XZ facing vector: S=0 deg -> (0, 0, +1), E=90 deg -> (+1, 0, 0), N=180 deg -> (0, 0, -1)
        fx = math.sin(rad)
        fz = math.cos(rad)
        # Character right vector = face_3d x UP = (-fz, 0, fx)
        rx = -fz
        rz = fx

        side_w = min(1.0, abs(fx))
        arm_fwd_dot = -fz # against cam_forward=(0,0,-1) -> wait: fz=+1(S) means facing camera -> cam_fwd=(0,0,-1) dot face = -1
        diag_rear_blend = max(0.0, min(1.0, (-fz - 0.15) / 0.60))
        rear_blend = max(0.0, min(1.0, (-fz - 0.45) / 0.43))

        # Exact Shoulder anchor interpolation matching Player.gd overlap rules (SHOULDER_HALF_W=0.138, SHOULDER_Y=0.444)
        sh_w = 0.138 + (-0.040) * diag_rear_blend
        sh_y = 0.444 + (-0.020) * rear_blend
        sh_fwd = -0.005 * (1.0 - rear_blend) - 0.022 * rear_blend
        sh_l = [round(rx * (-sh_w) + fx * sh_fwd, 4), round(sh_y, 4), round(rz * (-sh_w) + fz * sh_fwd, 4)]
        sh_r = [round(rx * sh_w + fx * sh_fwd, 4), round(sh_y, 4), round(rz * sh_w + fz * sh_fwd, 4)]

        # Exact Hip anchor interpolation: bump SSE/SSW (col 1) slightly wider (~2-3px) for clean S -> SSE -> SE leg bridge
        hip_w_table = [0.105, 0.120, 0.095, 0.088, 0.082, 0.088, 0.096, 0.108, 0.105]
        hip_w = hip_w_table[col]
        hip_l = [round(-rx * hip_w, 4), 0.0, round(-rz * hip_w, 4)]
        hip_r = [round(rx * hip_w, 4), 0.0, round(rz * hip_w, 4)]

        # Backpack anchor relative to TorsoPivot (pulled ~2-3px / 0.042-0.044m closer to spine on ESE/E/ENE)
        pack_reach_table = [0.110, 0.150, 0.180, 0.162, 0.171, 0.162, 0.180, 0.150, 0.110]
        pack_reach = pack_reach_table[col]
        pack_x = -fx * pack_reach
        pack_z = -fz * pack_reach
        pack_y = 0.365 + 0.025 * side_w

        # Depth ordering & camera Z offsets for 9 indices (0..8): back (+) -> front (-)
        if col == 0:  # S: Torso -> UpperArm -> ForearmFar -> Weapon -> ForearmNear/Hand
            depths = {"backpack": 0.120, "legs": 0.022, "pelvis": 0.010, "torso": 0.000, "head": -0.045, "upper_arms": -0.055, "forearm_far": -0.072, "weapon": -0.088, "forearm_near": -0.096}
            order = ["backpack", "legs", "pelvis", "torso", "head", "upper_arms", "forearm_far", "weapon", "forearm_near"]
        elif col in (1, 2):  # SSE, SE (and SSW/SW): Torso -> UpperArm -> Weapon -> Hand/ForearmNear
            t = 0.0 if col == 2 else 0.5
            depths = {"legs_far": 0.075, "backpack": round(0.045 + 0.02 * t, 3), "pelvis": 0.024, "legs_near": 0.008, "torso": 0.000, "head": -0.045, "upper_arm": -0.056, "forearm_far": -0.070, "weapon": -0.082, "forearm_near": -0.090}
            order = ["legs_far", "backpack", "pelvis", "legs_near", "torso", "head", "upper_arm", "forearm_far", "weapon", "forearm_near"]
        elif col in (3, 4):  # ESE, E (and WSW/W): Pack hugs back spine cleanly
            depths = {"legs_far": 0.075, "backpack": 0.045, "pelvis": 0.024, "legs_near": 0.008, "torso": 0.000, "head": -0.045, "upper_arm": -0.056, "weapon": -0.078, "forearm_near": -0.086}
            order = ["legs_far", "backpack", "pelvis", "legs_near", "torso", "head", "upper_arm", "weapon", "forearm_near"]
        elif col == 5:  # ENE (and WNW): Torso & Backpack on back -> NearArm & Weapon strictly IN FRONT so strap never cuts arm!
            depths = {"legs_far": 0.075, "arm_far": 0.065, "pelvis": 0.024, "legs_near": 0.008, "torso": 0.000, "backpack": -0.022, "upper_arm": -0.042, "weapon": -0.058, "forearm_near": -0.068, "head": -0.080}
            order = ["legs_far", "arm_far", "pelvis", "legs_near", "torso", "backpack", "upper_arm", "weapon", "forearm_near", "head"]
        elif col == 6:  # NE (and NW): Arms & Weapon STRICTLY behind Torso -> Backpack (zero arm/hand over backpack!)
            depths = {"arm_far": 0.085, "legs_far": 0.075, "weapon": 0.065, "upper_arm": 0.058, "forearm_near": 0.048, "pelvis": 0.024, "legs_near": 0.008, "torso": 0.000, "backpack": -0.070, "head": -0.085}
            order = ["arm_far", "legs_far", "weapon", "upper_arm", "forearm_near", "pelvis", "legs_near", "torso", "backpack", "head"]
        elif col == 7:  # NNE (and NNW): Weapon/Arm/Hand behind Torso -> Backpack
            depths = {"weapon": 0.095, "upper_arm": 0.078, "forearm_near": 0.072, "arm_far": 0.082, "legs_far": 0.025, "pelvis": 0.018, "legs_near": 0.012, "torso": 0.000, "backpack": -0.070, "head": -0.085}
            order = ["weapon", "arm_far", "upper_arm", "forearm_near", "legs_far", "pelvis", "legs_near", "torso", "backpack", "head"]
        else:  # 8: N: Weapon/Arms behind Torso -> Backpack
            depths = {"weapon": 0.105, "upper_arm": 0.088, "forearm_near": 0.088, "arm_far": 0.088, "legs_far": 0.025, "pelvis": 0.012, "legs_near": 0.015, "torso": 0.000, "backpack": -0.070, "head": -0.085}
            order = ["weapon", "arms", "legs", "pelvis", "torso", "backpack", "head"]

        # Map 9-dir index to nearest 5-dir weapon/limb sheet index + 16-dir hand/weapon blend params
        limb_map_5 = [0, 1, 1, 2, 2, 2, 3, 3, 4][col]
        keep_far_arm = (col in (0, 1, 7, 8))
        sse_blend_s_to_se = 0.50 if col == 1 else (1.0 if col == 2 else 0.0)
        ene_foreshorten = 0.78 if col == 5 else (0.90 if col == 6 else 1.0)
        weapon_inward_pull_m = 0.055 if col == 5 else (0.022 if col == 3 else 0.0)
        # NE/NW (col 6): tuck arm_anchor ~1.5px (0.0255m) inward so peach forearm base hugs shoulder behind pack
        arm_anchor_inward_x = -0.0255 if col == 6 else 0.0
        angles_dict[str(col)] = {
            "label": COL_LABELS_9[col],
            "angle_deg": deg,
            "limb_weapon_col_5": limb_map_5,
            "keep_far_arm": keep_far_arm,
            "sse_blend_s_to_se": sse_blend_s_to_se,
            "ene_forearm_foreshorten_x": ene_foreshorten,
            "weapon_inward_pull_m": weapon_inward_pull_m,
            "arm_anchor": {"x": round(arm_anchor_inward_x, 4), "y": round(sh_y, 4), "z": round(sh_fwd, 4)},
            "torso_anchor_m": [0.0, torso_hip_off_y, 0.0],
            "head_anchor_m": [0.0, head_torso_off_y, 0.0],
            "backpack_anchor_m": [round(pack_x, 4), round(pack_y, 4), round(pack_z, 4)],
            "pelvis_anchor_m": [0.0, 0.048, 0.0],
            "shoulder_l_m": sh_l,
            "shoulder_r_m": sh_r,
            "hip_l_m": hip_l,
            "hip_r_m": hip_r,
            "hip_half_w_m": round(hip_w, 4),
            "depths": depths,
            "depth_order": order,
        }

    meta = {
        "schema_version": "16dir_modular_v1",
        "sector_count": 16,
        "sector_step_deg": 22.5,
        "hysteresis_deg": 4.0,
        "pixel_size": {
            "modular": ps_mod,
            "head": ps_head,
            "weapon": ps_weap,
        },
        "sprite_offsets_px": {
            "head": list(rig_cfg["nodes"]["HeadSprite"]["offset_px"]),
            "torso": list(rig_cfg["nodes"]["TorsoSprite"]["offset_px"]),
            "backpack": list(rig_cfg["nodes"]["BackpackSprite"]["offset_px"]),
            "pelvis": [0.0, -4.0],
            "weapon": [0.0, 4.0],
        },
        "weapon_meta": {
            "cell_size_px": [44, 24],
            "0": {"label": "S",   "grip_px": [22.5, 16.4], "grip_off_px": [-0.5, 4.4], "muzzle_px": [22.5, 7.5], "cylinder_px": [22.5, 8.5], "flashlight_px": [22.5, 10.3], "muzzle_m": [0.000, 0.138], "cylinder_m": [0.000, 0.122], "flashlight_m": [0.000, 0.095]},
            "1": {"label": "SSE", "grip_px": [21.6, 15.8], "grip_off_px": [ 0.4, 3.8], "muzzle_px": [30.3, 7.5], "cylinder_px": [24.8, 8.5], "flashlight_px": [26.7, 10.2], "muzzle_m": [0.135, 0.129], "cylinder_m": [0.050, 0.113], "flashlight_m": [0.079, 0.087]},
            "2": {"label": "SE",  "grip_px": [21.0, 15.6], "grip_off_px": [ 1.0, 3.6], "muzzle_px": [38.5, 7.5], "cylinder_px": [26.5, 8.5], "flashlight_px": [30.9, 10.2], "muzzle_m": [0.271, 0.126], "cylinder_m": [0.085, 0.110], "flashlight_m": [0.153, 0.084]},
            "3": {"label": "ESE", "grip_px": [20.9, 15.6], "grip_off_px": [ 1.1, 3.6], "muzzle_px": [39.3, 7.5], "cylinder_px": [27.0, 8.5], "flashlight_px": [31.9, 10.2], "muzzle_m": [0.285, 0.126], "cylinder_m": [0.095, 0.110], "flashlight_m": [0.171, 0.084]},
            "4": {"label": "E",   "grip_px": [20.8, 15.6], "grip_off_px": [ 1.2, 3.6], "muzzle_px": [40.5, 7.5], "cylinder_px": [27.5, 8.5], "flashlight_px": [32.9, 10.2], "muzzle_m": [0.305, 0.126], "cylinder_m": [0.104, 0.110], "flashlight_m": [0.188, 0.084]},
            "5": {"label": "ENE", "grip_px": [20.9, 15.7], "grip_off_px": [ 1.1, 3.7], "muzzle_px": [38.3, 8.0], "cylinder_px": [26.8, 9.0], "flashlight_px": [31.1, 10.7], "muzzle_m": [0.270, 0.119], "cylinder_m": [0.091, 0.104], "flashlight_m": [0.158, 0.078]},
            "6": {"label": "NE",  "grip_px": [21.0, 15.8], "grip_off_px": [ 1.0, 3.8], "muzzle_px": [37.5, 8.5], "cylinder_px": [26.0, 9.5], "flashlight_px": [29.9, 11.2], "muzzle_m": [0.256, 0.113], "cylinder_m": [0.078, 0.098], "flashlight_m": [0.138, 0.071]},
            "7": {"label": "NNE", "grip_px": [21.6, 16.0], "grip_off_px": [ 0.4, 4.0], "muzzle_px": [29.2, 8.5], "cylinder_px": [24.5, 9.0], "flashlight_px": [25.7, 11.0], "muzzle_m": [0.118, 0.116], "cylinder_m": [0.045, 0.109], "flashlight_m": [0.064, 0.078]},
            "8": {"label": "N",   "grip_px": [22.5, 16.2], "grip_off_px": [-0.5, 4.2], "muzzle_px": [22.5, 6.0], "cylinder_px": [22.5, 8.5], "flashlight_px": [22.5, 8.8],  "muzzle_m": [0.000, 0.158], "cylinder_m": [0.000, 0.119], "flashlight_m": [0.000, 0.115]},
        },
        "angles": angles_dict,
    }

    meta_path = PARTS_16_DIR / "player_rig_meta.json"
    meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
    print(f"Saved rig metadata: {meta_path}")

    # Build modular_16dir_audit.png (4x NN, all 9 angles with anchor markers)
    head_9 = slice_sheet(PARTS_16_DIR / "head_9_sheet.png", 9)
    torso_9 = slice_sheet(PARTS_16_DIR / "torso_9_sheet.png", 9)
    pack_9 = slice_sheet(PARTS_16_DIR / "backpack_9_sheet.png", 9)
    pelvis_5 = slice_sheet(PARTS_DIR / "pelvis_sheet.png", 5)

    s4 = 4
    cell_w, cell_h = 64 * s4, 68 * s4
    top_pad, bot_pad = 36, 46
    board = Image.new("RGBA", (cell_w * 9, cell_h + top_pad + bot_pad), (112, 116, 122, 255))
    draw = ImageDraw.Draw(board)

    px_per_m = s4 / ps_mod
    cx_base = 32.0 * s4
    torso_piv_y = 56.0 * s4

    def draw_cross(x, y, col, lbl=""):
        r = 4
        draw.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=(18, 18, 22, 255))
        if lbl:
            draw.text((x + 6, y - 5), lbl, fill=col)

    for c in range(9):
        deg = c * 22.5
        a_info = angles_dict[str(c)]
        limb5 = a_info["limb_weapon_col_5"]

        # Assemble pelvis + modular upper body frame
        fr = assemble_frame(head_9[c], torso_9[c], pack_9[c], c, False, deg, rig_cfg, s4)

        # Paste scaled pelvis slightly tucked at hip hinge (below TorsoPivot)
        pel_im = pelvis_5[limb5]
        pw, ph = pel_im.size
        pel_dest_w = int(round(pw * 0.82 * s4))
        pel_dest_h = int(round(ph * 0.68 * s4))
        pel_scaled = pel_im.resize((pel_dest_w, pel_dest_h), Image.NEAREST)
        pel_x = int(round(cx_base - pel_dest_w * 0.5))
        pel_y = int(round(torso_piv_y - (0.014 - (-4.0 * 0.68 * ps_mod)) * px_per_m - pel_dest_h * 0.5))

        x0 = c * cell_w
        y0 = top_pad
        draw.rectangle([x0, 0, x0 + cell_w - 1, board.height - 1], outline=(55, 58, 64, 180))
        lbl = f"{c}: {COL_LABELS_9[c]} ({deg:.1f}°)"
        draw.text((x0 + cell_w // 2 - len(lbl) * 3, 10), lbl, fill=(255, 224, 110, 255) if c % 2 == 1 else (240, 242, 245, 255))

        # Paste pelvis behind/at torso hinge, then assembled head+torso+pack
        board.alpha_composite(pel_scaled, (x0 + pel_x, y0 + pel_y))
        board.alpha_composite(fr, (x0, y0))

        # Draw colored anchor markers: Head(Cyan), Shoulders(Yellow/Orange), Backpack(Lime), Pelvis(Magenta)
        hx = x0 + cx_base + a_info["head_anchor_m"][0] * px_per_m
        hy = y0 + torso_piv_y - a_info["head_anchor_m"][1] * px_per_m
        px = x0 + cx_base + a_info["pelvis_anchor_m"][0] * px_per_m
        py = y0 + torso_piv_y - a_info["pelvis_anchor_m"][1] * px_per_m
        bx = x0 + cx_base + a_info["backpack_anchor_m"][0] * px_per_m
        by = y0 + torso_piv_y - a_info["backpack_anchor_m"][1] * px_per_m
        slx = x0 + cx_base + a_info["shoulder_l_m"][0] * px_per_m
        sly = y0 + torso_piv_y - a_info["shoulder_l_m"][1] * px_per_m
        srx = x0 + cx_base + a_info["shoulder_r_m"][0] * px_per_m
        sry = y0 + torso_piv_y - a_info["shoulder_r_m"][1] * px_per_m

        draw_cross(bx, by, (90, 255, 110, 255))   # Backpack = Green
        draw_cross(px, py, (255, 80, 220, 255))   # Pelvis = Magenta
        draw_cross(slx, sly, (255, 220, 60, 255)) # Shoulder L = Yellow
        draw_cross(srx, sry, (255, 145, 50, 255)) # Shoulder R = Orange
        draw_cross(hx, hy, (60, 235, 255, 255))   # Head = Cyan

    # Legend bar at bottom
    leg_y = top_pad + cell_h + 14
    draw.text((16, leg_y), "ANCHORS:  [CYAN] Head   [YELLOW] Shoulder L   [ORANGE] Shoulder R   [GREEN] Backpack   [MAGENTA] Pelvis", fill=(245, 246, 250, 255))

    audit_path = DRAFT_DIR / "modular_16dir_audit.png"
    board.save(audit_path, optimize=False)
    print(f"Saved modular audit preview: {audit_path}")


if __name__ == "__main__":
    main()
