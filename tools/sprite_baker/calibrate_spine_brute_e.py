#!/usr/bin/env python3
"""
Stage 1 Isolated Angle `E` Calibration for SpineBrute (6 modular parts, NO pelvis).
Calibrates quadruped side profile (facing +X right) so proportions, low dorsal arch,
small low-tucked head, flat crimson forefist, far bent arm, stretched hind leg,
and stepped inner leg align cleanly on a single ground_y line.

Outputs strictly to res://assets/sprites/enemies/spine_brute/preview/:
  - spine_brute_e_calibration.png
  - rig_e_calibration.json
"""

import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance

ROOT = Path(__file__).resolve().parents[2]
SB_ROOT = ROOT / "assets" / "sprites" / "enemies" / "spine_brute"
DRAFT_DIR = SB_ROOT / "draft_16dir"
PARTS_DIR = SB_ROOT / "parts_16dir"
PREVIEW_DIR = SB_ROOT / "preview"

COL_E = 4


def load_e_part(name: str) -> Image.Image:
    im = Image.open(PARTS_DIR / f"{name}_9_sheet.png").convert("RGBA")
    cw = im.width // 9
    return im.crop((COL_E * cw, 0, (COL_E + 1) * cw, im.height))


def tint_brightness_80(im: Image.Image, factor: float = 0.80) -> Image.Image:
    arr = np.array(im).copy()
    op = arr[:, :, 3] > 0
    if np.any(op):
        rgb = arr[op, :3].astype(np.float32)
        ink = np.mean(rgb, axis=1) <= 26.0
        dark = np.clip(np.round(rgb * factor), 10, 255).astype(np.uint8)
        dark[ink] = arr[op, :3][ink]
        arr[op, :3] = dark
    return Image.fromarray(arr, mode="RGBA")


def find_bbox(im: Image.Image) -> tuple[int, int, int, int]:
    arr = np.array(im)
    ys, xs = np.where(arr[:, :, 3] > 0)
    return int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())


def transform_and_blit(
    canvas: Image.Image,
    im: Image.Image,
    pivot_xy: tuple[float, float],
    dest_xy: tuple[float, float],
    angle_cw_deg: float,
    scale: float = 1.0,
) -> tuple[Image.Image, tuple[int, int, int, int]]:
    """
    Scale (Nearest) + rotate clockwise around `pivot_xy`, placing `pivot_xy` at `dest_xy`.
    Returns `(composited_layer_crop_bbox_info)` + draws directly onto `canvas`.
    """
    w, h = im.size
    px, py = pivot_xy
    src = im
    if abs(scale - 1.0) > 0.005:
        nw = max(4, int(round(w * scale)))
        nh = max(4, int(round(h * scale)))
        px *= nw / float(w)
        py *= nh / float(h)
        src = src.resize((nw, nh), Image.Resampling.NEAREST)
        w, h = nw, nh

    rad = max(w, h) + 12
    sq = Image.new("RGBA", (rad * 2, rad * 2), (0, 0, 0, 0))
    sq.paste(src, (int(round(rad - px)), int(round(rad - py))))
    rot = sq.rotate(-angle_cw_deg, resample=Image.Resampling.NEAREST, expand=False) if abs(angle_cw_deg) > 0.1 else sq
    dx = int(round(dest_xy[0] - rad))
    dy = int(round(dest_xy[1] - rad))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.alpha_composite(rot, (dx, dy))
    canvas.alpha_composite(layer)
    arr = np.array(layer)
    ys, xs = np.where(arr[:, :, 3] > 0)
    bbox = (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else (0, 0, 0, 0)
    return rot, bbox


def rotate_offset(ox: float, oy: float, angle_cw_deg: float) -> tuple[float, float]:
    r = math.radians(angle_cw_deg)
    return (ox * math.cos(r) - oy * math.sin(r), ox * math.sin(r) + oy * math.cos(r))


def main() -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)

    im_head = load_e_part("head")
    im_torso = load_e_part("torso")
    im_uarm_n = load_e_part("upper_arm")
    im_farm_n = load_e_part("forearm")
    im_thigh_n = load_e_part("thigh")
    im_shin_n = load_e_part("shin_foot")

    # ~80% brightness depth variants for Far limbs behind Torso
    im_uarm_f = tint_brightness_80(im_uarm_n, 0.80)
    im_farm_f = tint_brightness_80(im_farm_n, 0.80)
    im_thigh_f = tint_brightness_80(im_thigh_n, 0.80)
    im_shin_f = tint_brightness_80(im_shin_n, 0.80)

    # Calibrated Angle E parameters (all coordinates in native 1x pixels, facing +X right)
    # 1) Pivots inside each part cell
    piv_torso = (50.0, 34.0)      # Center-mass inside (102, 68)
    piv_head = (16.0, 42.0)       # Severed neck base inside (42, 50)
    piv_uarm = (14.0, 9.0)        # Shoulder ball top inside (30, 50)
    piv_farm = (12.0, 10.0)       # Elbow cap top-left inside (60, 52)
    piv_thigh = (12.0, 10.0)      # Hip ball top inside (34, 50)
    piv_shin = (14.0, 8.0)        # Knee cap top inside (34, 52)

    # 2) Scales (Head reduced to ~0.64x so top sits well below Torso spinal hump!)
    scale_head = 0.64
    scale_torso = 1.00
    scale_uarm_n, scale_farm_n = 0.96, 1.02
    scale_uarm_f, scale_farm_f = 0.88, 0.86
    scale_thigh_n, scale_shin_n = 0.98, 1.00
    scale_thigh_f, scale_shin_f = 0.92, 0.94

    # 3) Canvas & Ground baseline
    cw, ch = 236, 148
    ground_y = 122.0
    torso_cx, torso_cy = 108.0, 74.0  # Calibrated dynamically to lock all ground contacts on exact ground_y
    torso_rot_cw = 3.0                # Slight forward crouch slope matching natural asset arch

    # 4) Socket attachments relative to torso pivot (Polished Pass 2)
    neck_off = (43.5, 8.0)        # +4px forward, +4px lower so skull flows cleanly from dorsal crest!
    sh_near_off = (21.0, 6.5)     # Front-lower shoulder (never covers face/eye!)
    sh_far_off = (30.5, 5.5)      # Shifted forward & slightly higher under chest -> clean open gap under belly!
    hip_near_off = (-31.0, 11.5)  # Lower/steeper hip anchor to seal lower glute contour cleanly
    hip_far_off = (-21.0, 10.0)   # Inner thigh origin under rear hip

    # 5) Limb segment bone vectors & rotations (Polished Pass 2)
    # Near Arm: reaches forward-down to elbow, then forearm extends flat & far forward (+X) onto ground_y
    uarm_n_rot_cw = -60.0
    elb_n_off = rotate_offset(1.0, 27.0 * scale_uarm_n, uarm_n_rot_cw)
    farm_n_rot_cw = -5.0

    # Far Arm: elbow under front chest, forearm clawing slightly back-down beneath ribs (clean 25px belly gap before ShinFoot_Far!)
    uarm_f_rot_cw = -4.0
    elb_f_off = rotate_offset(2.0, 22.0 * scale_uarm_f, uarm_f_rot_cw)
    farm_f_rot_cw = 12.0

    # Near Leg: lower hip anchor + steeper Thigh (+46 deg CW) covers rounded hip bottom, ShinFoot plants solidly at rear (-X)!
    thigh_n_rot_cw = 46.0
    knee_n_off = rotate_offset(7.0, 27.0 * scale_thigh_n, thigh_n_rot_cw)
    shin_n_rot_cw = 28.0           # Steeper shin so clawed foot plants naturally on ground_y instead of lying horizontal!

    # Far Leg: bends forward under rear belly cleanly separated from Far Arm
    thigh_f_rot_cw = -28.0
    knee_f_off = rotate_offset(7.0, 27.0 * scale_thigh_f, thigh_f_rot_cw)
    shin_f_rot_cw = 6.0

    head_rot_cw = 8.0

    # Auto-align `torso_cy` / vertical ground lock using Forearm_Near fist bottom, then snap Shin_Near & Shin_Far feet to exact `ground_y`!
    def build_pose(t_cy: float, shin_n_dy: float = 0.0, shin_f_dy: float = 0.0, debug: bool = False) -> tuple[Image.Image, dict]:
        bg_col = (74, 74, 74, 255)  # Neutral #4a4a4a
        canv = Image.new("RGBA", (cw, ch), bg_col)
        dr = ImageDraw.Draw(canv)

        torso_pos = (torso_cx, t_cy)
        neck_pos = (torso_pos[0] + neck_off[0], torso_pos[1] + neck_off[1])
        sh_n_pos = (torso_pos[0] + sh_near_off[0], torso_pos[1] + sh_near_off[1])
        sh_f_pos = (torso_pos[0] + sh_far_off[0], torso_pos[1] + sh_far_off[1])
        hip_n_pos = (torso_pos[0] + hip_near_off[0], torso_pos[1] + hip_near_off[1])
        hip_f_pos = (torso_pos[0] + hip_far_off[0], torso_pos[1] + hip_far_off[1])

        elb_n_pos = (sh_n_pos[0] + elb_n_off[0], sh_n_pos[1] + elb_n_off[1])
        elb_f_pos = (sh_f_pos[0] + elb_f_off[0], sh_f_pos[1] + elb_f_off[1])
        knee_n_pos = (hip_n_pos[0] + knee_n_off[0], hip_n_pos[1] + knee_n_off[1] + shin_n_dy)
        knee_f_pos = (hip_f_pos[0] + knee_f_off[0], hip_f_pos[1] + knee_f_off[1] + shin_f_dy)

        # Wide dark elliptical shadow stretching under belly and all 4 ground contacts
        dr.ellipse([20, ground_y - 7, 206, ground_y + 9], fill=(32, 32, 34, 175))

        # Strict painter's Z-order for Angle E:
        # Far Arm & Far Leg (80% darkened, behind Torso) -> Torso -> Head (in front of shoulder edge!) -> Near Thigh/Shin -> Near UpperArm/Forearm
        bboxes = {}
        _, bboxes["upper_arm_far"] = transform_and_blit(canv, im_uarm_f, piv_uarm, sh_f_pos, uarm_f_rot_cw, scale_uarm_f)
        _, bboxes["forearm_far"]   = transform_and_blit(canv, im_farm_f, piv_farm, elb_f_pos, farm_f_rot_cw, scale_farm_f)
        _, bboxes["thigh_far"]     = transform_and_blit(canv, im_thigh_f, piv_thigh, hip_f_pos, thigh_f_rot_cw, scale_thigh_f)
        _, bboxes["shin_far"]      = transform_and_blit(canv, im_shin_f, piv_shin, knee_f_pos, shin_f_rot_cw, scale_shin_f)

        _, bboxes["torso"]         = transform_and_blit(canv, im_torso, piv_torso, torso_pos, torso_rot_cw, scale_torso)
        _, bboxes["head"]          = transform_and_blit(canv, im_head, piv_head, neck_pos, head_rot_cw, scale_head)

        _, bboxes["thigh_near"]    = transform_and_blit(canv, im_thigh_n, piv_thigh, hip_n_pos, thigh_n_rot_cw, scale_thigh_n)
        _, bboxes["shin_near"]     = transform_and_blit(canv, im_shin_n, piv_shin, knee_n_pos, shin_n_rot_cw, scale_shin_n)
        _, bboxes["upper_arm_near"] = transform_and_blit(canv, im_uarm_n, piv_uarm, sh_n_pos, uarm_n_rot_cw, scale_uarm_n)
        _, bboxes["forearm_near"]  = transform_and_blit(canv, im_farm_n, piv_farm, elb_n_pos, farm_n_rot_cw, scale_farm_n)

        all_boxes = [b for b in bboxes.values() if b[2] > b[0]]
        ux0 = min(b[0] for b in all_boxes)
        uy0 = min(b[1] for b in all_boxes)
        ux1 = max(b[2] for b in all_boxes)
        uy1 = max(b[3] for b in all_boxes)
        total_w = ux1 - ux0 + 1
        total_h = int(round(ground_y - uy0))

        if debug:
            dr = ImageDraw.Draw(canv)
            dr.line([(8, ground_y), (cw - 8, ground_y)], fill=(90, 235, 130, 230), width=1)
            dr.rectangle([ux0, uy0, ux1, uy1], outline=(240, 210, 90, 140), width=1)
            # Bones + Joint dots
            bones = [
                (sh_n_pos, elb_n_pos, (255, 110, 110, 255)),
                (sh_f_pos, elb_f_pos, (165, 85, 85, 220)),
                (hip_n_pos, knee_n_pos, (110, 200, 255, 255)),
                (hip_f_pos, knee_f_pos, (80, 140, 185, 220)),
            ]
            for p0, p1, col in bones:
                dr.line([p0, p1], fill=col, width=1)
            joints = [
                ("Neck", neck_pos, (255, 230, 80, 255)),
                ("ShN", sh_n_pos, (255, 90, 90, 255)),
                ("ElbN", elb_n_pos, (255, 145, 75, 255)),
                ("HipN", hip_n_pos, (85, 215, 255, 255)),
                ("KneeN", knee_n_pos, (145, 240, 255, 255)),
                ("ShF", sh_f_pos, (180, 90, 90, 220)),
                ("KneeF", knee_f_pos, (95, 165, 210, 220)),
            ]
            for _lbl, jp, col in joints:
                jx, jy = jp
                dr.ellipse([jx - 2, jy - 2, jx + 2, jy + 2], fill=col, outline=(10, 10, 12, 255))

        return canv, {
            "bboxes": bboxes,
            "total_w": total_w,
            "total_h": total_h,
            "wh_ratio": round(total_w / max(1.0, float(total_h)), 3),
            "head_top_y": bboxes["head"][1],
            "torso_top_y": bboxes["torso"][1],
            "forearm_near_y1": bboxes["forearm_near"][3],
            "shin_near_y1": bboxes["shin_near"][3],
            "shin_far_y1": bboxes["shin_far"][3],
            "sockets": {
                "torso": [torso_pos[0], t_cy],
                "neck": [neck_pos[0], neck_pos[1]],
                "shoulder_near": [sh_n_pos[0], sh_n_pos[1]],
                "elbow_near": [elb_n_pos[0], elb_n_pos[1]],
                "shoulder_far": [sh_f_pos[0], sh_f_pos[1]],
                "elbow_far": [elb_f_pos[0], elb_f_pos[1]],
                "hip_near": [hip_n_pos[0], hip_n_pos[1]],
                "knee_near": [knee_n_pos[0], knee_n_pos[1]],
                "hip_far": [hip_f_pos[0], hip_f_pos[1]],
                "knee_far": [knee_f_pos[0], knee_f_pos[1]],
            },
        }

    # Iteratively lock Forearm_Near fist + Shin_Near + Shin_Far onto ground_y, and tuck Forearm_Far slightly higher (~6-8px above ground_y) under ribcage!
    for _pass in range(4):
        _, pr0 = build_pose(torso_cy, 0.0, 0.0, False)
        torso_cy += ground_y - float(pr0["forearm_near_y1"])

    for _it in range(16):
        _, pr = build_pose(torso_cy, 0.0, 0.0, False)
        en = ground_y - float(pr["shin_near_y1"])
        ef = ground_y - float(pr["shin_far_y1"])
        eff = (ground_y - 10.0) - float(pr["bboxes"]["forearm_far"][3])
        if abs(en) <= 0.5 and abs(ef) <= 0.5 and abs(eff) <= 1.5:
            break
        thigh_n_rot_cw -= en * 1.1
        thigh_f_rot_cw += ef * 1.4
        farm_f_rot_cw += eff * 1.1
        knee_n_off = rotate_offset(7.0, 27.0 * scale_thigh_n, thigh_n_rot_cw)
        knee_f_off = rotate_offset(7.0, 27.0 * scale_thigh_f, thigh_f_rot_cw)

    clean_im, metrics = build_pose(torso_cy, 0.0, 0.0, debug=False)
    debug_im, _ = build_pose(torso_cy, 0.0, 0.0, debug=True)

    print(f"[CALIB E] torso_cy={torso_cy:.1f} ground_y={ground_y:.1f}")
    print(f"[CALIB E] W={metrics['total_w']}px H={metrics['total_h']}px (W/H={metrics['wh_ratio']:.2f}x)")
    print(f"[CALIB E] head_top_y={metrics['head_top_y']} vs torso_top_y={metrics['torso_top_y']} (head below peak: {metrics['head_top_y'] > metrics['torso_top_y']})")
    print(f"[CALIB E] contacts y1 -> forearm_near={metrics['forearm_near_y1']}, shin_far={metrics['shin_far_y1']}, shin_near={metrics['shin_near_y1']}")

    # Assemble 3-panel calibration sheet (zoom 3x Nearest on #4a4a4a)
    zoom = 3
    pw, ph = cw * zoom, ch * zoom
    # Panel 1: Check if ref_pose.jpg exists; else clean note panel
    ref_candidates = list(DRAFT_DIR.glob("*ref_pose*")) + list((ROOT / "assets" / "reference").glob("*ref_pose*"))
    panel_w = pw
    panel_h = ph + 34
    out_canvas = Image.new("RGBA", (panel_w * 3 + 24, panel_h + 16), (56, 56, 58, 255))
    dr = ImageDraw.Draw(out_canvas)

    # Panel 1
    p1_x = 8
    dr.rectangle([p1_x, 32, p1_x + panel_w - 1, 32 + ph - 1], fill=(74, 74, 74, 255), outline=(96, 96, 102, 255))
    if ref_candidates:
        ref_im = Image.open(ref_candidates[0]).convert("RGBA").transpose(Image.Transpose.FLIP_LEFT_RIGHT)
        ref_im.thumbnail((panel_w - 16, ph - 16), Image.Resampling.NEAREST)
        out_canvas.alpha_composite(ref_im, (p1_x + (panel_w - ref_im.width) // 2, 32 + (ph - ref_im.height) // 2))
        dr.text((p1_x + 8, 10), "1. REFERENSI (Flipped Right)", fill=(235, 225, 165, 255))
    else:
        dr.text((p1_x + 8, 10), "1. REFERENSI (ref_pose.jpg tidak ada di repo)", fill=(205, 195, 165, 255))
        dr.text((p1_x + 34, 32 + ph // 2 - 12), "File ref_pose.jpg tidak ditemukan lokal;\nPanel 2 & 3 mengikuti spek proporsi E.", fill=(185, 185, 190, 255))

    # Panel 2: Clean Angle E Assembly
    p2_x = p1_x + panel_w + 4
    z_clean = clean_im.resize((pw, ph), Image.Resampling.NEAREST)
    out_canvas.alpha_composite(z_clean, (p2_x, 32))
    dr.rectangle([p2_x, 32, p2_x + pw - 1, 32 + ph - 1], outline=(96, 96, 102, 255))
    dr.text((p2_x + 8, 10), f"2. RAKITAN SUDUT E CLEAN (3x) | W={metrics['total_w']} H={metrics['total_h']} ({metrics['wh_ratio']:.2f}x)", fill=(165, 235, 175, 255))

    # Panel 3: Debug Joints + Floor Line + Ratio
    p3_x = p2_x + panel_w + 4
    z_dbg = debug_im.resize((pw, ph), Image.Resampling.NEAREST)
    out_canvas.alpha_composite(z_dbg, (p3_x, 32))
    dr.rectangle([p3_x, 32, p3_x + pw - 1, 32 + ph - 1], outline=(96, 96, 102, 255))
    dr.text((p3_x + 8, 10), "3. DEBUG SENDI & LANTAI (Neck/Sh/Elb/Hip/Knee)", fill=(155, 210, 255, 255))

    out_png = PREVIEW_DIR / "spine_brute_e_calibration.png"
    out_canvas.save(out_png)
    print(f"[PNG] Saved {out_png}")

    # Save rig_e_calibration.json
    calib_json = {
        "angle": "E",
        "dir_index": COL_E,
        "facing": "+X_right",
        "ground_y": ground_y,
        "dimensions": {
            "total_w_px": metrics["total_w"],
            "total_h_px": metrics["total_h"],
            "wh_ratio": metrics["wh_ratio"],
            "head_top_y": metrics["head_top_y"],
            "torso_top_y": metrics["torso_top_y"],
        },
        "ground_contacts_y1": {
            "forearm_near": metrics["forearm_near_y1"],
            "shin_far": metrics["shin_far_y1"],
            "shin_near": metrics["shin_near_y1"],
        },
        "scales": {
            "torso": scale_torso, "head": scale_head,
            "upper_arm_near": scale_uarm_n, "forearm_near": scale_farm_n,
            "upper_arm_far": scale_uarm_f, "forearm_far": scale_farm_f,
            "thigh_near": scale_thigh_n, "shin_near": scale_shin_n,
            "thigh_far": scale_thigh_f, "shin_far": scale_shin_f,
        },
        "pivots_px": {
            "torso": list(piv_torso), "head": list(piv_head),
            "upper_arm": list(piv_uarm), "forearm": list(piv_farm),
            "thigh": list(piv_thigh), "shin_foot": list(piv_shin),
        },
        "offsets_from_torso_px": {
            "neck": list(neck_off),
            "shoulder_near": list(sh_near_off),
            "shoulder_far": list(sh_far_off),
            "hip_near": list(hip_near_off),
            "hip_far": list(hip_far_off),
        },
        "rotations_cw_deg": {
            "torso": torso_rot_cw, "head": head_rot_cw,
            "upper_arm_near": round(uarm_n_rot_cw, 2), "forearm_near": round(farm_n_rot_cw, 2),
            "upper_arm_far": round(uarm_f_rot_cw, 2), "forearm_far": round(farm_f_rot_cw, 2),
            "thigh_near": round(thigh_n_rot_cw, 2), "shin_near": round(shin_n_rot_cw, 2),
            "thigh_far": round(thigh_f_rot_cw, 2), "shin_far": round(shin_f_rot_cw, 2),
        },
        "depth_order": [
            "upper_arm_far", "forearm_far", "thigh_far", "shin_far",
            "torso", "head", "thigh_near", "shin_near", "upper_arm_near", "forearm_near"
        ],
    }
    out_json = PREVIEW_DIR / "rig_e_calibration.json"
    out_json.write_text(json.dumps(calib_json, indent=2), encoding="utf-8")
    print(f"[JSON] Saved {out_json}")


if __name__ == "__main__":
    main()
