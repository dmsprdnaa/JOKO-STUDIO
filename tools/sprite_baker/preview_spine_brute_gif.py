#!/usr/bin/env python3
"""
Stage 2 Isolated 16-DIR Preview & Choreography Generator for SpineBrute.
Reads existing 6 baked sheets from parts_16dir/ WITHOUT re-baking and strictly
touches ZERO main game files.

Outputs to res://assets/sprites/enemies/spine_brute/preview/:
  - spine_brute_16dir_turntable.gif (all 16 dirs in calibrated quadruped IDLE, 3x Nearest, ~6 FPS)
  - spine_brute_action_preview.gif (IDLE -> BOUNDING_GALLOP -> OVERHEAD_GROUND_SLAM -> LEAPING_POUNCE_SLAM on E & SE)
  - spine_brute_vs_player_scale.png (Player16 vs SpineBrute IDLE vs OVERHEAD_GROUND_SLAM on E)
  - rig_sockets_16dir.json (3D sockets, limb offsets, scales, and keyframes)
"""

import argparse
import json
import math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[2]
SB_ROOT = ROOT / "assets" / "sprites" / "enemies" / "spine_brute"
PARTS_DIR = SB_ROOT / "parts_16dir"
PREVIEW_DIR = SB_ROOT / "preview"
PLAYER_PARTS_DIR = ROOT / "assets" / "sprites" / "player" / "parts_16dir"

COL_LABELS_9 = ["S", "SSE", "SE", "ESE", "E", "ENE", "NE", "NNE", "N"]
DIRS_16 = [
    ("S",   0, False), ("SSE", 1, False), ("SE",  2, False), ("ESE", 3, False),
    ("E",   4, False), ("ENE", 5, False), ("NE",  6, False), ("NNE", 7, False),
    ("N",   8, False), ("NNW", 7, True),  ("NW",  6, True),  ("WNW", 5, True),
    ("W",   4, True),  ("WSW", 3, True),  ("SW",  2, True),  ("SSW", 1, True),
]


def load_6_parts_no_rebake() -> tuple[dict[str, list[Image.Image]], dict[str, list[Image.Image]], dict]:
    """Load existing baked 9-angle sheets directly from parts_16dir/ and build 80% brightness Far copies."""
    near_imgs: dict[str, list[Image.Image]] = {}
    far_imgs: dict[str, list[Image.Image]] = {}
    meta_parts: dict = {}

    for part in ["head", "torso", "upper_arm", "forearm", "thigh", "shin_foot"]:
        im = Image.open(PARTS_DIR / f"{part}_9_sheet.png").convert("RGBA")
        cw = im.width // 9
        ch = im.height
        near_imgs[part] = []
        cols_meta = []
        make_far = part in ("upper_arm", "forearm", "thigh", "shin_foot")
        if make_far:
            far_imgs[part] = []

        for ci in range(9):
            cell = im.crop((ci * cw, 0, (ci + 1) * cw, ch))
            near_imgs[part].append(cell)
            arr = np.array(cell)
            ys, xs = np.where(arr[:, :, 3] > 0)
            bbox = [int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())] if len(xs) else [0, 0, 0, 0]
            cols_meta.append({"label": COL_LABELS_9[ci], "cell_w": cw, "cell_h": ch, "bbox": bbox})
            if make_far:
                f_arr = arr.copy()
                op = f_arr[:, :, 3] > 0
                if np.any(op):
                    rgb = f_arr[op, :3].astype(np.float32)
                    ink = np.mean(rgb, axis=1) <= 26.0
                    dark = np.clip(np.round(rgb * 0.80), 10, 255).astype(np.uint8)
                    dark[ink] = f_arr[op, :3][ink]
                    f_arr[op, :3] = dark
                far_imgs[part].append(Image.fromarray(f_arr, mode="RGBA"))
        meta_parts[part] = {"cell_w": cw, "cell_h": ch, "cols": cols_meta}

    return near_imgs, far_imgs, meta_parts


def get_part_geometry(part: str, row_9: int, flip: bool, meta_parts: dict) -> tuple[tuple[float, float], float, float]:
    """
    Return `(pivot_xy, natural_rest_cw_deg, bone_len_px)` for each column 0..8 measured directly
    from the baked sprite bounds so all limbs align with zero floating across 16 angles!
    """
    col = meta_parts[part]["cols"][row_9]
    cw, ch = col["cell_w"], col["cell_h"]
    bx0, by0, bx1, by1 = col["bbox"]
    cx = (bx0 + bx1) * 0.5
    cy = (by0 + by1) * 0.5

    if part == "torso":
        px, py = cx, cy
        rest_deg, blen = 0.0, 50.0
    elif part == "head":
        bias_x = [0.0, -2.0, -3.5, -4.5, -5.0, -4.0, -3.0, -1.5, 0.0][row_9]
        px, py = cx + bias_x, float(by1 - 6)
        rest_deg, blen = 0.0, 28.0
    elif part == "upper_arm":
        # Pivot at upper shoulder ball end (~6-7px into rounded Torso shoulder cap so overhead rotation stays locked)
        px, py = cx, float(by0 + 6.5)
        ex, ey = cx, float(by1 - 4)
        rest_deg = math.degrees(math.atan2(-(ex - px), ey - py))
        blen = math.hypot(ex - px, ey - py)
    elif part == "forearm":
        if row_9 == 0 or row_9 == 8:
            px, py = cx, float(by0 + 7) + 4.5
            fx, fy = cx, float(by1 - 3)
        else:
            px, py = float(bx0 + 10), float(by0 + 9) + 4.5
            fx, fy = float(bx1 - 10), float(by1 - 4)
        rest_deg = math.degrees(math.atan2(-(fx - px), fy - py))
        blen = math.hypot(fx - px, fy - py)
    elif part == "thigh":
        # Pivot centered at the upper hip joint (~6.5px below top rim -> 5-8px overlap inside Torso hip socket)
        if row_9 == 0 or row_9 == 8:
            px, py = cx, float(by0 + 6.5)
            kx, ky = cx, float(by1 - 5)
        else:
            side_col_w = math.sin(math.radians(row_9 * 22.5))
            px = lerp(cx, float(bx0 + 10.5), side_col_w)
            py = float(by0 + 6.5)
            kx, ky = float(bx1 - 7), float(by1 - 5)
        rest_deg = math.degrees(math.atan2(-(kx - px), ky - py))
        blen = math.hypot(kx - px, ky - py)
    else:  # shin_foot
        if row_9 == 0 or row_9 == 8:
            px, py = cx, float(by0 + 7) + 4.5
            fx, fy = cx, float(by1 - 3)
        else:
            px, py = float(bx0 + 12), float(by0 + 7) + 4.5
            fx, fy = float(bx0 + 15), float(by1 - 2)
        rest_deg = math.degrees(math.atan2(-(fx - px), fy - py))
        blen = math.hypot(fx - px, fy - py)

    if flip:
        px = (cw - 1) - px
        rest_deg = -rest_deg
    return (px, py), rest_deg, blen


def solve_2bone_sagittal_3d(
    root_3d: tuple[float, float, float],
    target_3d: tuple[float, float, float],
    l1: float,
    l2: float,
    bend_fwd_sign: float,
    lat_mid_offset: float = 0.0,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    rx, ry, rz = root_3d
    tx, ty, tz = target_3d
    vx, vy = tx - rx, ty - ry
    eff_d = math.hypot(vx, vy)
    max_d = max(6.0, l1 + l2 - 0.5)
    min_d = abs(l1 - l2) + 2.0
    if eff_d < 0.001:
        vx, vy, eff_d = 0.0, -min_d, min_d
    elif eff_d > max_d:
        sc = max_d / eff_d
        vx *= sc; vy *= sc; eff_d = max_d
        tx, ty = rx + vx, ry + vy
    elif eff_d < min_d:
        sc = min_d / eff_d
        vx *= sc; vy *= sc; eff_d = min_d
        tx, ty = rx + vx, ry + vy

    cos_a = max(-1.0, min(1.0, (l1 * l1 + eff_d * eff_d - l2 * l2) / (2.0 * l1 * eff_d)))
    ang_a = math.acos(cos_a)
    base_ang = math.atan2(vy, vx)
    c1 = (rx + l1 * math.cos(base_ang + ang_a), ry + l1 * math.sin(base_ang + ang_a))
    c2 = (rx + l1 * math.cos(base_ang - ang_a), ry + l1 * math.sin(base_ang - ang_a))
    mid_x = (rx + tx) * 0.5
    if bend_fwd_sign >= 0.0:
        jx, jy = c1 if (c1[0] - mid_x) >= (c2[0] - mid_x) else c2
    else:
        jx, jy = c1 if (c1[0] - mid_x) <= (c2[0] - mid_x) else c2
    return (jx, jy, (rz + tz) * 0.5 + lat_mid_offset), (tx, ty, tz)


def fk_arm_3d(
    sh_3d: tuple[float, float, float],
    uarm_cw_deg: float,
    farm_cw_deg: float,
    l1: float,
    l2: float,
    elb_z: float,
    hand_z: float,
) -> tuple[tuple[float, float, float], tuple[float, float, float]]:
    """
    Forward Kinematics in 3D sagittal plane (x_fwd, y_up, z_lat).
    Angle convention: 0 deg = hanging straight down (0, -1); -90 deg = forward (+1, 0);
    -145 deg = raised high forward-up (+0.57, +0.82).
    """
    ur = math.radians(uarm_cw_deg)
    fr = math.radians(farm_cw_deg)
    elb = (
        sh_3d[0] - l1 * math.sin(ur),
        sh_3d[1] - l1 * math.cos(ur),
        elb_z,
    )
    hand = (
        elb[0] - l2 * math.sin(fr),
        elb[1] - l2 * math.cos(fr),
        hand_z,
    )
    return elb, hand


def smooth_step(u: float) -> float:
    u = max(0.0, min(1.0, u))
    return u * u * (3.0 - 2.0 * u)


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def lerp3(a: tuple[float, float, float], b: tuple[float, float, float], t: float) -> tuple[float, float, float]:
    return (lerp(a[0], b[0], t), lerp(a[1], b[1], t), lerp(a[2], b[2], t))


def smoothstep_range(e0: float, e1: float, x: float) -> float:
    t = max(0.0, min(1.0, (x - e0) / max(1e-6, e1 - e0)))
    return t * t * (3.0 - 2.0 * t)


def tint_rgba(im: Image.Image, factor: float) -> Image.Image:
    if factor >= 0.99:
        return im
    arr = np.array(im).copy()
    op = arr[:, :, 3] > 0
    if np.any(op):
        rgb = arr[op, :3].astype(np.float32)
        ink = np.mean(rgb, axis=1) <= 24.0
        dark = np.clip(np.round(rgb * factor), 8, 255).astype(np.uint8)
        dark[ink] = arr[op, :3][ink]
        arr[op, :3] = dark
    return Image.fromarray(arr, mode="RGBA")


def project_3d(
    pt: tuple[float, float, float],
    dir_idx: int,
    origin_sx: float,
    floor_sy: float,
) -> tuple[float, float, float]:
    """
    3D creature coordinates (x_fwd, y_up, z_lat) -> (screen_x, screen_y, z_depth).
    Symmetrical at S (0) and N (180); matches E (+X) side calibration seamlessly.
    """
    yaw = math.radians(dir_idx * 22.5)
    x_f, y_u, z_l = pt
    sx = origin_sx + x_f * math.sin(yaw) - z_l * math.cos(yaw)
    z_depth = -x_f * math.cos(yaw) - z_l * math.sin(yaw)
    sy = floor_sy - y_u - z_depth * 0.16
    return (sx, sy, z_depth)


def blit_part(
    canvas: Image.Image,
    im: Image.Image,
    pivot_xy: tuple[float, float],
    dest_xy: tuple[float, float],
    angle_cw_deg: float,
    flip: bool,
    scale_x: float = 1.0,
    scale_y: float = 1.0,
    tint_factor: float = 1.0,
) -> tuple[int, int, int, int]:
    src = im.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if flip else im
    src = tint_rgba(src, tint_factor)
    w, h = src.size
    px, py = pivot_xy
    if abs(scale_x - 1.0) > 0.02 or abs(scale_y - 1.0) > 0.02:
        nw = max(4, int(round(w * scale_x)))
        nh = max(4, int(round(h * scale_y)))
        px *= nw / float(w)
        py *= nh / float(h)
        src = src.resize((nw, nh), Image.Resampling.NEAREST)
        w, h = nw, nh

    rad = max(w, h) + 12
    sq = Image.new("RGBA", (rad * 2, rad * 2), (0, 0, 0, 0))
    sq.paste(src, (int(round(rad - px)), int(round(rad - py))))
    rot = sq.rotate(-angle_cw_deg, resample=Image.Resampling.NEAREST, expand=False) if abs(angle_cw_deg) > 0.2 else sq
    dx = int(round(dest_xy[0] - rad))
    dy = int(round(dest_xy[1] - rad))

    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    layer.alpha_composite(rot, (dx, dy))
    canvas.alpha_composite(layer)
    arr = np.array(layer)
    ys, xs = np.where(arr[:, :, 3] > 0)
    return (int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())) if len(xs) else (0, 0, 0, 0)


def render_brute_16dir(
    canvas_w: int,
    canvas_h: int,
    floor_sy: float,
    origin_sx: float,
    dir_idx: int,
    state_name: str,
    phase: float,
    near_imgs: dict[str, list[Image.Image]],
    far_imgs: dict[str, list[Image.Image]],
    meta_parts: dict,
    bg_color: tuple[int, int, int, int] = (34, 36, 40, 255),
) -> tuple[Image.Image, dict]:
    lbl, row_9, flip = DIRS_16[dir_idx]
    yaw = math.radians(dir_idx * 22.5)
    side_w = abs(math.sin(yaw))
    fwd_w = math.cos(yaw)  # +1 at S, 0 at E/W, -1 at N

    # Camera-relative front/back vs lateral weights (keeps S/N wide & E/W narrow, zero snapping)
    front_back_w = 1.0 - smoothstep_range(0.0, 0.82, side_w)
    oblique_w = 1.0 - side_w * side_w  # 1.0 at S/N, 0.85 at SSE/NNW, 0.50 at SE/NE, 0.15 at ESE/ENE, 0.0 at E/W
    front_view_w = max(0.0, fwd_w) * (1.0 - smoothstep_range(0.12, 0.76, side_w))

    L_UARM = 30.0
    L_FARM = 44.0
    L_THIGH = 31.0
    L_SHIN = 35.0

    sh_lat = lerp(17.0, 25.0, front_back_w)
    if state_name in ("OVERHEAD_GROUND_SLAM", "LEAPING_POUNCE_SLAM"):
        sh_lat = lerp(sh_lat, 23.0, front_back_w)
    hip_lat = lerp(14.5, 11.0, oblique_w)
    hand_lat = lerp(22.0, 35.0, front_back_w)
    foot_lat = lerp(18.5, 11.5, oblique_w)
    elbow_flare = 6.5 * front_back_w
    ene_paw_drop = -2.0 if row_9 in (5, 6) else 0.0
    foot_persp_lift = 6.5 * oblique_w * max(0.0, fwd_w)

    body_cx = 0.0
    body_cy = 52.0
    torso_pitch_deg = -3.0
    head_pitch_deg = -8.0
    torso_sx, torso_sy = 1.0, 1.0

    sym_sn_w = smoothstep_range(0.55, 1.0, oblique_w)
    hand_r_3d = (48.0 + 24.0 * side_w, lerp(2.5, 2.75, sym_sn_w) + ene_paw_drop,  hand_lat)
    hand_l_3d = (48.0 - 20.0 * side_w, lerp(3.0, 2.75, sym_sn_w) + 7.0 * side_w + ene_paw_drop, -hand_lat)
    # Foreshorten hind feet smoothly on SE/SSE/S so knees/feet bend down naturally without flaring outside silhouette
    foot_near_x = lerp(lerp(-70.0, -24.0, oblique_w), -24.0, sym_sn_w)
    foot_far_x = lerp(lerp(-22.0, -24.0, oblique_w), -24.0, sym_sn_w)
    foot_near_y = 4.5 + foot_persp_lift
    foot_far_y = 4.0 + foot_persp_lift
    if fwd_w >= 0.0:
        foot_near_y = lerp(foot_near_y, 7.0, sym_sn_w)
        foot_far_y = lerp(foot_far_y, 7.0, sym_sn_w)
    else:
        foot_near_x = lerp(lerp(-70.0, -40.0, oblique_w), -40.0, sym_sn_w)
        foot_far_x = lerp(lerp(-22.0, -40.0, oblique_w), -40.0, sym_sn_w)
        foot_near_y = lerp(4.5 + foot_persp_lift, 4.2, sym_sn_w)
        foot_far_y = lerp(4.0 + foot_persp_lift, 4.2, sym_sn_w)
    foot_r_3d = (foot_near_x, foot_near_y, +foot_lat)
    foot_l_3d = (foot_far_x,  foot_far_y, -foot_lat)

    if math.sin(yaw) < -0.05:  # West mirrors (L is Near, R is Far)
        hand_r_3d, hand_l_3d = (hand_l_3d[0], hand_l_3d[1], -hand_l_3d[2]), (hand_r_3d[0], hand_r_3d[1], -hand_r_3d[2])
        foot_r_3d, foot_l_3d = (foot_l_3d[0], foot_l_3d[1], -foot_l_3d[2]), (foot_r_3d[0], foot_r_3d[1], -foot_r_3d[2])

    shadow_scale_x = 1.0
    shadow_scale_y = 1.0
    dust_ring = 0.0
    gallop_dust = 0.0
    heavy_dust = False
    use_fk_arms = False
    exact_arm_bone = False
    fk_uarm_r, fk_farm_r = -40.0, -76.0
    fk_uarm_l, fk_farm_l = -34.0, -68.0
    fk_elb_z_r, fk_hand_z_r = hand_lat, hand_lat
    fk_elb_z_l, fk_hand_z_l = -hand_lat, -hand_lat

    if state_name == "IDLE":
        b = math.sin(phase * math.tau)
        body_cy = 52.0 + b * 2.2
        torso_pitch_deg = -3.0 + b * 2.4
        head_pitch_deg = -8.0 + math.sin(phase * math.tau - 0.35) * 4.0
        torso_sx = 1.0 + b * 0.02
        torso_sy = 1.0 + b * 0.028

    elif state_name == "BOUNDING_GALLOP":
        exact_arm_bone = True
        kfs = [
            (0.00, -10.0, 46.0, -5.0,  -8.0, (44.0,  4.0, hand_lat), (40.0,  4.0, -hand_lat), (-42.0, 4.0 + foot_persp_lift, foot_lat), (-36.0, 4.0 + foot_persp_lift, -foot_lat), 1.04, 1.00, 0.96),
            (0.28,   4.0, 72.0, 16.0,   6.0, (32.0, 26.0, hand_lat), (28.0, 24.0, -hand_lat), (-78.0, 18.0 + foot_persp_lift * 0.5, foot_lat), (-74.0, 20.0 + foot_persp_lift * 0.5, -foot_lat), 0.78, 0.84, 1.02),
            (0.58,  14.0, 88.0, -8.0, -10.0, (78.0, 18.0, hand_lat), (72.0, 16.0, -hand_lat), (-72.0, 30.0 + foot_persp_lift * 0.3, foot_lat), (-68.0, 32.0 + foot_persp_lift * 0.3, -foot_lat), 0.56, 0.60, 1.04),
            (0.82,  10.0, 46.0, -12.0, -9.0, (68.0,  3.0, hand_lat), (62.0,  3.0, -hand_lat), (-26.0, 6.0 + foot_persp_lift, foot_lat), (-22.0, 6.0 + foot_persp_lift, -foot_lat), 0.96, 0.96, 0.95),
        ]
        t = phase % 1.0
        idx_a = 3
        u = 0.0
        for ki in range(len(kfs)):
            nxt = kfs[(ki + 1) % len(kfs)]
            p0 = kfs[ki][0]
            p1 = nxt[0] if nxt[0] > p0 else 1.0
            if p0 <= t < p1:
                idx_a = ki
                u = smooth_step((t - p0) / max(1e-5, p1 - p0))
                break
        a = kfs[idx_a]
        b_kf = kfs[(idx_a + 1) % len(kfs)]
        body_cx = lerp(a[1], b_kf[1], u)
        body_cy = lerp(a[2], b_kf[2], u)
        torso_pitch_deg = lerp(a[3], b_kf[3], u)
        head_pitch_deg = lerp(a[4], b_kf[4], u)
        hand_r_3d = lerp3(a[5], b_kf[5], u)
        hand_l_3d = lerp3(a[6], b_kf[6], u)
        foot_r_3d = lerp3(a[7], b_kf[7], u)
        foot_l_3d = lerp3(a[8], b_kf[8], u)
        shadow_scale_x = lerp(a[9], b_kf[9], u)
        shadow_scale_y = lerp(a[10], b_kf[10], u)
        torso_sx = lerp(a[11], b_kf[11], u)
        if 0.72 <= t <= 0.96:
            gallop_dust = (t - 0.72) / 0.24

    elif state_name == "OVERHEAD_GROUND_SLAM":
        use_fk_arms = True
        exact_arm_bone = True
        t = phase % 1.0
        rear_arm_lat = lerp(24.0, 32.0, front_back_w)
        rear_hand_lat = lerp(22.0, 23.0, front_back_w)
        slam_hand_lat = lerp(21.0, 31.0, front_back_w)
        if t < 0.46:
            e = smooth_step(t / 0.34)
            torso_pitch_deg = lerp(-3.0, 56.0, e)
            body_cx = lerp(0.0, -16.0, e)
            body_cy = lerp(52.0, 68.0, e) + 22.0 * e * front_back_w
            torso_sy = 1.0 + 0.16 * e * front_back_w
            head_pitch_deg = lerp(-8.0, 10.0, e)
            foot_r_3d = lerp3((-70.0 * side_w - 46.0 * (1.0 - side_w), 4.5 + foot_persp_lift, foot_lat), (-46.0, 4.5 + foot_persp_lift * 0.5, foot_lat + 2.0), e)
            foot_l_3d = lerp3((-22.0 * side_w - 46.0 * (1.0 - side_w), 4.0 + foot_persp_lift, -foot_lat), (10.0 * side_w - 38.0 * (1.0 - side_w), 4.0 + foot_persp_lift * 0.5, -foot_lat - 2.0), e)
            fk_uarm_r = lerp(-40.0, -142.0, e); fk_farm_r = lerp(-76.0, -120.0, e)
            fk_uarm_l = lerp(-34.0, lerp(-138.0, -142.0, front_back_w), e); fk_farm_l = lerp(-68.0, lerp(-116.0, -120.0, front_back_w), e)
            fk_elb_z_r, fk_hand_z_r = lerp(hand_lat, rear_arm_lat, e), lerp(hand_lat, rear_hand_lat, e)
            fk_elb_z_l, fk_hand_z_l = lerp(-hand_lat, -rear_arm_lat, e), lerp(-hand_lat, -rear_hand_lat, e)
            shadow_scale_x = 1.0 - e * 0.25
        elif t < 0.70:
            s = (t - 0.46) / 0.24
            sw = s * s * (0.4 + 0.6 * s)
            torso_pitch_deg = lerp(56.0, -7.0, sw)
            body_cx = lerp(-16.0, 14.0, sw)
            body_cy = lerp(68.0 + 22.0 * front_back_w, 39.0, sw)
            torso_sy = lerp(1.0 + 0.16 * front_back_w, 0.94, sw)
            head_pitch_deg = lerp(10.0, -14.0, sw)
            foot_r_3d = lerp3((-46.0, 4.5 + foot_persp_lift * 0.5, foot_lat + 2.0), (-64.0, 4.5 + foot_persp_lift, foot_lat), sw)
            foot_l_3d = lerp3((10.0 * side_w - 38.0 * (1.0 - side_w), 4.0 + foot_persp_lift * 0.5, -foot_lat - 2.0), (-26.0, 4.0 + foot_persp_lift, -foot_lat), sw)
            fk_uarm_r = lerp(-142.0, -48.0, sw); fk_farm_r = lerp(-120.0, -82.0, sw)
            fk_uarm_l = lerp(lerp(-138.0, -142.0, front_back_w), lerp(-54.0, -48.0, front_back_w), sw)
            fk_farm_l = lerp(lerp(-116.0, -120.0, front_back_w), lerp(-80.0, -82.0, front_back_w), sw)
            fk_elb_z_r, fk_hand_z_r = lerp(rear_arm_lat, slam_hand_lat, sw), lerp(rear_hand_lat, slam_hand_lat, sw)
            fk_elb_z_l, fk_hand_z_l = lerp(-rear_arm_lat, -slam_hand_lat, sw), lerp(-rear_hand_lat, -slam_hand_lat, sw)
            shadow_scale_x = lerp(0.75, 1.25, sw)
            if s > 0.85:
                dust_ring = (s - 0.85) / 0.15 * 0.35
        else:
            r = smooth_step((t - 0.70) / 0.30)
            dust_ring = 0.40 + r * 0.60 if r < 0.65 else 0.0
            torso_pitch_deg = lerp(-7.0, -3.0, r)
            body_cx = lerp(14.0, 0.0, r)
            body_cy = lerp(39.0, 52.0, r)
            head_pitch_deg = lerp(-14.0, -8.0, r)
            foot_r_3d = lerp3((-64.0, 4.5 + foot_persp_lift, foot_lat), (-48.0 - 22.0 * side_w, 4.5 + foot_persp_lift, foot_lat), r)
            foot_l_3d = lerp3((-26.0, 4.0 + foot_persp_lift, -foot_lat), (-48.0 + 26.0 * side_w, 4.0 + foot_persp_lift, -foot_lat), r)
            fk_uarm_r = lerp(-48.0, -40.0, r); fk_farm_r = lerp(-82.0, -76.0, r)
            fk_uarm_l = lerp(-54.0, -34.0, r); fk_farm_l = lerp(-80.0, -68.0, r)
            fk_elb_z_r, fk_hand_z_r = lerp(slam_hand_lat, hand_lat, r), lerp(slam_hand_lat, hand_lat, r)
            fk_elb_z_l, fk_hand_z_l = lerp(-slam_hand_lat, -hand_lat, r), lerp(-slam_hand_lat, -hand_lat, r)
            shadow_scale_x = lerp(1.25, 1.0, r)

    elif state_name == "LEAPING_POUNCE_SLAM":
        use_fk_arms = True
        exact_arm_bone = True
        t = phase % 1.0
        rear_arm_lat = lerp(24.0, 32.0, front_back_w)
        rear_hand_lat = lerp(22.0, 23.0, front_back_w)
        slam_hand_lat = lerp(21.0, 31.0, front_back_w)
        if t < 0.18:
            u = smooth_step(t / 0.18)
            body_cy = lerp(52.0, 38.0, u)
            torso_pitch_deg = lerp(-3.0, -10.0, u)
            head_pitch_deg = lerp(-8.0, -12.0, u)
            torso_sy = lerp(1.0, 0.93, u)
            foot_r_3d = lerp3((-48.0 - 22.0 * side_w, 4.5 + foot_persp_lift, foot_lat), (-42.0, 4.5 + foot_persp_lift, foot_lat), u)
            foot_l_3d = lerp3((-48.0 + 26.0 * side_w, 4.0 + foot_persp_lift, -foot_lat), (-30.0, 4.0 + foot_persp_lift, -foot_lat), u)
            fk_uarm_r = lerp(-40.0, -28.0, u); fk_farm_r = lerp(-76.0, -56.0, u)
            fk_uarm_l = lerp(-34.0, -24.0, u); fk_farm_l = lerp(-68.0, -52.0, u)
            shadow_scale_x = 1.0 + u * 0.14
        elif t < 0.56:
            u = (t - 0.18) / 0.38
            arc = math.sin((0.12 + u * 0.62) * math.pi)
            upr = smooth_step(u / 0.48)
            body_cx = lerp(0.0, 6.0, u)
            body_cy = 38.0 + (arc - 0.368) * 96.0 + 18.0 * upr * front_back_w
            torso_pitch_deg = lerp(-10.0, 56.0, upr)
            torso_sy = 1.0 + 0.15 * upr * front_back_w
            head_pitch_deg = lerp(-12.0, 10.0, upr)
            shadow_scale_x = max(0.50, 1.0 - (body_cy - 38.0) / 120.0)
            shadow_scale_y = max(0.62, 1.0 - (body_cy - 38.0) / 155.0)
            foot_r_3d = (-34.0, max(12.0, body_cy - 48.0) + foot_persp_lift * 0.4, foot_lat)
            foot_l_3d = (-18.0, max(14.0, body_cy - 44.0) + foot_persp_lift * 0.4, -foot_lat)
            fk_uarm_r = lerp(-28.0, -142.0, upr); fk_farm_r = lerp(-56.0, -120.0, upr)
            fk_uarm_l = lerp(-24.0, lerp(-138.0, -142.0, front_back_w), upr); fk_farm_l = lerp(-52.0, lerp(-116.0, -120.0, front_back_w), upr)
            fk_elb_z_r, fk_hand_z_r = lerp(hand_lat, rear_arm_lat, upr), lerp(hand_lat, rear_hand_lat, upr)
            fk_elb_z_l, fk_hand_z_l = lerp(-hand_lat, -rear_arm_lat, upr), lerp(-hand_lat, -rear_hand_lat, upr)
        elif t < 0.78:
            s = (t - 0.56) / 0.22
            sw = s * s * (0.35 + 0.65 * s)
            f_touch = smooth_step(s / 0.60)
            end_b_arc = math.sin(0.74 * math.pi)
            start_cy = 38.0 + (end_b_arc - 0.368) * 96.0 + 18.0 * front_back_w
            body_cx = lerp(6.0, 16.0, sw)
            body_cy = lerp(start_cy, 38.0, sw)
            torso_pitch_deg = lerp(56.0, -8.0, sw)
            torso_sy = lerp(1.0 + 0.15 * front_back_w, 0.94, sw)
            head_pitch_deg = lerp(10.0, -14.0, sw)
            foot_r_3d = lerp3((-34.0, max(12.0, start_cy - 48.0), foot_lat), (-64.0, 4.5 + foot_persp_lift, foot_lat), f_touch)
            foot_l_3d = lerp3((-18.0, max(14.0, start_cy - 44.0), -foot_lat), (-26.0, 4.0 + foot_persp_lift, -foot_lat), f_touch)
            fk_uarm_r = lerp(-142.0, -48.0, sw); fk_farm_r = lerp(-120.0, -82.0, sw)
            fk_uarm_l = lerp(lerp(-138.0, -142.0, front_back_w), lerp(-54.0, -48.0, front_back_w), sw)
            fk_farm_l = lerp(lerp(-116.0, -120.0, front_back_w), lerp(-80.0, -82.0, front_back_w), sw)
            fk_elb_z_r, fk_hand_z_r = lerp(rear_arm_lat, slam_hand_lat, sw), lerp(rear_hand_lat, slam_hand_lat, sw)
            fk_elb_z_l, fk_hand_z_l = lerp(-rear_arm_lat, -slam_hand_lat, sw), lerp(-rear_hand_lat, -slam_hand_lat, sw)
            shadow_scale_x = lerp(0.70, 1.32, sw)
            heavy_dust = True
            if s > 0.84:
                dust_ring = (s - 0.84) / 0.16 * 0.40
        else:
            r = smooth_step((t - 0.78) / 0.22)
            heavy_dust = True
            dust_ring = 0.45 + r * 0.55 if r < 0.75 else 0.0
            torso_pitch_deg = lerp(-8.0, -3.0, r)
            body_cx = lerp(16.0, 0.0, r)
            body_cy = lerp(38.0, 52.0, r)
            head_pitch_deg = lerp(-14.0, -8.0, r)
            foot_r_3d = lerp3((-64.0, 4.5 + foot_persp_lift, foot_lat), (-48.0 - 22.0 * side_w, 4.5 + foot_persp_lift, foot_lat), r)
            foot_l_3d = lerp3((-26.0, 4.0 + foot_persp_lift, -foot_lat), (-48.0 + 26.0 * side_w, 4.0 + foot_persp_lift, -foot_lat), r)
            fk_uarm_r = lerp(-48.0, -40.0, r); fk_farm_r = lerp(-82.0, -76.0, r)
            fk_uarm_l = lerp(-54.0, -34.0, r); fk_farm_l = lerp(-80.0, -68.0, r)
            fk_elb_z_r, fk_hand_z_r = lerp(slam_hand_lat, hand_lat, r), lerp(slam_hand_lat, hand_lat, r)
            fk_elb_z_l, fk_hand_z_l = lerp(-slam_hand_lat, -hand_lat, r), lerp(-slam_hand_lat, -hand_lat, r)
            shadow_scale_x = lerp(1.32, 1.0, r)

    # Pure Hierarchical FK Torso -> Sockets locked with camera-relative pitch (eff_pitch = pitch * side_w) so S/N NEVER detaches or rolls!
    pr = math.radians(torso_pitch_deg * side_w)
    cp, sp_s = math.cos(pr), math.sin(pr)
    upright_s_w = max(0.0, min(1.0, torso_pitch_deg / 56.0)) * front_view_w
    rear_up_w = smoothstep_range(14.0, 48.0, torso_pitch_deg)
    neck_x_local = (43.5 - 8.5 * side_w) + 3.5 * rear_up_w * (1.0 - 0.5 * front_back_w)
    neck_y_local = lerp(-8.0 - 9.0 * front_view_w, 4.0, upright_s_w) * torso_sy
    sh_x_local = 20.0 - 4.5 * max(0.0, -fwd_w)
    sh_y_local = (lerp(1.5, 4.5, front_back_w) + 3.0 * upright_s_w) * torso_sy
    # Pull HipPivot forward (+X) & slightly lower following Torso foreshortening so Thigh embeds 100% inside Torso hip
    hip_x_base = lerp(-31.0, -18.5, oblique_w)
    hip_y_local = (lerp(-11.5, -17.0, oblique_w) - 8.0 * upright_s_w) * torso_sy

    def xform_torso(lx: float, ly: float, lz: float) -> tuple[float, float, float]:
        return (body_cx + (lx * cp - ly * sp_s), body_cy + (lx * sp_s + ly * cp), lz)

    torso_3d = (body_cx, body_cy, 0.0)
    neck_3d = xform_torso(neck_x_local, neck_y_local, 0.0)
    neck_3d = (body_cx + (neck_3d[0] - body_cx) * (1.0 - 0.55 * upright_s_w), neck_3d[1], 0.0)
    sh_r_3d = xform_torso(sh_x_local, sh_y_local, +sh_lat)
    sh_l_3d = xform_torso(sh_x_local, sh_y_local, -sh_lat)
    # Tuck the Far-side hip slightly deeper forward into the underbelly on oblique angles so Far thigh never leaks behind glutes
    far_tuck_r = 5.5 * side_w if math.sin(yaw) < -0.05 else 0.0
    far_tuck_l = 5.5 * side_w if math.sin(yaw) > 0.05 else 0.0
    hip_r_3d = xform_torso(hip_x_base + far_tuck_r, hip_y_local, +hip_lat)
    hip_l_3d = xform_torso(hip_x_base + far_tuck_l, hip_y_local, -hip_lat)

    if use_fk_arms:
        if math.sin(yaw) < -0.05:
            fk_elb_z_r, fk_elb_z_l = -fk_elb_z_l, -fk_elb_z_r
            fk_hand_z_r, fk_hand_z_l = -fk_hand_z_l, -fk_hand_z_r
            foot_r_3d, foot_l_3d = (foot_l_3d[0], foot_l_3d[1], -foot_l_3d[2]), (foot_r_3d[0], foot_r_3d[1], -foot_r_3d[2])
        elb_r_3d, hand_r_3d = fk_arm_3d(sh_r_3d, fk_uarm_r, fk_farm_r, L_UARM, L_FARM, fk_elb_z_r, fk_hand_z_r)
        elb_l_3d, hand_l_3d = fk_arm_3d(sh_l_3d, fk_uarm_l, fk_farm_l, L_UARM, L_FARM, fk_elb_z_l, fk_hand_z_l)
    else:
        fl_r = elbow_flare if sh_r_3d[2] >= 0.0 else -elbow_flare
        fl_l = -elbow_flare if sh_l_3d[2] <= 0.0 else elbow_flare
        elb_r_3d, hand_r_3d = solve_2bone_sagittal_3d(sh_r_3d, hand_r_3d, L_UARM, L_FARM, -1.0, fl_r)
        elb_l_3d, hand_l_3d = solve_2bone_sagittal_3d(sh_l_3d, hand_l_3d, L_UARM, L_FARM, -1.0, fl_l)
    knee_r_3d, foot_r_3d = solve_2bone_sagittal_3d(hip_r_3d, foot_r_3d, L_THIGH, L_SHIN, +1.0)
    knee_l_3d, foot_l_3d = solve_2bone_sagittal_3d(hip_l_3d, foot_l_3d, L_THIGH, L_SHIN, +1.0)

    # Project 3D joints -> screen
    torso_p = project_3d(torso_3d, dir_idx, origin_sx, floor_sy)
    neck_p = project_3d(neck_3d, dir_idx, origin_sx, floor_sy)
    sh_r_p = project_3d(sh_r_3d, dir_idx, origin_sx, floor_sy)
    sh_l_p = project_3d(sh_l_3d, dir_idx, origin_sx, floor_sy)
    elb_r_p = project_3d(elb_r_3d, dir_idx, origin_sx, floor_sy)
    elb_l_p = project_3d(elb_l_3d, dir_idx, origin_sx, floor_sy)
    hand_r_p = project_3d(hand_r_3d, dir_idx, origin_sx, floor_sy)
    hand_l_p = project_3d(hand_l_3d, dir_idx, origin_sx, floor_sy)
    hip_r_p = project_3d(hip_r_3d, dir_idx, origin_sx, floor_sy)
    hip_l_p = project_3d(hip_l_3d, dir_idx, origin_sx, floor_sy)
    knee_r_p = project_3d(knee_r_3d, dir_idx, origin_sx, floor_sy)
    knee_l_p = project_3d(knee_l_3d, dir_idx, origin_sx, floor_sy)
    foot_r_p = project_3d(foot_r_3d, dir_idx, origin_sx, floor_sy)
    foot_l_p = project_3d(foot_l_3d, dir_idx, origin_sx, floor_sy)

    canvas = Image.new("RGBA", (canvas_w, canvas_h), bg_color)
    draw = ImageDraw.Draw(canvas)

    # Orient ground shadow cleanly (circular at S/N, elongated along horizontal body at E/W)
    sh_rx = (34.0 + 48.0 * side_w) * shadow_scale_x
    sh_ry = (14.0 - 4.0 * side_w) * shadow_scale_y
    sh_cx = origin_sx + body_cx * math.sin(yaw)
    draw.ellipse([sh_cx - sh_rx, floor_sy - sh_ry * 0.65, sh_cx + sh_rx, floor_sy + sh_ry * 0.95], fill=(18, 19, 22, 165))

    if dust_ring > 0.01:
        spread = (26.0 + dust_ring * (66.0 if heavy_dust else 48.0))
        alp = int((220 if heavy_dust else 185) * max(0.0, 1.0 - dust_ring))
        imp_cx = (hand_r_p[0] + hand_l_p[0]) * 0.5
        imp_cy = floor_sy
        draw.ellipse([imp_cx - spread, imp_cy - 11, imp_cx + spread, imp_cy + 12], outline=(215, 195, 165, alp), width=2)
        draw.ellipse([imp_cx - spread * 0.65, imp_cy - 7, imp_cx + spread * 0.65, imp_cy + 8], outline=(230, 105, 80, alp), width=2)

    if gallop_dust > 0.01:
        imp_cx = (hand_r_p[0] + hand_l_p[0]) * 0.5
        alp_d = int(170 * (1.0 - gallop_dust))
        for k_p in range(5):
            ang_d = k_p * 1.25 - 2.5
            dx_d = imp_cx + math.sin(ang_d) * (10.0 + gallop_dust * 18.0)
            dy_d = floor_sy - 2.0 - gallop_dust * 9.0 + (k_p % 2) * 3.0
            r_d = max(1, int(3 - gallop_dust * 2))
            draw.ellipse([dx_d - r_d, dy_d - r_d, dx_d + r_d, dy_d + r_d], fill=(175, 165, 148, alp_d))

    # Multiply upright Torso pitch by |sin(yaw)| so S/N stay 100% upright & symmetrical!
    scr_torso_cw = -torso_pitch_deg * math.sin(yaw) * side_w
    scr_head_cw = -(torso_pitch_deg * 0.60 + head_pitch_deg) * math.sin(yaw) * side_w

    def vec_cw(p0, p1) -> float:
        return math.degrees(math.atan2(-(p1[0] - p0[0]), (p1[1] - p0[1])))

    def seg_scale(p0, p1, nat_len: float) -> float:
        d = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
        return max(0.72, min(1.14, d / max(1.0, nat_len)))

    piv_torso, _, _ = get_part_geometry("torso", row_9, flip, meta_parts)
    piv_head, _, _ = get_part_geometry("head", row_9, flip, meta_parts)
    piv_ua, rest_ua, len_ua = get_part_geometry("upper_arm", row_9, flip, meta_parts)
    piv_fa, rest_fa, len_fa = get_part_geometry("forearm", row_9, flip, meta_parts)
    piv_th, rest_th, len_th = get_part_geometry("thigh", row_9, flip, meta_parts)
    piv_sh, rest_sh, len_sh = get_part_geometry("shin_foot", row_9, flip, meta_parts)

    def limb_ang(p0, p1, rest_deg: float, force_exact: bool = False) -> float:
        target_deg = vec_cw(p0, p1)
        if force_exact:
            return target_deg - rest_deg
        dy = p1[1] - p0[1]
        blend = max(0.0, min(1.0, (12.0 - dy) / 20.0))
        return target_deg - rest_deg * (0.85 + 0.15 * blend)

    use_far_cols = (row_9 > 0 and row_9 < 8)
    r_is_far = (sh_r_p[2] > sh_l_p[2] + 0.5) and use_far_cols
    l_is_far = (sh_l_p[2] > sh_r_p[2] + 0.5) and use_far_cols

    # Head in front of Torso & UpperArm_Near on S..ESE (row 0..3), clean on E (row 4), tucked behind Torso spine hump on ENE..N (row 5..8)!
    head_z_bias = -26.0 if row_9 <= 3 else (-18.0 if row_9 == 4 else +24.0)
    if row_9 == 8:
        head_z_bias = +35.0
    arm_z_r = -6.0 if not r_is_far else +18.0
    arm_z_l = -6.0 if not l_is_far else +18.0
    # On SE..NNE (row 2..7): Near leg sits in front of lower Torso hip (seamless silhouette), Far leg strictly behind Torso!
    leg_z_r = +28.0 if (row_9 <= 1 or r_is_far) else -22.0
    leg_z_l = +28.0 if (row_9 <= 1 or l_is_far) else -22.0
    if row_9 == 0:
        head_z_bias = -30.0
        arm_z_r = -10.0; arm_z_l = -10.0
        leg_z_r = +28.0; leg_z_l = +28.0
    elif row_9 == 8:
        arm_z_r = +18.0; arm_z_l = +18.0
        leg_z_r = -12.0; leg_z_l = -12.0

    head_draw_z = neck_p[2] + head_z_bias
    if row_9 <= 5 and rear_up_w > 0.01:
        # Keep roaring zombie face/jaw clearly visible in front of UpperArm_Near during Rear-Up / Air Apex (ESE/E/ENE & West mirrors)
        min_arm_z = min(sh_r_p[2] + arm_z_r, sh_l_p[2] + arm_z_l)
        head_draw_z = lerp(head_draw_z, min_arm_z - 10.0, rear_up_w)

    def pick_im(part_name: str, is_far: bool) -> Image.Image:
        return (far_imgs if is_far else near_imgs)[part_name][row_9]

    sh_r_ang = limb_ang(knee_r_p, foot_r_p, rest_sh, front_back_w > 0.35)
    sh_l_ang = limb_ang(knee_l_p, foot_l_p, rest_sh, front_back_w > 0.35)
    if foot_r_3d[1] < 5.0 and front_back_w <= 0.35:
        sh_r_ang *= 0.48
    if foot_l_3d[1] < 5.0 and front_back_w <= 0.35:
        sh_l_ang *= 0.48

    hind_scale = lerp(1.0, 0.82, front_view_w)
    hind_tint_r = 0.75 if (r_is_far or front_view_w > 0.45) else 1.0
    hind_tint_l = 0.75 if (l_is_far or front_view_w > 0.45) else 1.0
    # Torso col 7 (NNE) was drawn facing left-away in source sheet; mirror torso horizontally on row_9 == 7 so hips match NNE legs
    torso_flip = (not flip) if row_9 == 7 else flip
    piv_torso_draw = piv_torso
    if row_9 == 7:
        piv_torso_draw, _, _ = get_part_geometry("torso", row_9, torso_flip, meta_parts)

    draw_items = [
        (torso_p[2], "torso", near_imgs["torso"][row_9], piv_torso_draw, torso_p[:2], scr_torso_cw, torso_sx, torso_sy, 1.0, torso_flip),
        (head_draw_z, "head", near_imgs["head"][row_9], piv_head, neck_p[:2], scr_head_cw, 0.64, 0.64, 1.0, flip),
        (sh_r_p[2] + arm_z_r, "upper_arm_r", pick_im("upper_arm", r_is_far), piv_ua, sh_r_p[:2], limb_ang(sh_r_p, elb_r_p, rest_ua, exact_arm_bone or front_back_w > 0.35), 1.0, seg_scale(sh_r_p, elb_r_p, len_ua), 1.0, flip),
        (elb_r_p[2] + arm_z_r - 0.5, "forearm_r", pick_im("forearm", r_is_far), piv_fa, elb_r_p[:2], limb_ang(elb_r_p, hand_r_p, rest_fa, exact_arm_bone or front_back_w > 0.35), 1.0, seg_scale(elb_r_p, hand_r_p, len_fa), 1.0, flip),
        (sh_l_p[2] + arm_z_l, "upper_arm_l", pick_im("upper_arm", l_is_far), piv_ua, sh_l_p[:2], limb_ang(sh_l_p, elb_l_p, rest_ua, exact_arm_bone or front_back_w > 0.35), 1.0, seg_scale(sh_l_p, elb_l_p, len_ua), 1.0, flip),
        (elb_l_p[2] + arm_z_l - 0.5, "forearm_l", pick_im("forearm", l_is_far), piv_fa, elb_l_p[:2], limb_ang(elb_l_p, hand_l_p, rest_fa, exact_arm_bone or front_back_w > 0.35), 1.0, seg_scale(elb_l_p, hand_l_p, len_fa), 1.0, flip),
        (hip_r_p[2] + leg_z_r, "thigh_r", pick_im("thigh", r_is_far), piv_th, hip_r_p[:2], limb_ang(hip_r_p, knee_r_p, rest_th, front_back_w > 0.35), hind_scale, seg_scale(hip_r_p, knee_r_p, len_th) * 1.04, hind_tint_r, flip),
        (knee_r_p[2] + leg_z_r - 0.5, "shin_r", pick_im("shin_foot", r_is_far), piv_sh, knee_r_p[:2], sh_r_ang, hind_scale, max(0.86, seg_scale(knee_r_p, foot_r_p, len_sh) * 1.04), hind_tint_r, flip),
        (hip_l_p[2] + leg_z_l, "thigh_l", pick_im("thigh", l_is_far), piv_th, hip_l_p[:2], limb_ang(hip_l_p, knee_l_p, rest_th, front_back_w > 0.35), hind_scale, seg_scale(hip_l_p, knee_l_p, len_th) * 1.04, hind_tint_l, flip),
        (knee_l_p[2] + leg_z_l - 0.5, "shin_l", pick_im("shin_foot", l_is_far), piv_sh, knee_l_p[:2], sh_l_ang, hind_scale, max(0.86, seg_scale(knee_l_p, foot_l_p, len_sh) * 1.04), hind_tint_l, flip),
    ]

    draw_items.sort(key=lambda it: it[0], reverse=True)
    for _, _nm, im, piv, dxy, ang, sx, sy, tfac, it_flip in draw_items:
        blit_part(canvas, im, piv, dxy, ang, it_flip, sx, sy, tfac)

    return canvas, {
        "dir_idx": dir_idx, "label": lbl, "row_9": row_9, "flip_h": flip, "yaw_deg": dir_idx * 22.5,
        "depth_order": [it[1] for it in draw_items],
    }


def assemble_player16_E_native() -> Image.Image:
    def get_frame(name: str, col: int) -> Image.Image:
        im = Image.open(PLAYER_PARTS_DIR / f"{name}_9_sheet.png").convert("RGBA")
        cw = im.width // 9
        return im.crop((col * cw, 0, (col + 1) * cw, im.height))

    canvas = Image.new("RGBA", (80, 120), (0, 0, 0, 0))
    cx, fy = 40, 108
    boot = get_frame("boot_only", 4)
    shin = get_frame("shin_only", 4)
    thigh = get_frame("thigh", 4)
    pelvis = get_frame("pelvis", 4)
    torso = get_frame("torso", 4)
    pack = get_frame("backpack", 4)
    head = get_frame("head", 4)
    uarm = get_frame("upper_arm", 4)
    farm = get_frame("forearm", 4)
    wpn = get_frame("weapon", 4)
    head_s = head.resize((int(round(head.width * 0.93)), int(round(head.height * 0.93))), Image.Resampling.NEAREST)
    canvas.alpha_composite(boot, (cx - boot.width // 2 + 1, fy - boot.height))
    canvas.alpha_composite(shin, (cx - shin.width // 2, fy - 22))
    canvas.alpha_composite(thigh, (cx - thigh.width // 2, fy - 35))
    canvas.alpha_composite(pelvis, (cx - pelvis.width // 2, fy - 42))
    canvas.alpha_composite(pack, (cx - pack.width // 2 - 8, fy - 62))
    canvas.alpha_composite(torso, (cx - torso.width // 2, fy - 64))
    canvas.alpha_composite(head_s, (cx - head_s.width // 2 + 1, fy - 91))
    canvas.alpha_composite(uarm, (cx - uarm.width // 2 + 2, fy - 58))
    canvas.alpha_composite(wpn, (cx - 10, fy - 51))
    canvas.alpha_composite(farm, (cx - farm.width // 2 + 8, fy - 48))
    return canvas


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--actions-only", action="store_true", help="Skip rewriting spine_brute_16dir_turntable.gif")
    ap.add_argument("--polish-targets-only", action="store_true", help="Only re-render turntable, rotate_action, scale PNG, and JSON")
    args = ap.parse_args()

    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    near_imgs, far_imgs, meta_parts = load_6_parts_no_rebake()
    bg = (34, 36, 40, 255)  # #222428

    # 1) spine_brute_16dir_turntable.gif (all 16 dirs in low stretched IDLE crawl, 3x Nearest, ~6 FPS)
    tt_w, tt_h, tt_fy, tt_cx = 216, 126, 108, 108
    zoom_tt = 3
    tt_frames: list[Image.Image] = []
    dir_meta_list = []
    for d_idx in range(16):
        fr, cal = render_brute_16dir(tt_w, tt_h, tt_fy, tt_cx, d_idx, "IDLE", d_idx / 16.0, near_imgs, far_imgs, meta_parts, bg)
        dir_meta_list.append(cal)
        if not args.actions_only:
            z = fr.resize((tt_w * zoom_tt, tt_h * zoom_tt), Image.Resampling.NEAREST)
            dr = ImageDraw.Draw(z)
            dr.rectangle([8, 8, 260, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
            dr.text((14, 14), f"IDLE 16-DIR: {d_idx:02d} ({cal['label']}) row={cal['row_9']} flip={int(cal['flip_h'])}", fill=(240, 232, 175, 255))
            tt_frames.append(z.convert("RGB"))
    if not args.actions_only:
        tt_path = PREVIEW_DIR / "spine_brute_16dir_turntable.gif"
        tt_frames[0].save(tt_path, save_all=True, append_images=tt_frames[1:], duration=165, loop=0)
        print(f"[GIF] Saved {tt_path}")

    # 2) spine_brute_rotate_movement.gif (~15 FPS, continuous BOUNDING_GALLOP while rotating 360 across all 16 dirs, 3x Nearest)
    if not args.polish_targets_only:
        mv_w, mv_h, mv_fy, mv_cx = 224, 150, 130, 112
        zoom_mv = 3
        mv_frames: list[Image.Image] = []
        frames_per_dir_mv = 7
        total_mv = 16 * frames_per_dir_mv  # 112 frames @ 15 FPS (~7.5s full 360 orbit; ~1 full gallop cycle per ~2 dirs!)
        for fi in range(total_mv):
            d_idx = (fi // frames_per_dir_mv) % 16
            ph = (fi / 14.0) % 1.0  # Smooth continuous ~0.93s gallop loop independent of dir boundaries
            fr, cal = render_brute_16dir(mv_w, mv_h, mv_fy, mv_cx, d_idx, "BOUNDING_GALLOP", ph, near_imgs, far_imgs, meta_parts, bg)
            z = fr.resize((mv_w * zoom_mv, mv_h * zoom_mv), Image.Resampling.NEAREST)
            dr = ImageDraw.Draw(z)
            dr.rectangle([8, 8, 250, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
            dr.text((14, 14), f"GALLOP | {d_idx:02d} ({cal['label']})", fill=(245, 220, 155, 255))
            mv_frames.append(z.convert("RGB"))
        mv_path = PREVIEW_DIR / "spine_brute_rotate_movement.gif"
        mv_frames[0].save(mv_path, save_all=True, append_images=mv_frames[1:], duration=67, loop=0)
        print(f"[GIF] Saved {mv_path} ({len(mv_frames)} frames @ 15 FPS)")

    # 3) spine_brute_rotate_action.gif (~15 FPS, Session 1 OVERHEAD_GROUND_SLAM + Session 2 LEAPING_POUNCE_SLAM rotating across 8 key dirs, 3x Nearest)
    ra_w, ra_h, ra_fy, ra_cx = 224, 210, 190, 112
    zoom_ra = 3
    ra_frames: list[Image.Image] = []
    key_dirs = [0, 2, 4, 6, 8, 10, 12, 14]  # S, SE, E, NE, N, NW, W, SW
    for st_name, lbl_tag, n_cyc in [
        ("OVERHEAD_GROUND_SLAM", "OVERHEAD SLAM", 18),
        ("LEAPING_POUNCE_SLAM", "POUNCE SLAM", 18),
    ]:
        for d_idx in key_dirs:
            for k in range(n_cyc):
                ph = k / float(n_cyc)
                fr, cal = render_brute_16dir(ra_w, ra_h, ra_fy, ra_cx, d_idx, st_name, ph, near_imgs, far_imgs, meta_parts, bg)
                z = fr.resize((ra_w * zoom_ra, ra_h * zoom_ra), Image.Resampling.NEAREST)
                dr = ImageDraw.Draw(z)
                dr.rectangle([8, 8, 290, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
                dr.text((14, 14), f"{lbl_tag} | {d_idx:02d} ({cal['label']})", fill=(245, 220, 155, 255))
                ra_frames.append(z.convert("RGB"))
    ra_path = PREVIEW_DIR / "spine_brute_rotate_action.gif"
    ra_frames[0].save(ra_path, save_all=True, append_images=ra_frames[1:], duration=67, loop=0)
    print(f"[GIF] Saved {ra_path} ({len(ra_frames)} frames @ 15 FPS)")

    # 4) Also refresh spine_brute_action_preview.gif & E vs SE audit unless --polish-targets-only
    if not args.polish_targets_only:
        ac_w, ac_h, ac_fy, ac_cx = 224, 210, 190, 108
        zoom_ac = 3
        act_frames: list[Image.Image] = []
        seq = [
            ("IDLE", 15),
            ("BOUNDING_GALLOP", 20),
            ("OVERHEAD_GROUND_SLAM", 24),
            ("LEAPING_POUNCE_SLAM", 26),
        ]
        for st_name, n_fr in seq:
            for i in range(n_fr):
                ph = i / float(n_fr)
                fr_e, _ = render_brute_16dir(ac_w, ac_h, ac_fy, ac_cx, 4, st_name, ph, near_imgs, far_imgs, meta_parts, bg)
                fr_se, _ = render_brute_16dir(ac_w, ac_h, ac_fy, ac_cx, 2, st_name, ph, near_imgs, far_imgs, meta_parts, bg)
                comb = Image.new("RGBA", (ac_w * 2, ac_h), bg)
                comb.alpha_composite(fr_e, (0, 0))
                comb.alpha_composite(fr_se, (ac_w, 0))
                z = comb.resize((comb.width * zoom_ac, comb.height * zoom_ac), Image.Resampling.NEAREST)
                dr = ImageDraw.Draw(z)
                mid_x = ac_w * zoom_ac
                dr.line([(mid_x, 0), (mid_x, z.height)], fill=(54, 58, 66, 255), width=2)
                dr.rectangle([8, 8, 300, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
                dr.text((14, 14), f"STATE: {st_name} | E (90)", fill=(245, 220, 155, 255))
                dr.rectangle([mid_x + 8, 8, mid_x + 300, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
                dr.text((mid_x + 14, 14), f"STATE: {st_name} | SE (45)", fill=(245, 220, 155, 255))
                act_frames.append(z.convert("RGB"))
        act_path = PREVIEW_DIR / "spine_brute_action_preview.gif"
        act_frames[0].save(act_path, save_all=True, append_images=act_frames[1:], duration=67, loop=0)
        print(f"[GIF] Saved {act_path} ({len(act_frames)} frames @ 15 FPS)")

        # Side-by-side E (90) vs SE (45) IDLE audit image (3x Nearest, #222428)
        ew, eh, efy, ecx = 216, 126, 108, 108
        fr_e_id, _ = render_brute_16dir(ew, eh, efy, ecx, 4, "IDLE", 0.0, near_imgs, far_imgs, meta_parts, bg)
        fr_se_id, _ = render_brute_16dir(ew, eh, efy, ecx, 2, "IDLE", 0.0, near_imgs, far_imgs, meta_parts, bg)
        comb_id = Image.new("RGBA", (ew * 2, eh), bg)
        comb_id.alpha_composite(fr_e_id, (0, 0))
        comb_id.alpha_composite(fr_se_id, (ew, 0))
        z_id = comb_id.resize((comb_id.width * 3, comb_id.height * 3), Image.Resampling.NEAREST)
        dr_id = ImageDraw.Draw(z_id)
        mid_id = ew * 3
        dr_id.line([(mid_id, 0), (mid_id, z_id.height)], fill=(54, 58, 66, 255), width=2)
        dr_id.rectangle([8, 8, 220, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
        dr_id.text((14, 14), "IDLE | E (90) [REF]", fill=(245, 220, 155, 255))
        dr_id.rectangle([mid_id + 8, 8, mid_id + 260, 32], fill=(20, 22, 26, 225), outline=(72, 76, 86, 255))
        dr_id.text((mid_id + 14, 14), "IDLE | SE (45) [HIP FIX]", fill=(155, 235, 175, 255))
        z_id.save(PREVIEW_DIR / "spine_brute_e_vs_se_audit.png")
        print(f"[PNG] Saved {PREVIEW_DIR / 'spine_brute_e_vs_se_audit.png'}")

    # 3) spine_brute_vs_player_scale.png (E side-by-side at shared ground_y, 3x Nearest)
    # Apply Stage 2 Godot world scale ratio (0.01802 / 0.017 = 1.06x for SpineBrute) so back hump ~1.10-1.20x Player16 & SLAM ~1.80-1.95x Player16!
    sb_world_mult = 1.06
    sc_w, sc_h, sc_fy = 620, 226, 206
    sc_canvas = Image.new("RGBA", (sc_w, sc_h), bg)
    pl_im = assemble_player16_E_native()
    pl_arr = np.array(pl_im)
    pl_ys, _ = np.where(pl_arr[:, :, 3] > 0)
    sc_canvas.alpha_composite(pl_im, (24, sc_fy - int(pl_ys.max())))

    def paste_brute_grounded(im_rgba: Image.Image, dest_x: int) -> None:
        scaled = im_rgba.resize((int(round(im_rgba.width * sb_world_mult)), int(round(im_rgba.height * sb_world_mult))), Image.Resampling.NEAREST)
        arr = np.array(scaled)
        # Ignore flat floor shadow oval (rgb ~(18,19,22) with alpha<200) when grounding foot contact
        is_body = (arr[:, :, 3] > 200) & ((arr[:, :, 0] > 24) | (arr[:, :, 1] > 24) | (arr[:, :, 2] > 26))
        # Check solid outline/body pixels at bottom (black ink outline has alpha=255, shadow has alpha=165)
        is_body = arr[:, :, 3] >= 240
        ys, _ = np.where(is_body)
        foot_y = int(ys.max()) if len(ys) else scaled.height - 1
        sc_canvas.alpha_composite(scaled, (dest_x, sc_fy - foot_y))

    fr_idle, _ = render_brute_16dir(216, 126, 108, 108, 4, "IDLE", 0.25, near_imgs, far_imgs, meta_parts, (0, 0, 0, 0))
    paste_brute_grounded(fr_idle, 124)

    fr_slam, _ = render_brute_16dir(220, 200, 178, 110, 4, "OVERHEAD_GROUND_SLAM", 0.42, near_imgs, far_imgs, meta_parts, (0, 0, 0, 0))
    paste_brute_grounded(fr_slam, 365)

    def measure_band(x0: int, x1: int) -> tuple[int, int]:
        sub = np.array(sc_canvas)[:, x0:x1]
        # Exclude dark shadow oval blended over #222428 (blended brightness below background ~34) and bg itself
        bg_diff = (np.abs(sub[:, :, 0].astype(int) - 34) > 3) | (np.abs(sub[:, :, 1].astype(int) - 36) > 3)
        not_shadow = (sub[:, :, 0] > 29) | (sub[:, :, 1] > 30) | (sub[:, :, 2] > 33) | ((sub[:, :, 0] <= 18) & (sub[:, :, 1] <= 18))
        mask = bg_diff & not_shadow
        ys, xs = np.where(mask)
        return (int(sc_fy - ys.min()), int(xs.max() - xs.min() + 1)) if len(xs) else (0, 0)

    p_h, _ = measure_band(15, 108)
    b_idle_h, b_idle_w = measure_band(124, 365)
    b_slam_h, _ = measure_band(365, 615)

    sc_z = sc_canvas.resize((sc_w * 3, sc_h * 3), Image.Resampling.NEAREST)
    dr = ImageDraw.Draw(sc_z)
    dr.line([(0, sc_fy * 3), (sc_z.width, sc_fy * 3)], fill=(95, 102, 115, 255), width=2)
    dr.line([(10, (sc_fy - p_h) * 3), (sc_z.width - 10, (sc_fy - p_h) * 3)], fill=(70, 130, 180, 180), width=1)
    dr.text((48, 18), f"Player16 (E) | H={p_h}px", fill=(155, 210, 255, 255))
    dr.text((390, 18), f"SpineBrute IDLE | H={b_idle_h}px ({b_idle_h/max(1,p_h):.2f}x) W={b_idle_w}px (W/H={b_idle_w/max(1,b_idle_h):.2f}x)", fill=(245, 225, 145, 255))
    dr.text((1140, 18), f"SpineBrute OVERHEAD SLAM | H={b_slam_h}px ({b_slam_h/max(1,p_h):.2f}x Player)", fill=(255, 155, 145, 255))
    sc_z.save(PREVIEW_DIR / "spine_brute_vs_player_scale.png")
    print(f"[SCALE] Player H={p_h}px | Brute IDLE H={b_idle_h}px ({b_idle_h/max(1,p_h):.2f}x) W={b_idle_w}px | Brute SLAM H={b_slam_h}px ({b_slam_h/max(1,p_h):.2f}x)")

    # 4) Save calibrated rig_sockets_16dir.json
    e_calib = {}
    ecal_path = PREVIEW_DIR / "rig_e_calibration.json"
    if ecal_path.exists():
        e_calib = json.loads(ecal_path.read_text(encoding="utf-8"))

    sockets_out = {
        "schema": "spine_brute_quadruped_16dir_v7",
        "mode": "quadruped",
        "recommended_godot_pixel_size": 0.01802,
        "head_scale": 0.64,
        "joint_overlap_px": 4.5,
        "shoulder_cap_overlap_px": 6.5,
        "hip_cap_overlap_px": 6.5,
        "neck_pull_back_px_side": 8.5,
        "rear_up_head_fwd_px": 3.5,
        "rear_up_head_in_front_of_near_arm": True,
        "idle_sn_symmetric_foot": [-24.0, 7.0, 11.5],
        "limb_lengths_px": {"upper_arm": 30.0, "forearm": 44.0, "thigh": 31.0, "shin_foot": 35.0},
        "sockets_3d_from_torso": {
            "neck_base": [43.5, -8.0, 0.0],
            "neck_e_overlap": [35.0, -8.0, 0.0],
            "shoulder_r_e": [20.0, 1.5, 17.0],
            "shoulder_l_e": [20.0, 1.5, -17.0],
            "shoulder_sn_x_fwd": 20.0,
            "shoulder_n_x_back": 15.5,
            "shoulder_sn_y": 4.5,
            "shoulder_sn_wide": 25.0,
            "shoulder_sn_slam_upright": 23.0,
            "hip_r_e": [-31.0, -11.5, 14.5],
            "hip_l_e": [-31.0, -11.5, -14.5],
            "hip_sn_foreshortened_x": -18.5,
            "hip_sn_foreshortened_y": -17.0,
            "hip_far_underbelly_tuck_x": 5.5,
            "hip_sn_tucked": 11.0,
        },
        "front_perspective_sn": {
            "hand_spread_z": 35.0,
            "foot_tucked_z": 11.5,
            "foot_lift_y_px": 6.5,
            "hind_leg_scale_x": 0.82,
            "hind_leg_tint": 0.75,
            "slam_upright_torso_sy": 1.16,
            "slam_upright_roll_scale": "abs(sin(yaw))",
        },
        "keyframes": {
            "IDLE": {"body_cy": 52.0, "torso_pitch_deg": -3.0, "hand_r": [72.0, 2.5, 22.0], "hand_l": [28.0, 10.0, -22.0], "foot_r": [-70.0, 4.5, 19.0], "foot_l": [-22.0, 4.0, -19.0]},
            "BOUNDING_GALLOP": {"smooth_hermite_loop": True, "push_foot_x": -78.0, "reach_hand_x": 78.0, "air_apex_y": 88.0, "coil_body_y": 46.0},
            "OVERHEAD_GROUND_SLAM": {"fk_uarm_overhead_deg": -142.0, "fk_farm_overhead_deg": -120.0, "fk_uarm_smash_deg": -48.0, "fk_farm_smash_deg": -82.0, "rear_pitch_deg": 56.0, "rear_body_cy": 68.0, "smash_pitch_deg": -7.0, "smash_body_cy": 39.0},
            "LEAPING_POUNCE_SLAM": {"coil_y": 38.0, "air_apex_y": 99.0, "apex_pitch_deg": 56.0, "fk_uarm_apex_deg": -142.0, "fk_farm_apex_deg": -120.0, "crash_body_cy": 38.0},
        },
        "e_calibration": e_calib,
        "parts": meta_parts,
        "directions": dir_meta_list,
    }
    (PREVIEW_DIR / "rig_sockets_16dir.json").write_text(json.dumps(sockets_out, indent=2), encoding="utf-8")
    print(f"[JSON] Saved {PREVIEW_DIR / 'rig_sockets_16dir.json'}")


if __name__ == "__main__":
    main()
