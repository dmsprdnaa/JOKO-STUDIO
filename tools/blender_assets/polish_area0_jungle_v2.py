#!/usr/bin/env python3
"""
Blender 5.3.1 Targeted Polish Pass (v2):
  1) Overhauls `jungle_tree_tall_a.glb` & `jungle_tree_tall_b.glb`:
     - Replaces smooth dome blobs with branching limbs, hanging aerial vines (Z >= 3.25m),
       and layered double-sided Alpha-Clipped (`CLIP`, threshold 0.5) tropical leaf-spray cards
       (`~2,500-4,500 tris`).
  2) Overhauls `jungle_tree_snapped_stump.glb` & split-wood tone of `jungle_fallen_log.glb`:
     - Directional asymmetric crash-sheared wood splinters, damp weathered grey-brown heartwood
       (#453a2e - #584a3a) + mud & charred avtur soot (#151413).
  3) Re-renders ONLY `jungle_env_kit_sheet.png` and `area0_full_diorama_gamecam.png`.

Strict Isolation:
  - Does NOT modify Godot files, pickups, C-130 GLBs, `jungle_mud_floor_*`,
    `palm_canopy`, `fern_cluster`, `broadleaf_bush`, `mossy_rock_a/b`, or `crash_skid_trail`.
"""

import math
from pathlib import Path
import random
import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
ENV_DIR = PROJECT_ROOT / "assets" / "models" / "env_tropical_jungle"
ENV_TEX_DIR = ENV_DIR / "textures"
ENV_PREV_DIR = ENV_DIR / "preview"
PICKUP_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_pickups"
C130_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_c130_wreck"


FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10111", "10001", "10001", "01110"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10001", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "00000"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "0": ["01110", "10011", "10101", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00110", "01000", "10000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["01110", "10000", "11110", "10001", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00001", "01110"],
    ".": ["00000", "00000", "00000", "00000", "00000", "01100", "01100"],
    ":": ["00000", "01100", "01100", "00000", "01100", "01100", "00000"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    "+": ["00000", "00100", "00100", "11111", "00100", "00100", "00000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text_rgba(buf: np.ndarray, x: int, y: int, text: str, col: tuple[int, int, int, int], scale: int = 2) -> None:
    h, w, _ = buf.shape
    text = text.upper()
    pad_x, pad_y = 6, 4
    tw = len(text) * 6 * scale + pad_x * 2
    th = 7 * scale + pad_y * 2
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + tw), min(h, y + th)
    buf[y0:y1, x0:x1, :3] = (buf[y0:y1, x0:x1, :3].astype(np.float32) * 0.24 + np.array([14, 16, 20]) * 0.76).astype(np.uint8)
    buf[y0:y1, x0:x0 + 2, :3] = (92, 108, 126)
    cx, cy = x + pad_x, y + pad_y
    for ch in text:
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    px0, py0 = cx + rx * scale, cy + ry * scale
                    px1, py1 = min(w, px0 + scale), min(h, py0 + scale)
                    if px0 < w and py0 < h:
                        buf[py0:py1, px0:px1] = col
        cx += 6 * scale


# ---------------------------------------------------------------------------
# Blender 5.x Safe Infrastructure
# ---------------------------------------------------------------------------
def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_eevee_engine_id() -> str:
    enum_ids = [e.identifier for e in bpy.context.scene.render.bl_rna.properties["engine"].enum_items]
    for cand in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "EEVEE"):
        if cand in enum_ids:
            return cand
    return enum_ids[0]


def ensure_node_tree(datablock) -> bpy.types.NodeTree:
    if getattr(datablock, "node_tree", None) is None:
        datablock.use_nodes = True
    return datablock.node_tree


def make_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def fbm_noise_2d(res: int, seed: int, octaves: list[tuple[int, float]]) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    w_sum = 0.0
    yy, xx = np.mgrid[0:res, 0:res]
    for freq, amp in octaves:
        grid = rng.random((freq, freq), dtype=np.float32)
        fx = (xx.astype(np.float32) / res) * freq
        fy = (yy.astype(np.float32) / res) * freq
        x0 = np.floor(fx).astype(np.int32) % freq
        y0 = np.floor(fy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        vx0 = grid[y0, x0] * (1.0 - tx) + grid[y0, x1] * tx
        vx1 = grid[y1, x0] * (1.0 - tx) + grid[y1, x1] * tx
        acc += (vx0 * (1.0 - ty) + vx1 * ty) * amp
        w_sum += amp
    return np.clip(acc / max(1e-5, w_sum), 0.0, 1.0)


def save_numpy_image_png(arr_u8: np.ndarray, filepath: Path, colorspace: str = "sRGB", pack: bool = True) -> bpy.types.Image:
    h, w, _ = arr_u8.shape
    filepath.parent.mkdir(parents=True, exist_ok=True)
    im = bpy.data.images.new(filepath.stem, width=w, height=h, alpha=True, float_buffer=False)
    im.colorspace_settings.name = colorspace
    flat = np.ascontiguousarray(np.flipud(arr_u8), dtype=np.float32).ravel() / 255.0
    im.pixels.foreach_set(flat)
    im.update()
    im.filepath_raw = str(filepath)
    im.file_format = "PNG"
    im.save()
    if pack:
        im.pack()
    return im


def load_existing_image(filepath: Path, colorspace: str = "sRGB") -> bpy.types.Image:
    im = bpy.data.images.load(str(filepath))
    im.colorspace_settings.name = colorspace
    im.pack()
    return im


def height_to_normal_rgba(height_map: np.ndarray, strength: float = 4.2) -> np.ndarray:
    h, w = height_map.shape
    dx = (np.roll(height_map, -1, axis=1) - np.roll(height_map, 1, axis=1)) * strength
    dy = (np.roll(height_map, -1, axis=0) - np.roll(height_map, 1, axis=0)) * strength
    nx = -dx
    ny = -dy
    nz = np.ones_like(height_map, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len
    rgba = np.empty((h, w, 4), dtype=np.uint8)
    rgba[:, :, 0] = np.clip((nx * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 1] = np.clip((ny * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 2] = np.clip((nz * 0.5 + 0.5) * 255.0, 0, 255).astype(np.uint8)
    rgba[:, :, 3] = 255
    return rgba


# ---------------------------------------------------------------------------
# Alpha-Clipped Tropical Leaf-Spray Texture (1024x1024 RGBA + Rough + Normal)
# ---------------------------------------------------------------------------
def build_tropical_leaf_spray_textures() -> dict[str, bpy.types.Image]:
    """
    Build sharp 1024x1024 botanical rainforest branch spray texture:
      - Woody main stem + 6 secondary twigs
      - 34 pointed drip-tip tropical leaves (#111e13 .. #263a21) with sharp binary alpha
      - Damp wet leaf roughness (0.50 .. 0.78) + midrib/vein normal relief
    """
    res = 1024
    n_mac = fbm_noise_2d(res, 1101, [(8, 0.52), (20, 0.32), (48, 0.16)])
    n_mic = fbm_noise_2d(res, 1102, [(40, 0.48), (104, 0.32), (220, 0.20)])
    yy, xx = np.mgrid[0:res, 0:res]

    alpha = np.zeros((res, res), dtype=np.float32)
    twig_mask = np.zeros((res, res), dtype=np.float32)
    leaf_shade = np.zeros((res, res), dtype=np.float32)
    vein_height = np.zeros((res, res), dtype=np.float32)
    leaf_seed = np.zeros((res, res), dtype=np.float32)

    def paint_segment(p0: tuple[float, float], p1: tuple[float, float], r0: float, r1: float) -> None:
        vx, vy = p1[0] - p0[0], p1[1] - p0[1]
        L2 = max(1e-3, vx * vx + vy * vy)
        bx0 = max(0, int(min(p0[0], p1[0]) - max(r0, r1) - 4))
        bx1 = min(res, int(max(p0[0], p1[0]) + max(r0, r1) + 5))
        by0 = max(0, int(min(p0[1], p1[1]) - max(r0, r1) - 4))
        by1 = min(res, int(max(p0[1], p1[1]) + max(r0, r1) + 5))
        gx = xx[by0:by1, bx0:bx1]
        gy = yy[by0:by1, bx0:bx1]
        t = np.clip(((gx - p0[0]) * vx + (gy - p0[1]) * vy) / L2, 0.0, 1.0)
        px = p0[0] + t * vx
        py = p0[1] + t * vy
        dist = np.sqrt((gx - px) ** 2 + (gy - py) ** 2)
        rad = r0 * (1.0 - t) + r1 * t
        hit = dist <= rad
        twig_mask[by0:by1, bx0:bx1][hit] = 1.0
        alpha[by0:by1, bx0:bx1][hit] = 1.0
        vein_height[by0:by1, bx0:bx1][hit] = np.maximum(vein_height[by0:by1, bx0:bx1][hit], 0.45)

    def paint_pointed_leaf(base: tuple[float, float], ang: float, length: float, width: float, shade_val: float, seed_v: float) -> None:
        ca, sa = math.cos(ang), math.sin(ang)
        tip_x = base[0] + ca * length
        tip_y = base[1] + sa * length
        pad = max(length, width) + 10
        bx0 = max(0, int(min(base[0], tip_x) - width - 12))
        bx1 = min(res, int(max(base[0], tip_x) + width + 12))
        by0 = max(0, int(min(base[1], tip_y) - width - 12))
        by1 = min(res, int(max(base[1], tip_y) + width + 12))
        if bx1 <= bx0 or by1 <= by0:
            return
        gx = xx[by0:by1, bx0:bx1].astype(np.float32) - base[0]
        gy = yy[by0:by1, bx0:bx1].astype(np.float32) - base[1]
        u = (gx * ca + gy * sa) / max(1.0, length)  # 0 at stem, 1 at pointed drip-tip
        v = (-gx * sa + gy * ca) / max(1.0, width * 0.5)
        # Asymmetric curved tropical blade + sharp drip-tip taper
        curve_off = 0.14 * np.sin(np.clip(u, 0.0, 1.0) * math.pi) * (1.0 if seed_v > 0.5 else -1.0)
        vc = np.abs(v - curve_off)
        uc = np.clip(u, 0.0, 1.0)
        # Broad base swell around u=0.28, sharp taper toward tip u=1.0
        half_w = np.sin((uc ** 0.72) * math.pi) * ((1.0 - uc * 0.35) ** 0.65) * 1.05
        # Edge serration / organic waviness
        half_w *= (0.94 + 0.06 * np.sin(uc * 26.0))
        inside = (u >= 0.0) & (u <= 1.0) & (vc <= half_w)
        if not np.any(inside):
            return
        alpha[by0:by1, bx0:bx1][inside] = 1.0
        twig_mask[by0:by1, bx0:bx1][inside] = 0.0
        # Brighter toward outer leaf tip & subtle leaf-to-leaf variation
        lsh = np.clip(shade_val + uc * 0.24 - vc * 0.16, 0.0, 1.0)
        leaf_shade[by0:by1, bx0:bx1][inside] = lsh[inside]
        leaf_seed[by0:by1, bx0:bx1][inside] = seed_v
        # Raised midrib + angled lateral veins
        midrib = np.exp(-((vc / 0.09) ** 2)) * (1.0 - uc * 0.45)
        lat_v = (np.sin((uc * 14.0 - vc * 2.2) * math.pi) * 0.5 + 0.5) * 0.35
        vh = 0.25 + midrib * 0.45 + lat_v * 0.22
        vein_height[by0:by1, bx0:bx1][inside] = vh[inside]

    # Main central stem from bottom-center (512, 995) up to (502, 140)
    main_pts = [(512, 995), (522, 810), (506, 610), (518, 415), (504, 240), (512, 120)]
    for i in range(len(main_pts) - 1):
        paint_segment(main_pts[i], main_pts[i + 1], 11.0 - i * 1.4, 9.6 - i * 1.4)

    # Secondary side twigs branching out cleanly across the spray
    twig_branches = [
        ((518, 860), (245, 735), 7.5, 2.5),
        ((516, 820), (790, 695), 7.5, 2.5),
        ((508, 665), (175, 505), 7.0, 2.2),
        ((510, 615), (845, 455), 7.0, 2.2),
        ((515, 460), (225, 290), 6.2, 2.0),
        ((514, 420), (805, 265), 6.2, 2.0),
        ((506, 265), (330, 125), 5.0, 1.8),
        ((508, 240), (700, 115), 5.0, 1.8),
    ]
    rng = random.Random(2205)
    for b0, b1, r0, r1 in twig_branches:
        paint_segment(b0, b1, r0, r1)
        b_ang = math.atan2(b1[1] - b0[1], b1[0] - b0[0])
        for k in range(5):
            tk = 0.25 + (k / 4.0) * 0.72
            bx = b0[0] + (b1[0] - b0[0]) * tk
            by = b0[1] + (b1[1] - b0[1]) * tk
            for side in (-1.0, 1.0):
                if k == 4 and side < 0:
                    continue
                la = b_ang + side * rng.uniform(0.48, 0.92)
                llen = rng.uniform(118.0, 182.0) * (1.0 - 0.16 * tk)
                lwid = llen * rng.uniform(0.32, 0.42)
                paint_pointed_leaf((bx, by), la, llen, lwid, rng.uniform(0.25, 0.78), rng.random())
        # Terminal tip leaf
        paint_pointed_leaf(b1, b_ang + rng.uniform(-0.14, 0.14), rng.uniform(140.0, 185.0), 56.0, rng.uniform(0.45, 0.85), rng.random())

    # Apex crown leaves at top of main stem
    for da in (-0.55, 0.0, 0.55):
        paint_pointed_leaf((510, 130), -math.pi * 0.5 + da, rng.uniform(135.0, 175.0), 52.0, rng.uniform(0.50, 0.88), rng.random())

    # BaseColor: Dark damp jungle greens (#111e13 .. #263a21) + woody bark stem (#2a241c)
    col = np.zeros((res, res, 3), dtype=np.float32)
    g_mix = np.clip(leaf_shade * 0.72 + n_mac * 0.28 + (n_mic - 0.5) * 0.12, 0.0, 1.0)
    col[:, :, 0] = 15.0 + g_mix * 25.0 + leaf_seed * 4.0
    col[:, :, 1] = 28.0 + g_mix * 34.0
    col[:, :, 2] = 17.0 + g_mix * 16.0
    # Warm olive highlight along midrib & twigs
    is_tw = twig_mask > 0.5
    col[is_tw, 0] = 42.0 + n_mic[is_tw] * 14.0
    col[is_tw, 1] = 36.0 + n_mic[is_tw] * 12.0
    col[is_tw, 2] = 28.0 + n_mic[is_tw] * 10.0

    albedo_rgba = np.empty((res, res, 4), dtype=np.uint8)
    albedo_rgba[:, :, :3] = np.clip(col, 10, 92).astype(np.uint8)
    albedo_rgba[:, :, 3] = np.where(alpha > 0.5, 255, 0).astype(np.uint8)

    rough = 0.62 - leaf_shade * 0.10 + (n_mic - 0.5) * 0.12
    rough[is_tw] = 0.82
    rough_u8 = np.clip(rough * 255.0, 118, 232).astype(np.uint8)
    rough_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)
    norm_rgba = height_to_normal_rgba(vein_height + (n_mic - 0.5) * 0.08, strength=3.6)

    return {
        "base": save_numpy_image_png(albedo_rgba, ENV_TEX_DIR / "tex_jungle_leaf_spray_rgba.png", "sRGB", pack=True),
        "rough": save_numpy_image_png(rough_rgba, ENV_TEX_DIR / "tex_jungle_leaf_spray_roughness.png", "Non-Color", pack=True),
        "norm": save_numpy_image_png(norm_rgba, ENV_TEX_DIR / "tex_jungle_leaf_spray_normal.png", "Non-Color", pack=True),
    }


def make_alpha_clipped_foliage_mat(name: str, tex_set: dict[str, bpy.types.Image]) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    mat.blend_method = "CLIP"
    mat.alpha_threshold = 0.5
    mat.use_backface_culling = False
    mat.use_backface_culling_shadow = False

    nt = ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Metallic"].default_value = 0.0
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    ib = nt.nodes.new("ShaderNodeTexImage")
    ib.image = tex_set["base"]
    ib.extension = "CLIP"
    nt.links.new(tc.outputs["UV"], ib.inputs["Vector"])
    nt.links.new(ib.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ib.outputs["Alpha"], bsdf.inputs["Alpha"])

    ir = nt.nodes.new("ShaderNodeTexImage")
    ir.image = tex_set["rough"]
    nt.links.new(tc.outputs["UV"], ir.inputs["Vector"])
    nt.links.new(ir.outputs["Color"], bsdf.inputs["Roughness"])

    inm = nt.nodes.new("ShaderNodeTexImage")
    inm.image = tex_set["norm"]
    nt.links.new(tc.outputs["UV"], inm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = 0.95
    nt.links.new(inm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_pbr_mat_from_imgs(name: str, base_im: bpy.types.Image, rough_im: bpy.types.Image, norm_im: bpy.types.Image, uv_scale: float = 1.4, norm_str: float = 1.05) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = 0.02
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    ib = nt.nodes.new("ShaderNodeTexImage")
    ib.image = base_im
    nt.links.new(mp.outputs["Vector"], ib.inputs["Vector"])
    nt.links.new(ib.outputs["Color"], bsdf.inputs["Base Color"])

    ir = nt.nodes.new("ShaderNodeTexImage")
    ir.image = rough_im
    nt.links.new(mp.outputs["Vector"], ir.inputs["Vector"])
    nt.links.new(ir.outputs["Color"], bsdf.inputs["Roughness"])

    inm = nt.nodes.new("ShaderNodeTexImage")
    inm.image = norm_im
    nt.links.new(mp.outputs["Vector"], inm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = norm_str
    nt.links.new(inm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_flat_pbr_mat(name: str, rgba: tuple[float, float, float, float], rough: float = 0.88, metallic: float = 0.02) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


# ---------------------------------------------------------------------------
# BMesh Builders: Tapered Tubes, Curved Alpha-Clipped Foliage Sprays
# ---------------------------------------------------------------------------
def add_tube_tapered(
    bm: bmesh.types.BMesh,
    pts: list[Vector],
    radii: list[float],
    segs: int,
    mat_idx: int,
    noise_amp: float = 0.0,
    seed: float = 0.0,
    cap_top: bool = True,
) -> None:
    rings = []
    uv_l = bm.loops.layers.uv.verify()
    n_pts = len(pts)
    for i, (p, rad) in enumerate(zip(pts, radii)):
        tan = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == n_pts - 1 else (pts[i + 1] - pts[i - 1]).normalized())
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        binorm = tan.cross(up).normalized()
        norm = binorm.cross(tan).normalized()
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * math.tau
            r_eff = rad * (1.0 + noise_amp * math.sin(a * 3.0 + i * 1.4 + seed)) if noise_amp > 0.0 else rad
            ring.append(bm.verts.new(p + (binorm * math.cos(a) + norm * math.sin(a)) * r_eff))
        rings.append(ring)
    for i in range(n_pts - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = mat_idx
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            v0, v1 = i / float(max(1, n_pts - 1)), (i + 1) / float(max(1, n_pts - 1))
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv
    if cap_top and n_pts > 1:
        f_top = bm.faces.new(rings[-1])
        f_top.material_index = mat_idx


def add_curved_foliage_card(
    bm: bmesh.types.BMesh,
    anchor: Vector,
    yaw: float,
    pitch_deg: float,
    roll_deg: float,
    width: float,
    length: float,
    droop_z: float,
    mat_idx: int,
) -> None:
    """Add a 3x3 curved spray card rooted near twig base (u=0.5, v=0) extending outward along +X."""
    uv_l = bm.loops.layers.uv.verify()
    rot = Matrix.Rotation(yaw, 4, "Z") @ Matrix.Rotation(math.radians(pitch_deg), 4, "Y") @ Matrix.Rotation(math.radians(roll_deg), 4, "X")
    nx, ny = 3, 3
    grid = []
    for iy in range(ny + 1):
        tv = iy / float(ny)  # 0 at stem base, 1 at outer leaf tips
        row = []
        for ix in range(nx + 1):
            tu = ix / float(nx)
            lx = tv * length - 0.12 * length
            ly = (tu - 0.5) * width
            # Organic natural arch + slight cup cross-bend so it never reads as flat card!
            lz = math.sin(tv * math.pi) * (0.14 * length) - (tv ** 1.7) * droop_z - abs(tu - 0.5) * 0.18 * width
            p = anchor + (rot @ Vector((lx, ly, lz)))
            row.append(bm.verts.new(p))
        grid.append(row)
    for iy in range(ny):
        for ix in range(nx):
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = mat_idx
            u0, u1 = ix / float(nx), (ix + 1) / float(nx)
            v0, v1 = iy / float(ny), (iy + 1) / float(ny)
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv


def add_foliage_spray_hub(
    bm: bmesh.types.BMesh,
    hub: Vector,
    base_yaw: float,
    card_count: int,
    card_scale: float,
    mat_idx: int,
    rng: random.Random,
) -> None:
    """Place a burst of layered, tilted, crossed alpha-clipped tropical spray cards at a bough tip."""
    for ci in range(card_count):
        yaw = base_yaw + (ci / float(card_count)) * math.tau + rng.uniform(-0.35, 0.35)
        pitch = rng.uniform(-22.0, 28.0)
        roll = rng.uniform(-32.0, 32.0)
        w = rng.uniform(1.65, 2.25) * card_scale
        l = rng.uniform(1.85, 2.45) * card_scale
        droop = rng.uniform(0.32, 0.65) * card_scale
        off = Vector((rng.uniform(-0.22, 0.22), rng.uniform(-0.22, 0.22), rng.uniform(-0.14, 0.20)))
        add_curved_foliage_card(bm, hub + off, yaw, pitch, roll, w, l, droop, mat_idx)


def finalize_mesh_obj(obj: bpy.types.Object) -> None:
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.ops.object.transform_apply(location=False, rotation=True, scale=True)
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(obj.data)
    bm.free()
    min_z = min((v.co.z for v in obj.data.vertices), default=0.0)
    if abs(min_z) > 1e-5:
        for v in obj.data.vertices:
            v.co.z -= min_z
    for poly in obj.data.polygons:
        poly.use_smooth = True


def count_tris(obj: bpy.types.Object) -> int:
    deps = bpy.context.evaluated_depsgraph_get()
    eo = obj.evaluated_get(deps)
    m = eo.to_mesh()
    m.calc_loop_triangles()
    t = len(m.loop_triangles)
    eo.to_mesh_clear()
    return t


def get_dims(obj: bpy.types.Object) -> tuple[float, float, float]:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def export_glb(obj: bpy.types.Object, filepath: Path) -> None:
    orig = obj.location.copy()
    obj.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")

    def sel_tree(o: bpy.types.Object) -> None:
        o.select_set(True)
        for ch in o.children:
            sel_tree(ch)

    sel_tree(obj)
    bpy.context.view_layer.objects.active = obj
    bpy.ops.export_scene.gltf(
        filepath=str(filepath),
        export_format="GLB",
        use_selection=True,
        export_apply=True,
        export_materials="EXPORT",
        export_texcoords=True,
        export_image_format="AUTO",
    )
    obj.location = orig


# ---------------------------------------------------------------------------
# v2 Trees: Sharp Alpha-Clipped Foliage Sprays + Asymmetric Boughs + Lianas
# ---------------------------------------------------------------------------
def build_jungle_tree_tall_a_v2(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """11.5-12.5m Giant Buttress Jungle Tree v2 (sharp layered alpha-clipped foliage cards, zero spheres)."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    trunk_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((0.05, -0.04, 1.8)),
        Vector((0.02, 0.03, 3.6)),
        Vector((-0.06, 0.08, 5.5)),
        Vector((0.10, 0.04, 7.8)),
        Vector((0.04, -0.05, 10.2)),
    ]
    add_tube_tapered(bm, trunk_pts, [0.72, 0.50, 0.43, 0.36, 0.25, 0.12], segs=14, mat_idx=0, noise_amp=0.14, seed=1.1)

    for bi in range(5):
        ang = (bi / 5.0) * math.tau + 0.25
        ca, sa = math.cos(ang), math.sin(ang)
        pts_b = [
            Vector((ca * 0.36, sa * 0.36, 2.35)),
            Vector((ca * 0.68, sa * 0.68, 1.15)),
            Vector((ca * 1.22, sa * 1.22, 0.32)),
            Vector((ca * 1.60, sa * 1.60, 0.0)),
        ]
        add_tube_tapered(bm, pts_b, [0.22, 0.34, 0.25, 0.09], segs=8, mat_idx=0)

    # Coiled trunk lianas
    for off_a in (0.4, 3.2):
        v_pts, v_r = [], []
        for k in range(13):
            tk = k / 12.0
            zz = 2.1 + tk * 5.8
            ang = off_a + tk * math.tau * 1.6
            rt = 0.48 * (1.0 - tk * 0.34) + 0.06
            v_pts.append(Vector((math.cos(ang) * rt, math.sin(ang) * rt, zz)))
            v_r.append(0.036)
        add_tube_tapered(bm, v_pts, v_r, segs=5, mat_idx=0)

    # 6 Asymmetric primary boughs (>= 4.2m) -> each splits into 2 secondary branches + hanging aerial vines (Z >= 3.3m)
    rng = random.Random(3101)
    boughs = [
        (4.5, 0.25, 3.1, 6.1, 1.0),
        (5.3, 1.65, 3.4, 7.2, 1.05),
        (6.1, 2.85, 3.2, 8.1, 1.0),
        (6.9, 4.10, 3.0, 9.0, 0.95),
        (7.9, 5.35, 2.8, 9.9, 0.92),
        (9.1, 0.95, 2.4, 11.0, 0.88),
    ]
    for bz, bang, blen, top_z, sc in boughs:
        ca, sa = math.cos(bang), math.sin(bang)
        p0 = Vector((0.03, 0.0, bz))
        p1 = Vector((ca * blen * 0.52, sa * blen * 0.52, bz + (top_z - bz) * 0.52))
        p2 = Vector((ca * blen, sa * blen, top_z))
        add_tube_tapered(bm, [p0, p1, p2], [0.21, 0.13, 0.06], segs=7, mat_idx=0)
        add_foliage_spray_hub(bm, p2, bang, card_count=5, card_scale=sc * 1.05, mat_idx=1, rng=rng)

        # 2 Secondary fork branches spreading asymmetrically with spray clusters!
        for side in (-1.0, 1.0):
            sa2 = bang + side * rng.uniform(0.55, 0.85)
            l2 = blen * rng.uniform(0.45, 0.62)
            pf = p1 + Vector((math.cos(sa2) * l2, math.sin(sa2) * l2, rng.uniform(0.55, 1.15)))
            add_tube_tapered(bm, [p1, pf], [0.10, 0.04], segs=5, mat_idx=0)
            add_foliage_spray_hub(bm, pf, sa2, card_count=4, card_scale=sc * 0.90, mat_idx=1, rng=rng)

        # Short hanging aerial vine tendrils (always stopping cleanly above Z >= 3.35 m)
        vine_top = p1 + Vector((ca * 0.3, sa * 0.3, -0.05))
        vine_len = min(rng.uniform(1.4, 2.2), max(0.8, vine_top.z - 3.35))
        vmid = vine_top + Vector((rng.uniform(-0.15, 0.15), rng.uniform(-0.15, 0.15), -vine_len * 0.5))
        vbot = vine_top + Vector((rng.uniform(-0.2, 0.2), rng.uniform(-0.2, 0.2), -vine_len))
        add_tube_tapered(bm, [vine_top, vmid, vbot], [0.025, 0.022, 0.015], segs=4, mat_idx=0)

    # Crown apex spray (10.5 .. 12.2 m)
    add_foliage_spray_hub(bm, Vector((0.05, -0.05, 10.6)), 0.4, card_count=7, card_scale=1.12, mat_idx=1, rng=rng)

    mesh = bpy.data.meshes.new("JungleTreeTallA")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_tall_a", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf_clip"])
    finalize_mesh_obj(obj)
    return obj


def build_jungle_tree_tall_b_v2(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """9.5-11.0m Leaning Jungle Tree v2 (layered alpha-clipped foliage cards, asymmetric tiered boughs)."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    trunk_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((0.15, 0.05, 1.9)),
        Vector((0.44, 0.14, 4.0)),
        Vector((0.70, 0.20, 6.6)),
        Vector((0.88, 0.12, 9.0)),
    ]
    add_tube_tapered(bm, trunk_pts, [0.54, 0.36, 0.29, 0.21, 0.11], segs=12, mat_idx=0, noise_amp=0.14, seed=2.4)

    for bi in range(4):
        ang = (bi / 4.0) * math.tau + 0.55
        ca, sa = math.cos(ang), math.sin(ang)
        add_tube_tapered(
            bm,
            [Vector((ca * 0.28 + 0.08, sa * 0.28, 1.75)), Vector((ca * 0.58, sa * 0.58, 0.72)), Vector((ca * 1.10, sa * 1.10, 0.0))],
            [0.16, 0.22, 0.08],
            segs=7,
            mat_idx=0,
        )

    rng = random.Random(3202)
    boughs = [
        (4.1, 0.75, 2.7, 5.4, Vector((0.44, 0.14, 4.1)), 0.92),
        (5.1, 2.40, 2.9, 6.6, Vector((0.55, 0.16, 5.1)), 0.96),
        (6.2, 4.15, 2.8, 7.8, Vector((0.66, 0.18, 6.2)), 0.94),
        (7.4, 5.55, 2.5, 9.0, Vector((0.78, 0.15, 7.4)), 0.88),
        (8.4, 1.65, 2.2, 9.9, Vector((0.84, 0.13, 8.4)), 0.84),
    ]
    for bz, bang, blen, top_z, orig, sc in boughs:
        ca, sa = math.cos(bang), math.sin(bang)
        p1 = orig + Vector((ca * blen * 0.5, sa * blen * 0.5, (top_z - bz) * 0.52))
        p2 = orig + Vector((ca * blen, sa * blen, top_z - bz))
        add_tube_tapered(bm, [orig, p1, p2], [0.16, 0.10, 0.05], segs=6, mat_idx=0)
        add_foliage_spray_hub(bm, p2, bang, card_count=6, card_scale=sc, mat_idx=1, rng=rng)
        for side in (-1.0, 1.0):
            sa2 = bang + side * rng.uniform(0.55, 0.90)
            l2 = blen * rng.uniform(0.45, 0.60)
            pf = p1 + Vector((math.cos(sa2) * l2, math.sin(sa2) * l2, rng.uniform(0.45, 0.95)))
            add_tube_tapered(bm, [p1, pf], [0.09, 0.035], segs=5, mat_idx=0)
            add_foliage_spray_hub(bm, pf, sa2, card_count=5, card_scale=sc * 0.86, mat_idx=1, rng=rng)
        if p1.z > 4.6:
            vl = min(1.8, p1.z - 3.30)
            add_tube_tapered(bm, [p1, p1 + Vector((0.08, -0.08, -vl * 0.5)), p1 + Vector((0.12, -0.10, -vl))], [0.022, 0.018, 0.012], segs=4, mat_idx=0)

    add_foliage_spray_hub(bm, Vector((0.90, 0.12, 9.2)), 1.2, card_count=8, card_scale=1.05, mat_idx=1, rng=rng)

    mesh = bpy.data.meshes.new("JungleTreeTallB")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_tall_b", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf_clip"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# v2 Stump & Log: Asymmetric Crash-Sheared Wood Splinters + Muddy Charred Timber
# ---------------------------------------------------------------------------
def build_jungle_snapped_stump_v2(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """2.5-3.1m Asymmetric Impact-Sheared Tree Stump (jagged varied splinters + muddy/charred wood)."""
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    n_rings = 14
    n_seg = 30
    rings = []
    # Impact shear comes from -X -> +X, so +X rim breaks higher & pitches splinters toward +X!
    for iz in range(n_rings + 1):
        tz = iz / float(n_rings)
        zz = tz * 1.95
        rad_b = 0.68 - 0.15 * (tz ** 0.7) + 0.26 * ((1.0 - tz) ** 2.6)
        row = []
        for iseg in range(n_seg):
            a = (iseg / float(n_seg)) * math.tau
            fl = 1.0 + 0.24 * ((1.0 - tz) ** 2.0) * math.cos(a * 5.0 + 0.4)
            r_v = rad_b * fl * (1.0 + 0.09 * math.sin(a * 7.0 + tz * 3.0))
            vz = zz
            if iz == n_rings:
                # Diagonal impact fracture plane (low on -X ~1.65m, jagged high on +X ~2.35m)
                slope = 0.34 * math.cos(a) + 0.14 * math.sin(a * 2.0)
                jagged = 0.24 * math.sin(a * 5.0 + 0.7) + 0.14 * math.cos(a * 9.0)
                vz = 1.92 + slope + jagged
            row.append(bm.verts.new((math.cos(a) * r_v, math.sin(a) * r_v, vz)))
        rings.append(row)

    for iz in range(n_rings):
        for iseg in range(n_seg):
            isn = (iseg + 1) % n_seg
            f = bm.faces.new((rings[iz][iseg], rings[iz][isn], rings[iz + 1][isn], rings[iz + 1][iseg]))
            ang = (iseg / float(n_seg)) * math.tau
            f.material_index = 2 if (iz >= n_rings - 4 and math.cos(ang) > 0.10) else 0
            u0, u1 = iseg / float(n_seg), (iseg + 1) / float(n_seg)
            for lp, uv in zip(f.loops, [(u0, iz / float(n_rings)), (u1, iz / float(n_rings)), (u1, (iz + 1) / float(n_rings)), (u0, (iz + 1) / float(n_rings))]):
                lp[uv_l].uv = uv

    # Concave torn heartwood bowl inside top break (damp muddy brown #4b3f32)
    inner_ring = []
    for iseg in range(n_seg):
        v_out = rings[-1][iseg]
        inner_ring.append(bm.verts.new((v_out.co.x * 0.56, v_out.co.y * 0.56, v_out.co.z - 0.14)))
    for iseg in range(n_seg):
        isn = (iseg + 1) % n_seg
        f = bm.faces.new((rings[-1][iseg], rings[-1][isn], inner_ring[isn], inner_ring[iseg]))
        f.material_index = 1
    bowl_c = bm.verts.new((0.0, 0.0, 1.66))
    for iseg in range(n_seg):
        isn = (iseg + 1) % n_seg
        f = bm.faces.new((inner_ring[iseg], inner_ring[isn], bowl_c))
        f.material_index = 1

    # Asymmetric torn wood splinters of varied thickness, height & lean along crash force (+X)
    rng = random.Random(5512)
    splinters = [
        (0.15, 0.42, 0.98, 26.0, 0.095, 2),   # long charred splinter leaning forward
        (-0.35, 0.44, 0.76, 18.0, 0.080, 1),
        (0.62, 0.40, 1.12, 32.0, 0.110, 2),   # tallest sheared plank
        (1.18, 0.42, 0.52, 14.0, 0.070, 1),
        (2.45, 0.40, 0.34, -8.0, 0.065, 1),   # short stub on impact side
        (3.55, 0.41, 0.28, -5.0, 0.060, 1),
        (5.05, 0.42, 0.64, 16.0, 0.085, 1),
        (5.72, 0.43, 0.88, 24.0, 0.090, 2),
    ]
    for sa, r_off, h_sp, lean_deg, w_sp, mat_i in splinters:
        ca, sa_s = math.cos(sa), math.sin(sa)
        p0 = Vector((ca * r_off, sa_s * r_off, 1.68 + 0.22 * ca))
        lean_r = math.radians(lean_deg)
        dir_v = Vector((math.sin(lean_r), rng.uniform(-0.14, 0.14), math.cos(lean_r))).normalized()
        p1 = p0 + dir_v * (h_sp * 0.55)
        p2 = p0 + dir_v * h_sp
        # Irregular flat-edged splinter shard (4-sided plank tapering to ragged chisel tip!)
        tan_perp = Vector((-sa_s, ca, 0.0)).normalized()
        rad_perp = Vector((ca, sa_s, 0.0)).normalized()
        ring0 = [
            bm.verts.new(p0 - tan_perp * w_sp - rad_perp * (w_sp * 0.45)),
            bm.verts.new(p0 + tan_perp * w_sp - rad_perp * (w_sp * 0.45)),
            bm.verts.new(p0 + tan_perp * w_sp + rad_perp * (w_sp * 0.45)),
            bm.verts.new(p0 - tan_perp * w_sp + rad_perp * (w_sp * 0.45)),
        ]
        ring1 = [
            bm.verts.new(p1 - tan_perp * (w_sp * 0.65) - rad_perp * (w_sp * 0.28)),
            bm.verts.new(p1 + tan_perp * (w_sp * 0.65) - rad_perp * (w_sp * 0.28)),
            bm.verts.new(p1 + tan_perp * (w_sp * 0.65) + rad_perp * (w_sp * 0.28)),
            bm.verts.new(p1 - tan_perp * (w_sp * 0.65) + rad_perp * (w_sp * 0.28)),
        ]
        tip0 = bm.verts.new(p2 - tan_perp * (w_sp * 0.22))
        tip1 = bm.verts.new(p2 + tan_perp * (w_sp * 0.18) + Vector((0, 0, rng.uniform(-0.08, 0.08))))
        for q in range(4):
            qn = (q + 1) % 4
            bm.faces.new((ring0[q], ring0[qn], ring1[qn], ring1[q])).material_index = mat_i
        bm.faces.new((ring1[0], ring1[1], tip1, tip0)).material_index = mat_i
        bm.faces.new((ring1[2], ring1[3], tip0, tip1)).material_index = mat_i
        bm.faces.new((ring1[1], ring1[2], tip1)).material_index = mat_i
        bm.faces.new((ring1[3], ring1[0], tip0)).material_index = mat_i

    # Flared torn surface roots at base
    for ri in range(5):
        ra = (ri / 5.0) * math.tau + 0.2
        add_tube_tapered(bm, [Vector((math.cos(ra) * 0.55, math.sin(ra) * 0.55, 0.44)), Vector((math.cos(ra) * 1.18, math.sin(ra) * 1.18, 0.05))], [0.17, 0.05], segs=6, mat_idx=0)

    mesh = bpy.data.meshes.new("JungleTreeSnappedStump")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_snapped_stump", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["splinter"])
    obj.data.materials.append(mats["charred"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Helpers for Updating Fallen Log Wood Material & Rendering 2 Previews
# ---------------------------------------------------------------------------
def build_player_gauge(col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, 0.0, 0.62)) @ Matrix.Diagonal((0.46, 0.28, 1.24, 1.0)))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.255, matrix=Matrix.Translation((0.0, 0.0, 1.495)))
    m = bpy.data.meshes.new("GaugeMesh")
    bm.to_mesh(m)
    bm.free()
    obj = bpy.data.objects.new("PlayerGauge_175cm", m)
    link_to_collection(obj, col)
    min_z, max_z = min(v.co.z for v in obj.data.vertices), max(v.co.z for v in obj.data.vertices)
    sc = 1.75 / max(0.01, max_z - min_z)
    for v in obj.data.vertices:
        v.co.z = (v.co.z - min_z) * sc
    obj.data.materials.append(make_flat_pbr_mat("Mat_Gauge", (0.28, 0.64, 0.74, 1.0), rough=0.72))
    return obj


def load_png_topdown(filepath: Path) -> np.ndarray:
    im = bpy.data.images.load(str(filepath))
    w, h = im.size
    pix = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(pix)
    arr = np.clip(pix.reshape((h, w, 4)) * 255.0, 0, 255).astype(np.uint8)
    bpy.data.images.remove(im)
    return np.flipud(arr)


def point_cam(cam_obj: bpy.types.Object, target: Vector) -> None:
    cam_obj.rotation_euler = (target - cam_obj.location).to_track_quat("-Z", "Y").to_euler()


def import_glb_readonly(filepath: Path, target_col: bpy.types.Collection, name_prefix: str) -> bpy.types.Object:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(filepath))
    imported = [o for o in bpy.data.objects if o not in before]
    for o in imported:
        link_to_collection(o, target_col)
    roots = [o for o in imported if o.parent is None]
    target = roots[0] if roots else imported[0]
    target.name = name_prefix
    return target


def set_hierarchy_hide(obj: bpy.types.Object, hide: bool) -> None:
    obj.hide_render = hide
    for ch in obj.children:
        set_hierarchy_hide(ch, hide)


def make_linked_duplicate(src_root: bpy.types.Object, col: bpy.types.Collection, loc: tuple[float, float, float], rot_z_deg: float, scale_u: float = 1.0) -> bpy.types.Object:
    new_root = src_root.copy()
    link_to_collection(new_root, col)
    new_root.location = loc
    new_root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    new_root.scale = (scale_u, scale_u, scale_u)
    for ch in src_root.children:
        c2 = ch.copy()
        c2.parent = new_root
        link_to_collection(c2, col)
    return new_root


def get_hierarchy_stats(obj: bpy.types.Object) -> tuple[int, tuple[float, float, float]]:
    deps = bpy.context.evaluated_depsgraph_get()
    total_t = 0
    xs, ys, zs = [], [], []

    def walk(o: bpy.types.Object, xf: Matrix) -> None:
        nonlocal total_t
        cur = xf @ o.matrix_local
        if o.type == "MESH":
            eo = o.evaluated_get(deps)
            m = eo.to_mesh()
            m.calc_loop_triangles()
            total_t += len(m.loop_triangles)
            for v in m.vertices:
                w = cur @ v.co
                xs.append(w.x)
                ys.append(w.y)
                zs.append(w.z)
            eo.to_mesh_clear()
        for ch in o.children:
            walk(ch, cur)

    walk(obj, Matrix.Identity(4))
    return total_t, (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


def main() -> int:
    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER v2] Version: {bpy.app.version_string} | EEVEE: {eevee_id}")

    # Load existing bark texture read-only + build new crisp 1024x1024 Alpha-Clipped Foliage Spray texture
    bark_base = load_existing_image(ENV_TEX_DIR / "tex_jungle_bark_basecolor.png", "sRGB")
    bark_rough = load_existing_image(ENV_TEX_DIR / "tex_jungle_bark_roughness.png", "Non-Color")
    bark_norm = load_existing_image(ENV_TEX_DIR / "tex_jungle_bark_normal.png", "Non-Color")

    spray_tex = build_tropical_leaf_spray_textures()

    # Load existing 2048x2048 floor textures strictly read-only for diorama preview
    fl_base = load_existing_image(ENV_TEX_DIR / "jungle_mud_floor_albedo.png", "sRGB")
    fl_rough = load_existing_image(ENV_TEX_DIR / "jungle_mud_floor_roughness.png", "Non-Color")
    fl_norm = load_existing_image(ENV_TEX_DIR / "jungle_mud_floor_normal.png", "Non-Color")

    mats = {
        "bark": make_pbr_mat_from_imgs("Mat_JungleBark", bark_base, bark_rough, bark_norm, uv_scale=1.4, norm_str=1.05),
        "leaf_clip": make_alpha_clipped_foliage_mat("Mat_JungleFoliageClip", spray_tex),
        # Dull damp weathered grey-brown split timber (#453a2e - #584a3a) + charred soot (#151413)
        "splinter": make_flat_pbr_mat("Mat_SplinteredWoodMuddy", (0.072, 0.052, 0.036, 1.0), rough=0.90, metallic=0.0),
        "charred": make_flat_pbr_mat("Mat_CharredAvtur", (0.014, 0.013, 0.012, 1.0), rough=0.95, metallic=0.02),
        "floor": make_pbr_mat_from_imgs("Mat_JungleMudFloor", fl_base, fl_rough, fl_norm, uv_scale=1.0, norm_str=1.10),
    }

    v2_col = make_collection("JungleV2_Builds")
    tree_a = build_jungle_tree_tall_a_v2(mats, v2_col)
    tree_b = build_jungle_tree_tall_b_v2(mats, v2_col)
    stump = build_jungle_snapped_stump_v2(mats, v2_col)

    # Darken split wood material on existing fallen_log cleanly without regenerating shape!
    log_col = make_collection("FallenLogUpdate")
    fallen_log = import_glb_readonly(ENV_DIR / "jungle_fallen_log.glb", log_col, "jungle_fallen_log")
    for ch in ([fallen_log] + list(fallen_log.children)):
        if ch.type == "MESH":
            for mi, m in enumerate(ch.data.materials):
                if m and "Splinter" in m.name:
                    ch.data.materials[mi] = mats["splinter"]

    # Export ONLY the 4 target environment GLBs (touching ZERO other GLBs!)
    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== JUNGLE V2 POLISH EXPORT SUMMARY ===")
    for name, obj in [
        ("jungle_tree_tall_a", tree_a),
        ("jungle_tree_tall_b", tree_b),
        ("jungle_tree_snapped_stump", stump),
        ("jungle_fallen_log", fallen_log),
    ]:
        tr, dim = get_hierarchy_stats(obj)
        stats[name] = (tr, dim)
        out_p = ENV_DIR / f"{name}.glb"
        export_glb(obj, out_p)
        print(f"  [V2] {out_p.name:30s} | {tr:5d} tris | Dim=({dim[0]:.2f}m x {dim[1]:.2f}m x {dim[2]:.2f}m)")

    # Import untouched v1 environment kit GLBs strictly read-only for the 2 audit renders!
    ro_col = make_collection("UntouchedEnvKit_RO")
    untouched = {}
    for uname in [
        "jungle_tree_palm_canopy",
        "jungle_fern_cluster",
        "jungle_broadleaf_bush",
        "jungle_mossy_rock_a",
        "jungle_mossy_rock_b",
        "jungle_crash_skid_trail",
    ]:
        uo = import_glb_readonly(ENV_DIR / f"{uname}.glb", ro_col, uname)
        untouched[uname] = uo
        stats[uname] = get_hierarchy_stats(uo)

    # ------------------------------------------------------------------
    # RENDER 1: jungle_env_kit_sheet.png (5x2 Grid on #222428)
    # ------------------------------------------------------------------
    scene = bpy.context.scene
    scene.render.engine = eevee_id
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    sw = bpy.data.worlds.new("StudioWorld")
    scene.world = sw
    bg = ensure_node_tree(sw).nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.016, 0.017, 0.020, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    st_col = make_collection("StudioRig")
    key_d = bpy.data.lights.new("KeySun", type="SUN")
    key_d.energy = 3.2
    key_d.color = (1.0, 0.96, 0.90)
    key_o = bpy.data.objects.new("KeySun", key_d)
    key_o.rotation_euler = (math.radians(44.0), math.radians(-18.0), math.radians(34.0))
    link_to_collection(key_o, st_col)

    rim_d = bpy.data.lights.new("Rim", type="AREA")
    rim_d.energy = 700.0
    rim_d.size = 9.0
    rim_d.color = (0.72, 0.86, 1.0)
    rim_o = bpy.data.objects.new("Rim", rim_d)
    rim_o.location = (9.0, 12.0, 9.0)
    point_cam(rim_o, Vector((0.0, 0.0, 1.5)))
    link_to_collection(rim_o, st_col)

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 340.0
    fill_d.size = 10.0
    fill_d.color = (0.88, 0.92, 0.98)
    fill_o = bpy.data.objects.new("Fill", fill_d)
    fill_o.location = (-8.0, -10.0, 6.0)
    point_cam(fill_o, Vector((0.0, 0.0, 1.5)))
    link_to_collection(fill_o, st_col)

    bm_pad = bmesh.new()
    bmesh.ops.create_cone(bm_pad, cap_ends=True, cap_tris=False, segments=36, radius1=14.0, radius2=14.0, depth=0.04, matrix=Matrix.Translation((0.0, 0.0, -0.022)))
    m_pad = bpy.data.meshes.new("PadM")
    bm_pad.to_mesh(m_pad)
    bm_pad.free()
    pad_o = bpy.data.objects.new("StudioPad", m_pad)
    pad_o.data.materials.append(make_flat_pbr_mat("Mat_Pad", (0.022, 0.024, 0.028, 1.0), rough=0.92))
    link_to_collection(pad_o, st_col)

    gauge = build_player_gauge(st_col)
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 32.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    link_to_collection(cam_o, st_col)
    scene.camera = cam_o

    env_objs = {
        "jungle_tree_tall_a": tree_a,
        "jungle_tree_tall_b": tree_b,
        "jungle_tree_snapped_stump": stump,
        "jungle_fallen_log": fallen_log,
        **untouched,
    }
    for o in env_objs.values():
        set_hierarchy_hide(o, True)
        o.location = (0.0, 0.0, 0.0)

    tmp_f = ENV_PREV_DIR / "_tmp_v2.png"
    scene.render.resolution_x = 384
    scene.render.resolution_y = 540
    env_views = [
        ("jungle_tree_tall_a", "TREE TALL A V2", Vector((0.0, -18.5, 8.4)), Vector((0.0, 0.0, 5.8)), Vector((-4.0, -1.5, 0.0))),
        ("jungle_tree_tall_b", "TREE TALL B V2", Vector((0.0, -16.5, 7.6)), Vector((0.4, 0.0, 5.0)), Vector((-3.5, -1.4, 0.0))),
        ("jungle_tree_palm_canopy", "PALM CANOPY", Vector((0.0, -14.8, 6.8)), Vector((0.2, 0.0, 4.6)), Vector((-2.8, -1.2, 0.0))),
        ("jungle_tree_snapped_stump", "SNAPPED STUMP V2", Vector((1.6, -5.2, 2.7)), Vector((0.1, 0.0, 1.3)), Vector((-1.45, -0.5, 0.0))),
        ("jungle_fallen_log", "FALLEN LOG V2", Vector((0.0, -10.8, 4.6)), Vector((-0.4, 0.0, 0.55)), Vector((-3.5, -1.3, 0.0))),
        ("jungle_fern_cluster", "FERN CLUSTER", Vector((1.2, -3.2, 1.9)), Vector((0.0, 0.0, 0.48)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_broadleaf_bush", "BROADLEAF BUSH", Vector((1.4, -3.9, 2.3)), Vector((0.0, 0.0, 0.72)), Vector((-1.45, -0.6, 0.0))),
        ("jungle_mossy_rock_a", "MOSSY ROCK A", Vector((1.4, -3.6, 2.0)), Vector((0.0, 0.0, 0.55)), Vector((-1.35, -0.5, 0.0))),
        ("jungle_mossy_rock_b", "MOSSY ROCK B", Vector((1.2, -3.2, 1.8)), Vector((0.0, 0.0, 0.45)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_crash_skid_trail", "CRASH SKID TRAIL", Vector((7.5, -14.5, 9.2)), Vector((0.0, 0.0, 0.3)), Vector((-3.8, -2.0, 0.0))),
    ]
    sheet1 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    for idx, (k, label, cloc, ltgt, gloc) in enumerate(env_views):
        o = env_objs[k]
        set_hierarchy_hide(o, False)
        gauge.location = gloc
        cam_o.location = cloc
        point_cam(cam_o, ltgt)
        scene.render.filepath = str(tmp_f)
        bpy.ops.render.render(write_still=True)
        tile = load_png_topdown(tmp_f)
        gx, gy = (idx % 5) * 384, (idx // 5) * 540
        sheet1[gy : gy + 540, gx : gx + 384] = tile
        tr, (dx, dy, dz) = stats[k]
        draw_text_rgba(sheet1, gx + 10, gy + 10, f"{label} | {tr}T", (245, 225, 175, 255), scale=2)
        draw_text_rgba(sheet1, gx + 10, gy + 38, f"{dx:.1f}X{dy:.1f}X{dz:.1f}M", (175, 215, 235, 255), scale=2)
        set_hierarchy_hide(o, True)
    for gx in (384, 768, 1152, 1536):
        sheet1[:, gx - 1 : gx + 1] = (68, 74, 84, 255)
    sheet1[539:541, :] = (68, 74, 84, 255)
    p1 = ENV_PREV_DIR / "jungle_env_kit_sheet.png"
    save_numpy_image_png(sheet1, p1, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p1}")

    # ------------------------------------------------------------------
    # RENDER 2: area0_full_diorama_gamecam.png (Dense Jungle Backdrop + V2 Trees)
    # ------------------------------------------------------------------
    for o in list(st_col.objects):
        if o not in (cam_o, gauge):
            bpy.data.objects.remove(o, do_unlink=True)

    nw = bpy.data.worlds.new("NightJungleWorld")
    scene.world = nw
    nbg = ensure_node_tree(nw).nodes.get("Background")
    if nbg:
        nbg.inputs["Color"].default_value = (0.012, 0.020, 0.044, 1.0)
        nbg.inputs["Strength"].default_value = 0.80

    dio_col = make_collection("Area0_Diorama")
    moon_d = bpy.data.lights.new("MoonSun", type="SUN")
    moon_d.energy = 0.65
    moon_d.color = (0.34, 0.48, 0.84)
    moon_o = bpy.data.objects.new("MoonSun", moon_d)
    moon_o.rotation_euler = (math.radians(42.0), math.radians(-16.0), math.radians(30.0))
    link_to_collection(moon_o, dio_col)

    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=16, y_segments=16, size=60.0)
    uv_g = bm_g.loops.layers.uv.verify()
    for f in bm_g.faces:
        f.material_index = 0
        for lp in f.loops:
            lp[uv_g].uv = (lp.vert.co.x / 7.5, lp.vert.co.y / 7.5)
    mg = bpy.data.meshes.new("DioramaFloorMesh")
    bm_g.to_mesh(mg)
    bm_g.free()
    g_obj = bpy.data.objects.new("DioramaMudFloor", mg)
    g_obj.location = (0.0, 6.0, 0.0)
    g_obj.data.materials.append(mats["floor"])
    link_to_collection(g_obj, dio_col)

    c_fus = import_glb_readonly(C130_DIR / "c130_fuselage_cargo.glb", dio_col, "D_Fuselage")
    c_fus.location = (0.0, -18.2, 0.0)
    c_eng = import_glb_readonly(C130_DIR / "c130_turboprop_engine_debris.glb", dio_col, "D_Engine")
    c_eng.location = (0.0, -4.2, -0.05)
    c_eng.rotation_euler = (0.0, 0.0, math.radians(28.0))
    c_cok = import_glb_readonly(C130_DIR / "c130_cockpit_nose.glb", dio_col, "D_Cockpit")
    c_cok.location = (14.8, 0.5, -0.07)
    c_cok.rotation_euler = (0.0, 0.0, math.radians(22.0))
    c_wng = import_glb_readonly(C130_DIR / "c130_wing_high_broken.glb", dio_col, "D_Wing")
    c_wng.location = (-15.0, 0.8, 0.0)
    c_wng.rotation_euler = (0.0, 0.0, math.radians(135.0))

    c_pal = import_glb_readonly(C130_DIR / "c130_prop_cargo_pallet.glb", dio_col, "D_Pal1")
    c_pal.location = (4.6, -10.2, 0.0)
    c_pal.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    c_pal.scale = (0.95, 0.95, 0.95)
    make_linked_duplicate(c_pal, dio_col, (-14.6, -5.8, 0.0), 18.0, 1.05)
    make_linked_duplicate(c_pal, dio_col, (-13.8, 6.4, 0.0), -14.0, 0.95)

    c_chu = import_glb_readonly(C130_DIR / "c130_prop_parachute_pack.glb", dio_col, "D_Chute1")
    c_chu.location = (-5.2, -9.6, 0.0)
    c_chu.rotation_euler = (0.0, 0.0, math.radians(-38.0))
    make_linked_duplicate(c_chu, dio_col, (8.2, -5.8, 0.0), 42.0, 0.92)
    make_linked_duplicate(c_chu, dio_col, (-8.8, 4.6, 0.0), -115.0, 1.05)

    c_deb = import_glb_readonly(C130_DIR / "c130_prop_wreck_debris.glb", dio_col, "D_Debris1")
    c_deb.location = (4.2, -13.8, 0.0)
    c_deb.rotation_euler = (0.0, 0.0, math.radians(28.0))
    make_linked_duplicate(c_deb, dio_col, (-4.8, -1.8, 0.0), -52.0, 0.94)
    make_linked_duplicate(c_deb, dio_col, (5.6, 8.2, 0.0), -18.0, 1.08)

    # All 4 untouched Pickups read-only
    p_med = import_glb_readonly(PICKUP_DIR / "pickup_medkit_military.glb", dio_col, "D_PickMedkit")
    p_med.location = (-4.25, -10.45, 0.04)
    p_med.rotation_euler = (0.0, 0.0, math.radians(-22.0))
    p_amm = import_glb_readonly(PICKUP_DIR / "pickup_ammo_box_military.glb", dio_col, "D_PickAmmo1")
    p_amm.location = (3.75, -11.20, 0.0)
    p_amm.rotation_euler = (0.0, 0.0, math.radians(-18.0))
    make_linked_duplicate(p_amm, dio_col, (5.25, -11.35, 0.0), 28.0, 1.0)
    p_rev = import_glb_readonly(PICKUP_DIR / "pickup_revolver_military.glb", dio_col, "D_PickRevolver")
    p_rev.location = (9.8, -1.5, 0.0)
    p_rev.rotation_euler = (0.0, 0.0, math.radians(24.0))
    p_man = import_glb_readonly(PICKUP_DIR / "pickup_manifest_dossier.glb", dio_col, "D_PickManifest")
    p_man.location = (-9.4, 3.2, 0.0)
    p_man.rotation_euler = (0.0, 0.0, math.radians(-16.0))

    skid = untouched["jungle_crash_skid_trail"]
    set_hierarchy_hide(skid, False)
    skid.location = (1.6, -2.5, 0.0)
    skid.rotation_euler = (0.0, 0.0, math.radians(-14.0))

    set_hierarchy_hide(stump, False)
    stump.location = (-8.5, -13.2, 0.0)
    stump.rotation_euler = (0.0, 0.0, math.radians(24.0))
    make_linked_duplicate(stump, dio_col, (8.6, 8.8, 0.0), -110.0, 0.92)

    set_hierarchy_hide(fallen_log, False)
    fallen_log.location = (-8.4, -8.5, 0.0)
    fallen_log.rotation_euler = (0.0, 0.0, math.radians(-68.0))
    make_linked_duplicate(fallen_log, dio_col, (7.6, -13.5, 0.0), 54.0, 0.95)
    make_linked_duplicate(fallen_log, dio_col, (-5.2, 12.2, 0.0), 22.0, 1.0)

    # Dense Tropical Jungle Perimeter & Deep Background Wall (v2 Tall A/B + Palm Canopy)
    rng_j = random.Random(7070)
    tree_protos = [tree_a, tree_b, untouched["jungle_tree_palm_canopy"]]
    for tp in tree_protos:
        set_hierarchy_hide(tp, False)
    tree_a.location = (-23.5, -8.0, 0.0)
    tree_b.location = (23.8, -6.5, 0.0)
    untouched["jungle_tree_palm_canopy"].location = (-21.0, 14.5, 0.0)

    tree_spots = [
        (-24.0, 4.0), (-23.0, 15.0), (-18.5, 20.5), (-11.5, 21.8), (11.5, 21.8), (18.5, 20.5), (23.5, 13.5), (24.5, 2.5),
        (-21.5, -16.5), (22.0, -15.5), (-29.0, -4.0), (-28.5, 10.0), (-26.0, 22.5), (-16.0, 27.5), (-7.0, 28.5),
        (7.5, 28.0), (16.5, 26.5), (26.5, 21.0), (29.5, 8.0), (29.0, -5.0),
        # Extra dense far background wall framing the night sky horizon:
        (-26.0, 30.0), (-19.5, 33.0), (-12.5, 31.5), (-5.5, 34.0), (0.8, 35.5), (6.5, 33.5), (13.0, 31.0), (20.5, 32.5), (27.0, 29.0),
        (-15.0, 39.0), (-7.5, 41.0), (0.5, 42.0), (8.5, 40.5), (16.5, 38.0), (-23.5, 37.5), (24.0, 37.0),
    ]
    for tx, ty in tree_spots:
        proto = tree_protos[rng_j.randrange(len(tree_protos))]
        make_linked_duplicate(proto, dio_col, (tx, ty, 0.0), rng_j.uniform(0.0, 360.0), rng_j.uniform(0.88, 1.18))

    bush_p = untouched["jungle_broadleaf_bush"]
    fern_p = untouched["jungle_fern_cluster"]
    rocka_p = untouched["jungle_mossy_rock_a"]
    rockb_p = untouched["jungle_mossy_rock_b"]
    for uo in (bush_p, fern_p, rocka_p, rockb_p):
        set_hierarchy_hide(uo, False)
    bush_p.location = (-21.8, -4.2, 0.0)
    fern_p.location = (-7.5, -12.0, 0.0)
    rocka_p.location = (-10.5, 14.5, 0.0)
    rockb_p.location = (8.8, 13.5, 0.0)

    for bx, by in [(-22.0, 8.5), (-19.5, 16.5), (-14.5, 20.5), (-9.5, 21.5), (9.5, 21.5), (14.5, 20.2), (20.2, 15.5), (22.5, 5.5), (21.5, -10.5), (-20.8, -12.5)]:
        make_linked_duplicate(bush_p, dio_col, (bx, by, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.95, 1.30))
    for fx, fy in [(6.8, -11.5), (-6.2, -7.2), (-16.8, -7.2), (16.5, -8.5), (-12.0, 12.5), (11.5, 12.8), (-4.0, 19.5), (3.8, 19.5)]:
        make_linked_duplicate(fern_p, dio_col, (fx, fy, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))
    for rx, ry in [(-18.5, 10.5), (18.8, 10.2), (-5.8, 22.5), (6.2, 22.0)]:
        make_linked_duplicate(rocka_p if rx < 0 else rockb_p, dio_col, (rx, ry, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))

    gauge.hide_render = False
    gauge.location = (0.0, -17.6, 0.0)

    lights_spec = [
        ("CabRedS", "POINT", (0.0, -18.5, 2.75), (1.0, 0.16, 0.12), 180.0, 0.35),
        ("CabRedN", "POINT", (0.0, -14.2, 2.85), (1.0, 0.16, 0.12), 150.0, 0.35),
        ("EngFire", "POINT", (0.2, -4.1, 1.40), (1.0, 0.46, 0.14), 480.0, 0.45),
        ("CockpitBcn", "POINT", (14.9, 0.35, 1.85), (1.0, 0.14, 0.14), 280.0, 0.30),
        ("WingCold", "POINT", (-14.2, 0.6, 2.0), (0.58, 0.76, 1.0), 160.0, 0.55),
        ("TrailMoon", "POINT", (0.0, 22.0, 4.5), (0.52, 0.68, 0.92), 280.0, 0.8),
        ("MedLight", "POINT", (-4.25, -10.45, 0.55), (1.0, 0.92, 0.80), 24.0, 0.15),
        ("AmmoLight", "POINT", (4.4, -11.25, 0.60), (1.0, 0.86, 0.42), 26.0, 0.15),
        ("RevLight", "POINT", (9.8, -1.5, 0.55), (1.0, 0.78, 0.48), 22.0, 0.15),
        ("ManLight", "POINT", (-9.4, 3.2, 0.55), (0.85, 0.92, 1.0), 20.0, 0.15),
    ]
    for lname, ltype, lloc, lcol, lerg, lrad in lights_spec:
        ld = bpy.data.lights.new(lname, type=ltype)
        ld.color = lcol
        ld.energy = lerg
        ld.shadow_soft_size = lrad
        lo = bpy.data.objects.new(lname, ld)
        lo.location = lloc
        link_to_collection(lo, dio_col)

    fl_d = bpy.data.lights.new("PlayerFlashlight", type="SPOT")
    fl_d.energy = 680.0
    fl_d.color = (1.0, 0.95, 0.86)
    fl_d.spot_size = math.radians(48.0)
    fl_d.spot_blend = 0.42
    fl_o = bpy.data.objects.new("PlayerFlashlight", fl_d)
    fl_o.location = (0.2, -17.2, 1.15)
    point_cam(fl_o, Vector((1.2, -4.5, 0.8)))
    link_to_collection(fl_o, dio_col)

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    cam_d.lens = 28.0
    cam_o.location = (0.0, -30.0, 9.6)
    point_cam(cam_o, Vector((0.0, -2.5, 1.4)))

    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    dio_arr = load_png_topdown(tmp_f)
    if tmp_f.exists():
        tmp_f.unlink()

    draw_text_rgba(dio_arr, 22, 18, "AREA 0 FULL NIGHT DIORAMA V2 - ALPHA-CLIPPED JUNGLE + C-130 + 4 PICKUPS", (245, 225, 175, 255), scale=2)
    draw_text_rgba(dio_arr, 22, 52, "TREE TALL A/B V2 (CLIP LEAF SPRAYS) / SNAPPED STUMP V2 / DENSE BACKDROP & WET MUD FLOOR", (175, 218, 238, 255), scale=2)
    p3 = ENV_PREV_DIR / "area0_full_diorama_gamecam.png"
    save_numpy_image_png(dio_arr, p3, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p3}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
