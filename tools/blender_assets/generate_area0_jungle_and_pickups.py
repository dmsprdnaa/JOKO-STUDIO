#!/usr/bin/env python3
"""
Blender 5.3.1 Headless Generator:
  1) Modular Dark Tropical Jungle Environment Kit (`assets/models/env_tropical_jungle/`):
     - jungle_tree_tall_a.glb, jungle_tree_tall_b.glb, jungle_tree_palm_canopy.glb
     - jungle_tree_snapped_stump.glb, jungle_fallen_log.glb
     - jungle_fern_cluster.glb, jungle_broadleaf_bush.glb
     - jungle_mossy_rock_a.glb, jungle_mossy_rock_b.glb
     - jungle_crash_skid_trail.glb
  2) 2048x2048 Seamless Tileable Floor Textures (`env_tropical_jungle/textures/`):
     - jungle_mud_floor_albedo.png, jungle_mud_floor_roughness.png, jungle_mud_floor_normal.png
  3) Remaining 2 Military Pickups (`assets/models/area_0_pickups/`):
     - pickup_revolver_military.glb (~0.42 x 0.30 x 0.12 m)
     - pickup_manifest_dossier.glb (~0.38 x 0.30 x 0.06 m)
  4) 3 EEVEE 1920x1080 Audit Preview PNGs (`env_tropical_jungle/preview/`):
     - jungle_env_kit_sheet.png
     - pickup_revolver_manifest_sheet.png
     - area0_full_diorama_gamecam.png (Full Area 0 Night Diorama importing C-130 + all 4 pickups)

Strict Isolation:
  - ZERO modifications to Godot scenes, GDScripts, C-130 GLBs, or existing Medkit/Ammo GLBs.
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
PICKUP_TEX_DIR = PICKUP_DIR / "textures"
C130_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_c130_wreck"


# ---------------------------------------------------------------------------
# Minimal 5x7 Pixel Bitmap Font (for stencils & preview overlays without PIL)
# ---------------------------------------------------------------------------
FONT_5X7 = {
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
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
    "=": ["00000", "11111", "00000", "11111", "00000", "00000", "00000"],
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def stamp_bitmap_mask(mask: np.ndarray, x: int, y: int, text: str, scale: int = 5) -> None:
    h, w = mask.shape
    cx = x
    for ch in text.upper():
        glyph = FONT_5X7.get(ch, FONT_5X7[" "])
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    px0, py0 = cx + rx * scale, y + ry * scale
                    px1, py1 = min(w, px0 + scale), min(h, py0 + scale)
                    if 0 <= px0 < w and 0 <= py0 < h:
                        mask[max(0, py0):py1, max(0, px0):px1] = 1.0
        cx += 6 * scale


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
    """Periodic/seamless 2D FBM noise (tiles cleanly across U & V)."""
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


def value_noise_3d(p: Vector, freq: float, seed_off: float = 0.0) -> float:
    x = p.x * freq + seed_off
    y = p.y * freq + seed_off * 1.37
    z = p.z * freq + seed_off * 2.11
    return (math.sin(x * 1.7 + math.cos(y * 1.3)) + math.cos(y * 1.9 + math.sin(z * 1.5)) + math.sin(z * 2.1 + math.cos(x * 1.1))) / 3.0


def make_pbr_mat(name: str, tex_set: dict[str, bpy.types.Image], metallic: float = 0.05, uv_scale: float = 1.0, norm_str: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    ib = nt.nodes.new("ShaderNodeTexImage")
    ib.image = tex_set["base"]
    nt.links.new(mp.outputs["Vector"], ib.inputs["Vector"])
    nt.links.new(ib.outputs["Color"], bsdf.inputs["Base Color"])

    ir = nt.nodes.new("ShaderNodeTexImage")
    ir.image = tex_set["rough"]
    nt.links.new(mp.outputs["Vector"], ir.inputs["Vector"])
    nt.links.new(ir.outputs["Color"], bsdf.inputs["Roughness"])

    inm = nt.nodes.new("ShaderNodeTexImage")
    inm.image = tex_set["norm"]
    nt.links.new(mp.outputs["Vector"], inm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = norm_str
    nt.links.new(inm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_flat_pbr_mat(name: str, rgba: tuple[float, float, float, float], rough: float = 0.85, metallic: float = 0.04) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


# ---------------------------------------------------------------------------
# Texture Generators:
#   - 2048x2048 Tileable Jungle Mud Floor (saved standalone + used in Diorama)
#   - 1024x1024 Jungle Bark, Jungle Foliage, Volcanic Moss Rock
#   - 1024x1024 Revolver+Holster & Manifest Dossier
# ---------------------------------------------------------------------------
def build_jungle_floor_textures() -> dict[str, bpy.types.Image]:
    """Build 2048x2048 seamless tileable muddy tropical jungle floor maps."""
    ENV_TEX_DIR.mkdir(parents=True, exist_ok=True)
    res = 2048
    n_mac = fbm_noise_2d(res, 901, [(6, 0.50), (14, 0.34), (34, 0.16)])
    n_mic = fbm_noise_2d(res, 902, [(44, 0.45), (108, 0.35), (240, 0.20)])
    n_wet = fbm_noise_2d(res, 903, [(5, 0.55), (12, 0.30), (28, 0.15)])
    n_moss = fbm_noise_2d(res, 904, [(8, 0.50), (20, 0.32), (50, 0.18)])

    # Dark mud base (#181a15 .. #2c2a21)
    col = np.zeros((res, res, 3), dtype=np.float32)
    col[:, :, 0] = 28.0 + n_mac * 18.0 + (n_mic - 0.5) * 10.0
    col[:, :, 1] = 27.0 + n_mac * 16.0 + (n_mic - 0.5) * 9.0
    col[:, :, 2] = 22.0 + n_mac * 12.0 + (n_mic - 0.5) * 7.0
    h_map = 0.52 + (n_mac - 0.5) * 0.22 + (n_mic - 0.5) * 0.14

    # Dark olive moss / damp ground weed patches
    moss_amt = np.clip((n_moss - 0.56) * 2.4, 0.0, 0.78)
    col = col * (1.0 - moss_amt[:, :, None]) + np.array([34.0, 44.0, 26.0]) * moss_amt[:, :, None]

    # Seamless fallen tropical leaf litter & broken twigs (modulo wrapped across 2048!)
    rng = np.random.default_rng(9910)
    leaf_mask = np.zeros((res, res), dtype=np.float32)
    twig_mask = np.zeros((res, res), dtype=np.float32)
    for _ in range(950):
        lx, ly = int(rng.integers(0, res)), int(rng.integers(0, res))
        ang = float(rng.uniform(0.0, math.tau))
        ca, sa = math.cos(ang), math.sin(ang)
        rx = int(rng.integers(10, 24))
        ry = int(rng.integers(4, 9))
        for dy_l in range(-rx, rx + 1):
            for dx_l in range(-rx, rx + 1):
                u = dx_l * ca + dy_l * sa
                v = -dx_l * sa + dy_l * ca
                if (u / rx) ** 2 + (v / ry) ** 2 <= 1.0:
                    leaf_mask[(ly + dy_l) % res, (lx + dx_l) % res] = 1.0
    for _ in range(280):
        sx, sy = int(rng.integers(0, res)), int(rng.integers(0, res))
        ang = float(rng.uniform(0.0, math.tau))
        ca, sa = math.cos(ang), math.sin(ang)
        slen = int(rng.integers(24, 68))
        for k in range(slen):
            px, py = int(sx + ca * k) % res, int(sy + sa * k) % res
            twig_mask[py, px] = 1.0
            twig_mask[(py + 1) % res, px] = 1.0

    # Dead leaf palette muted brown-olive (#362e20 .. #282319)
    leaf_tone = np.zeros((res, res, 3), dtype=np.float32)
    leaf_tone[:, :, 0] = 44.0 + n_mic * 14.0
    leaf_tone[:, :, 1] = 38.0 + n_mic * 12.0
    leaf_tone[:, :, 2] = 26.0 + n_mic * 8.0
    col = col * (1.0 - leaf_mask[:, :, None] * 0.65) + leaf_tone * (leaf_mask[:, :, None] * 0.65)
    col = col * (1.0 - twig_mask[:, :, None] * 0.72) + np.array([38.0, 31.0, 23.0]) * (twig_mask[:, :, None] * 0.72)
    h_map += leaf_mask * 0.08 + twig_mask * 0.14

    # Wet mud puddles darken albedo slightly & drop roughness sharply (0.28..0.44)!
    puddle_mask = np.clip((n_wet - 0.56) * 3.4, 0.0, 1.0)
    col *= (1.0 - puddle_mask[:, :, None] * 0.28)
    h_map = h_map * (1.0 - puddle_mask * 0.75) + 0.34 * (puddle_mask * 0.75)

    albedo_u8 = np.empty((res, res, 4), dtype=np.uint8)
    albedo_u8[:, :, :3] = np.clip(col, 14, 72).astype(np.uint8)
    albedo_u8[:, :, 3] = 255

    rough = 0.87 + (n_mic - 0.5) * 0.10 + leaf_mask * 0.04
    rough = rough * (1.0 - puddle_mask) + (0.29 + (n_mic - 0.5) * 0.06) * puddle_mask
    rough_u8 = np.clip(rough * 255.0, 68, 246).astype(np.uint8)
    rough_u8_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)
    norm_u8 = height_to_normal_rgba(h_map, strength=4.8)

    return {
        "base": save_numpy_image_png(albedo_u8, ENV_TEX_DIR / "jungle_mud_floor_albedo.png", "sRGB", pack=True),
        "rough": save_numpy_image_png(rough_u8_rgba, ENV_TEX_DIR / "jungle_mud_floor_roughness.png", "Non-Color", pack=True),
        "norm": save_numpy_image_png(norm_u8, ENV_TEX_DIR / "jungle_mud_floor_normal.png", "Non-Color", pack=True),
    }


def build_jungle_prop_textures() -> dict[str, dict[str, bpy.types.Image]]:
    res = 1024
    n_mac = fbm_noise_2d(res, 921, [(6, 0.50), (16, 0.34), (40, 0.16)])
    n_mic = fbm_noise_2d(res, 922, [(36, 0.45), (96, 0.35), (210, 0.20)])
    n_str = fbm_noise_2d(res, 923, [(3, 0.30), (36, 0.70)])
    yy, xx = np.mgrid[0:res, 0:res]

    # 1) Dark mossy bark (#26241f .. #36332a + olive moss #25341f)
    furrow = np.sin((xx.astype(np.float32) / res) * math.tau * 26.0 + n_mac * 5.5) * 0.5 + 0.5
    bark_c = np.zeros((res, res, 3), dtype=np.float32)
    bark_c[:, :, 0] = 36.0 + furrow * 18.0 + (n_mic - 0.5) * 10.0
    bark_c[:, :, 1] = 34.0 + furrow * 16.0 + (n_mic - 0.5) * 10.0
    bark_c[:, :, 2] = 28.0 + furrow * 12.0 + (n_mic - 0.5) * 8.0
    moss_b = np.clip((n_mac - 0.54) * 2.5, 0.0, 0.78)
    bark_c = bark_c * (1.0 - moss_b[:, :, None]) + np.array([37.0, 52.0, 31.0]) * moss_b[:, :, None]
    bark_base = np.dstack([np.clip(bark_c, 16, 86).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    bark_r = np.clip((0.76 - moss_b * 0.14 + (n_mic - 0.5) * 0.12) * 255.0, 130, 238).astype(np.uint8)
    bark_rough = np.stack([bark_r, bark_r, bark_r, np.full_like(bark_r, 255)], axis=-1)
    bark_norm = height_to_normal_rgba(0.5 + furrow * 0.25 + (n_mic - 0.5) * 0.14, strength=4.8)

    # 2) Deep Tropical Leaf (#162618 .. #243822) with central midrib & damp sheen (rough 0.55-0.75)
    leaf_c = np.zeros((res, res, 3), dtype=np.float32)
    leaf_c[:, :, 0] = 20.0 + n_mac * 16.0 + (n_mic - 0.5) * 8.0
    leaf_c[:, :, 1] = 36.0 + n_mac * 22.0 + (n_mic - 0.5) * 10.0
    leaf_c[:, :, 2] = 22.0 + n_mac * 12.0 + (n_mic - 0.5) * 6.0
    vein = np.exp(-((np.abs(xx - 512) / 14.0) ** 2))
    diag_v = np.sin(((yy + np.abs(xx - 512) * 0.65) / res) * math.tau * 22.0) * 0.5 + 0.5
    leaf_c *= (0.86 + 0.16 * diag_v[:, :, None])
    leaf_c = leaf_c * (1.0 - vein[:, :, None] * 0.25) + np.array([38.0, 56.0, 32.0]) * (vein[:, :, None] * 0.25)
    leaf_base = np.dstack([np.clip(leaf_c, 12, 82).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    leaf_r = np.clip((0.62 + (n_mic - 0.5) * 0.14 - vein * 0.08) * 255.0, 125, 215).astype(np.uint8)
    leaf_rough = np.stack([leaf_r, leaf_r, leaf_r, np.full_like(leaf_r, 255)], axis=-1)
    leaf_norm = height_to_normal_rgba(0.5 + diag_v * 0.14 + vein * 0.22, strength=3.6)

    # 3) Mossy Volcanic Rock (dark basalt + thick damp olive moss)
    rock_c = np.zeros((res, res, 3), dtype=np.float32)
    rock_c[:, :, 0] = 34.0 + n_mac * 18.0 + (n_mic - 0.5) * 14.0
    rock_c[:, :, 1] = 36.0 + n_mac * 18.0 + (n_mic - 0.5) * 14.0
    rock_c[:, :, 2] = 38.0 + n_mac * 18.0 + (n_mic - 0.5) * 14.0
    moss_r = np.clip((n_str - 0.52) * 2.4, 0.0, 0.85)
    rock_c = rock_c * (1.0 - moss_r[:, :, None]) + np.array([36.0, 52.0, 29.0]) * moss_r[:, :, None]
    rock_base = np.dstack([np.clip(rock_c, 18, 92).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    rk_r = np.clip((0.68 + (n_mic - 0.5) * 0.18 + moss_r * 0.12) * 255.0, 118, 235).astype(np.uint8)
    rock_rough = np.stack([rk_r, rk_r, rk_r, np.full_like(rk_r, 255)], axis=-1)
    rock_norm = height_to_normal_rgba(0.5 + (n_mac - 0.5) * 0.25 + (n_mic - 0.5) * 0.20, strength=4.8)

    return {
        "bark": {
            "base": save_numpy_image_png(bark_base, ENV_TEX_DIR / "tex_jungle_bark_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(bark_rough, ENV_TEX_DIR / "tex_jungle_bark_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(bark_norm, ENV_TEX_DIR / "tex_jungle_bark_normal.png", "Non-Color"),
        },
        "leaf": {
            "base": save_numpy_image_png(leaf_base, ENV_TEX_DIR / "tex_jungle_leaf_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(leaf_rough, ENV_TEX_DIR / "tex_jungle_leaf_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(leaf_norm, ENV_TEX_DIR / "tex_jungle_leaf_normal.png", "Non-Color"),
        },
        "rock": {
            "base": save_numpy_image_png(rock_base, ENV_TEX_DIR / "tex_jungle_rock_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(rock_rough, ENV_TEX_DIR / "tex_jungle_rock_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(rock_norm, ENV_TEX_DIR / "tex_jungle_rock_normal.png", "Non-Color"),
        },
    }


def build_revolver_manifest_textures() -> dict[str, dict[str, bpy.types.Image]]:
    PICKUP_TEX_DIR.mkdir(parents=True, exist_ok=True)
    res = 1024
    n_mac = fbm_noise_2d(res, 951, [(6, 0.50), (16, 0.34), (40, 0.16)])
    n_mic = fbm_noise_2d(res, 952, [(38, 0.45), (96, 0.35), (220, 0.20)])
    yy, xx = np.mgrid[0:res, 0:res]

    # 1) Gunmetal Steel & Holster Olive Canvas texture set
    # Top half v >= 0.52 (y < 491): Gunmetal Steel (#2c3035) with worn silver edge scratches
    # Bottom half v <= 0.48 (y > 532): Olive muddy holster canvas (#3d4631)
    gun_c = np.zeros((res, res, 3), dtype=np.float32)
    is_holster = yy >= 512
    gun_c[~is_holster, 0] = 43.0 + (n_mac[~is_holster] - 0.5) * 14.0 + (n_mic[~is_holster] - 0.5) * 10.0
    gun_c[~is_holster, 1] = 47.0 + (n_mac[~is_holster] - 0.5) * 14.0 + (n_mic[~is_holster] - 0.5) * 10.0
    gun_c[~is_holster, 2] = 52.0 + (n_mac[~is_holster] - 0.5) * 15.0 + (n_mic[~is_holster] - 0.5) * 10.0

    # Olive canvas weave on bottom half
    weave = (np.sin(xx.astype(np.float32) * 0.6) * np.cos(yy.astype(np.float32) * 0.6)) * 0.5 + 0.5
    gun_c[is_holster, 0] = 58.0 + n_mac[is_holster] * 16.0 + (weave[is_holster] - 0.5) * 12.0
    gun_c[is_holster, 1] = 68.0 + n_mac[is_holster] * 16.0 + (weave[is_holster] - 0.5) * 12.0
    gun_c[is_holster, 2] = 46.0 + n_mac[is_holster] * 12.0 + (weave[is_holster] - 0.5) * 8.0

    rng = np.random.default_rng(9555)
    scratches = np.zeros((res, res), dtype=np.float32)
    for _ in range(200):
        sx, sy = int(rng.integers(0, res)), int(rng.integers(0, 500))
        slen = int(rng.integers(14, 80))
        dx_s, dy_s = float(rng.uniform(-1.0, 1.0)), float(rng.uniform(-0.35, 0.35))
        for k in range(slen):
            px, py = int(sx + dx_s * k) % res, int(sy + dy_s * k) % 500
            scratches[py, px] = 1.0
    gun_c = gun_c * (1.0 - scratches[:, :, None] * 0.65) + np.array([128.0, 134.0, 140.0]) * (scratches[:, :, None] * 0.65)
    mud_h = np.where(is_holster, np.clip((n_mac - 0.54) * 2.2, 0.0, 0.72), 0.0).astype(np.float32)
    gun_c = gun_c * (1.0 - mud_h[:, :, None]) + np.array([42.0, 34.0, 26.0]) * mud_h[:, :, None]

    gun_base = np.dstack([np.clip(gun_c, 16, 195).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    gun_rough_f = np.where(is_holster, 0.86 + mud_h * 0.08, 0.44 + (n_mic - 0.5) * 0.12 - scratches * 0.14)
    gun_r = np.clip(gun_rough_f * 255.0, 72, 244).astype(np.uint8)
    gun_rough = np.stack([gun_r, gun_r, gun_r, np.full_like(gun_r, 255)], axis=-1)
    gun_h = np.where(is_holster, 0.5 + weave * 0.18, 0.52 - scratches * 0.24)
    gun_norm = height_to_normal_rgba(gun_h, strength=3.8)

    # 2) Manifest Paper Dossier 1024x1024:
    # Off-white aged paper (#c8c0a8) + blurred manifest rows/tables + faded red CLASSIFIED/MANIFEST stamp + mud + dried blood smudge
    pap_c = np.zeros((res, res, 3), dtype=np.float32)
    pap_c[:, :, 0] = 196.0 + (n_mac - 0.5) * 22.0 + (n_mic - 0.5) * 12.0
    pap_c[:, :, 1] = 188.0 + (n_mac - 0.5) * 20.0 + (n_mic - 0.5) * 12.0
    pap_c[:, :, 2] = 162.0 + (n_mac - 0.5) * 18.0 + (n_mic - 0.5) * 10.0

    ink = np.zeros((res, res), dtype=np.float32)
    stamp_bitmap_mask(ink, 110, 110, "C-130 FLIGHT MANIFEST", scale=6)
    stamp_bitmap_mask(ink, 110, 180, "UNIT: TAC-04  CARGO: BIO", scale=5)
    # Printed table lines & simulated text rows
    ink[245:253, 100:910] = 1.0
    ink[845:853, 100:910] = 1.0
    for row_y in range(290, 820, 48):
        ink[row_y:row_y + 4, 110:900] = 0.45
        seg_w = int(rng.integers(240, 620))
        ink[row_y - 16:row_y - 8, 120:120 + seg_w] = 0.72
    pap_c = pap_c * (1.0 - ink[:, :, None] * 0.78) + np.array([38.0, 38.0, 36.0]) * (ink[:, :, None] * 0.78)

    # Faded Red CLASSIFIED / MANIFEST Stamp angled slightly in upper-right area
    red_st = np.zeros((res, res), dtype=np.float32)
    stamp_bitmap_mask(red_st, 510, 300, "CLASSIFIED", scale=6)
    stamp_bitmap_mask(red_st, 535, 360, "MANIFEST", scale=6)
    # Border rectangle around red stamp
    red_st[280:290, 490:910] = 1.0
    red_st[412:422, 490:910] = 1.0
    red_st[280:422, 490:500] = 1.0
    red_st[280:422, 900:910] = 1.0
    red_st *= np.clip(0.85 - n_mic * 0.35, 0.25, 0.88)
    pap_c = pap_c * (1.0 - red_st[:, :, None]) + np.array([154.0, 36.0, 32.0]) * red_st[:, :, None]

    # Dried blood stain near bottom-right corner & mud along edges
    dist_blood = np.sqrt(((xx - 760) / 145.0) ** 2 + ((yy - 730) / 120.0) ** 2)
    blood_m = np.clip((1.0 - dist_blood + (n_mac - 0.5) * 0.55) * 1.4, 0.0, 0.72)
    pap_c = pap_c * (1.0 - blood_m[:, :, None]) + np.array([76.0, 22.0, 18.0]) * blood_m[:, :, None]

    edge_d = np.minimum(np.minimum(xx, res - xx), np.minimum(yy, res - yy))
    mud_p = np.clip(((95.0 - edge_d) / 95.0) * n_mac * 1.35 + np.clip((n_mac - 0.65) * 1.8, 0.0, 0.5), 0.0, 0.78)
    pap_c = pap_c * (1.0 - mud_p[:, :, None]) + np.array([58.0, 48.0, 36.0]) * mud_p[:, :, None]

    pap_base = np.dstack([np.clip(pap_c, 22, 222).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    pap_r = np.clip((0.86 + (n_mic - 0.5) * 0.10 - blood_m * 0.14) * 255.0, 145, 245).astype(np.uint8)
    pap_rough = np.stack([pap_r, pap_r, pap_r, np.full_like(pap_r, 255)], axis=-1)
    pap_norm = height_to_normal_rgba(0.5 + (n_mac - 0.5) * 0.16 + (n_mic - 0.5) * 0.08, strength=2.6)

    return {
        "gun_holster": {
            "base": save_numpy_image_png(gun_base, PICKUP_TEX_DIR / "tex_revolver_holster_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(gun_rough, PICKUP_TEX_DIR / "tex_revolver_holster_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(gun_norm, PICKUP_TEX_DIR / "tex_revolver_holster_normal.png", "Non-Color"),
        },
        "paper": {
            "base": save_numpy_image_png(pap_base, PICKUP_TEX_DIR / "tex_manifest_paper_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(pap_rough, PICKUP_TEX_DIR / "tex_manifest_paper_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(pap_norm, PICKUP_TEX_DIR / "tex_manifest_paper_normal.png", "Non-Color"),
        },
    }


# ---------------------------------------------------------------------------
# BMesh Modular Geometry Builders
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
            r_eff = rad
            if noise_amp > 0.0:
                r_eff *= (1.0 + noise_amp * math.sin(a * 3.0 + i * 1.4 + seed))
            co = p + (binorm * math.cos(a) + norm * math.sin(a)) * r_eff
            ring.append(bm.verts.new(co))
        rings.append(ring)
    for i in range(n_pts - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = mat_idx
            u0, u1 = s / float(segs), (s + 1) / float(segs)
            v0, v1 = i / float(max(1, n_pts - 1)), (i + 1) / float(max(1, n_pts - 1))
            uvs = [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]
            for lp, uv in zip(f.loops, uvs):
                lp[uv_l].uv = uv
    if cap_top and n_pts > 1:
        f_top = bm.faces.new(rings[-1])
        f_top.material_index = mat_idx


def add_foliage_cluster(
    bm: bmesh.types.BMesh,
    center: Vector,
    rad_xy: float,
    rad_z: float,
    mat_idx: int,
    seed: float,
    u_seg: int = 10,
    v_seg: int = 6,
) -> None:
    bm_t = bmesh.new()
    bmesh.ops.create_uvsphere(bm_t, u_segments=u_seg, v_segments=v_seg, radius=1.0)
    uv_l = bm_t.loops.layers.uv.verify()
    for v in bm_t.verts:
        d = 1.0 + 0.28 * value_noise_3d(v.co, 2.4, seed)
        v.co = Vector((center.x + v.co.x * rad_xy * d, center.y + v.co.y * rad_xy * d, center.z + v.co.z * rad_z * d))
    for f in bm_t.faces:
        f.material_index = mat_idx
        for lp in f.loops:
            lp[uv_l].uv = ((lp.vert.co.x - center.x) / max(0.2, rad_xy) * 0.4 + 0.5, (lp.vert.co.y - center.y) / max(0.2, rad_xy) * 0.4 + 0.5)
    tm = bpy.data.meshes.new("_fc")
    bm_t.to_mesh(tm)
    bm_t.free()
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)


def add_arched_frond(
    bm: bmesh.types.BMesh,
    root: Vector,
    yaw: float,
    pitch_start: float,
    length: float,
    width: float,
    droop: float,
    segs_l: int,
    mat_idx: int,
    midrib_dip: float = 0.04,
) -> None:
    """Build solid sculpted tropical frond/palm blade (no alpha blend!)."""
    uv_l = bm.loops.layers.uv.verify()
    rz = Matrix.Rotation(yaw, 4, "Z")
    rows = []
    for i in range(segs_l + 1):
        t = i / float(segs_l)
        dist = t * length
        # Arches out & droops gracefully under tropical leaf weight
        ang_p = pitch_start - droop * (t ** 1.45)
        cx = math.cos(ang_p) * dist
        cz = math.sin(ang_p) * dist * 0.72 + (t * (1.0 - t)) * length * 0.32
        w_t = width * math.sin(max(0.06, min(0.98, t)) * math.pi) ** 0.75
        # Serrated notch modulation for crisp palm/fern silhouette
        if segs_l >= 5 and (i % 2 == 1) and (0.15 < t < 0.90):
            w_t *= 0.66
        p_l = root + (rz @ Vector((cx, -w_t * 0.5, cz - w_t * midrib_dip)))
        p_m = root + (rz @ Vector((cx, 0.0, cz + w_t * midrib_dip * 0.8)))
        p_r = root + (rz @ Vector((cx, w_t * 0.5, cz - w_t * midrib_dip)))
        rows.append((bm.verts.new(p_l), bm.verts.new(p_m), bm.verts.new(p_r), t))
    for i in range(segs_l):
        l0, m0, r0, t0 = rows[i]
        l1, m1, r1, t1 = rows[i + 1]
        for q, uvs in [
            ((l0, m0, m1, l1), [(0.1, t0), (0.5, t0), (0.5, t1), (0.1, t1)]),
            ((m0, r0, r1, m1), [(0.5, t0), (0.9, t0), (0.9, t1), (0.5, t1)]),
        ]:
            f = bm.faces.new(q)
            f.material_index = mat_idx
            for lp, uv in zip(f.loops, uvs):
                lp[uv_l].uv = uv


def finalize_mesh_obj(obj: bpy.types.Object, auto_uv: bool = False) -> None:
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
    if auto_uv:
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
        bpy.ops.object.mode_set(mode="OBJECT")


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
    obj.select_set(True)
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
# Environment Assets 1-3: Buttress Jungle Trees & Tall Palm Canopy
# ---------------------------------------------------------------------------
def build_jungle_tree_tall_a(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """11.5-12.5m Giant Buttress Jungle Tree; canopy strictly > 4.2m height."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # Main trunk (0 -> 10.6 m)
    trunk_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((0.06, -0.04, 1.8)),
        Vector((0.02, 0.03, 3.4)),
        Vector((-0.05, 0.08, 5.2)),
        Vector((0.12, 0.04, 7.8)),
        Vector((0.04, -0.06, 10.4)),
    ]
    trunk_r = [0.70, 0.50, 0.44, 0.38, 0.28, 0.14]
    add_tube_tapered(bm, trunk_pts, trunk_r, segs=14, mat_idx=0, noise_amp=0.14, seed=1.1)

    # 5 Prominent Flared Buttress Roots (Akar Banir) gripping floor (0..2.3m height)
    for bi in range(5):
        ang = (bi / 5.0) * math.tau + 0.25
        ca, sa = math.cos(ang), math.sin(ang)
        pts_b = [
            Vector((ca * 0.36, sa * 0.36, 2.35)),
            Vector((ca * 0.65, sa * 0.65, 1.15)),
            Vector((ca * 1.18, sa * 1.18, 0.32)),
            Vector((ca * 1.58, sa * 1.58, 0.0)),
        ]
        add_tube_tapered(bm, pts_b, [0.22, 0.34, 0.26, 0.10], segs=8, mat_idx=0, cap_top=True)

    # 2 Coiled hanging jungle liana vines wrapping upper trunk
    for li, off_a in enumerate((0.4, 3.1)):
        v_pts, v_r = [], []
        for k in range(13):
            tk = k / 12.0
            zz = 2.0 + tk * 5.8
            ang = off_a + tk * math.tau * 1.6
            rad_t = 0.50 * (1.0 - tk * 0.35) + 0.06
            v_pts.append(Vector((math.cos(ang) * rad_t, math.sin(ang) * rad_t, zz)))
            v_r.append(0.036)
        add_tube_tapered(bm, v_pts, v_r, segs=5, mat_idx=0)

    # 5 High structural branches starting >= 4.4 m + dense multi-layered jagged canopy domes + outer frond tufts!
    branch_specs = [
        (4.8, 0.3, 2.7, 6.2),
        (5.6, 1.8, 3.0, 7.1),
        (6.4, 3.1, 2.9, 8.2),
        (7.2, 4.6, 2.6, 9.0),
        (8.6, 5.5, 2.2, 10.2),
    ]
    rng = random.Random(101)
    for bz, bang, blen, top_z in branch_specs:
        ca, sa = math.cos(bang), math.sin(bang)
        p0 = Vector((0.04, 0.0, bz))
        p1 = Vector((ca * blen * 0.52, sa * blen * 0.52, bz + (top_z - bz) * 0.55))
        p2 = Vector((ca * blen, sa * blen, top_z))
        add_tube_tapered(bm, [p0, p1, p2], [0.20, 0.13, 0.06], segs=7, mat_idx=0)
        add_foliage_cluster(bm, p2 + Vector((0, 0, 0.35)), 1.62, 0.95, 1, rng.uniform(0, 50), u_seg=11, v_seg=6)
        add_foliage_cluster(bm, p1 + Vector((ca * 0.4, sa * 0.4, 0.55)), 1.22, 0.78, 1, rng.uniform(0, 50), u_seg=10, v_seg=5)
        for ti in range(4):
            fyaw = bang + (ti - 1.5) * 0.85
            add_arched_frond(bm, p2 + Vector((0, 0, 0.1)), fyaw, math.radians(24.0), 1.55, 0.56, math.radians(48.0), segs_l=4, mat_idx=1)
    add_foliage_cluster(bm, Vector((0.1, -0.1, 10.8)), 2.15, 1.18, 1, 14.5, u_seg=12, v_seg=7)
    for ti in range(6):
        add_arched_frond(bm, Vector((0.1, -0.1, 10.4)), ti * (math.tau / 6.0), math.radians(30.0), 1.85, 0.62, math.radians(46.0), segs_l=4, mat_idx=1)

    mesh = bpy.data.meshes.new("JungleTreeTallA")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_tall_a", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf"])
    finalize_mesh_obj(obj)
    return obj


def build_jungle_tree_tall_b(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """9.5-10.5m Leaning Organic Jungle Tree with buttresses & tiered canopy > 3.9m."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    trunk_pts = [
        Vector((0.0, 0.0, 0.0)),
        Vector((0.14, 0.05, 1.8)),
        Vector((0.42, 0.14, 4.1)),
        Vector((0.68, 0.20, 6.7)),
        Vector((0.88, 0.12, 9.2)),
    ]
    add_tube_tapered(bm, trunk_pts, [0.54, 0.36, 0.29, 0.22, 0.12], segs=12, mat_idx=0, noise_amp=0.14, seed=2.4)

    for bi in range(4):
        ang = (bi / 4.0) * math.tau + 0.55
        ca, sa = math.cos(ang), math.sin(ang)
        pts_b = [
            Vector((ca * 0.28 + 0.08, sa * 0.28, 1.75)),
            Vector((ca * 0.58, sa * 0.58, 0.72)),
            Vector((ca * 1.08, sa * 1.08, 0.0)),
        ]
        add_tube_tapered(bm, pts_b, [0.16, 0.22, 0.08], segs=7, mat_idx=0)

    branch_specs = [
        (4.1, 0.8, 2.3, 5.2, Vector((0.42, 0.14, 4.1))),
        (5.0, 2.5, 2.5, 6.4, Vector((0.52, 0.16, 5.0))),
        (6.1, 4.2, 2.4, 7.6, Vector((0.64, 0.18, 6.1))),
        (7.4, 5.7, 2.0, 8.9, Vector((0.76, 0.15, 7.4))),
    ]
    rng = random.Random(202)
    for bz, bang, blen, top_z, orig in branch_specs:
        ca, sa = math.cos(bang), math.sin(bang)
        p1 = orig + Vector((ca * blen * 0.5, sa * blen * 0.5, (top_z - bz) * 0.55))
        p2 = orig + Vector((ca * blen, sa * blen, (top_z - bz)))
        add_tube_tapered(bm, [orig, p1, p2], [0.16, 0.10, 0.05], segs=7, mat_idx=0)
        add_foliage_cluster(bm, p2 + Vector((0, 0, 0.25)), 1.48, 0.88, 1, rng.uniform(0, 50), u_seg=11, v_seg=6)
        add_foliage_cluster(bm, p1 + Vector((0, 0, 0.45)), 1.12, 0.68, 1, rng.uniform(0, 50), u_seg=9, v_seg=5)
        for ti in range(4):
            add_arched_frond(bm, p2, bang + (ti - 1.5) * 0.85, math.radians(26.0), 1.45, 0.52, math.radians(46.0), segs_l=4, mat_idx=1)
    add_foliage_cluster(bm, Vector((0.92, 0.12, 9.4)), 1.90, 1.05, 1, 24.8, u_seg=12, v_seg=7)
    for ti in range(5):
        add_arched_frond(bm, Vector((0.92, 0.12, 9.1)), ti * (math.tau / 5.0), math.radians(28.0), 1.65, 0.56, math.radians(46.0), segs_l=4, mat_idx=1)

    mesh = bpy.data.meshes.new("JungleTreeTallB")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_tall_b", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf"])
    finalize_mesh_obj(obj)
    return obj


def build_jungle_tree_palm_canopy(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """8.5-9.5m Slender Curved Tropical Palm/Nibung with dense lush frond crown > 5.2m."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    t_pts, t_r = [], []
    n_seg = 22
    for i in range(n_seg + 1):
        t = i / float(n_seg)
        zz = t * 8.2
        xx = math.sin(t * 2.1) * 0.58 + (t ** 1.6) * 0.42
        yy = math.cos(t * 1.4) * 0.20 - 0.20
        rad = 0.28 * (1.0 - 0.48 * t) * (1.06 if (i % 2 == 0 and i > 1) else 0.94)
        t_pts.append(Vector((xx, yy, zz)))
        t_r.append(rad)
    add_tube_tapered(bm, t_pts, t_r, segs=12, mat_idx=0)
    crown = t_pts[-1]

    rng = random.Random(303)
    for fi in range(24):
        tier = fi % 3
        yaw = (fi / 24.0) * math.tau + rng.uniform(-0.12, 0.12)
        pitch_s = math.radians(44.0 - tier * 15.0)
        flen = rng.uniform(2.55, 3.30)
        fw = rng.uniform(0.74, 0.92)
        droop = math.radians(52.0 + tier * 12.0)
        add_arched_frond(bm, crown, yaw, pitch_s, flen, fw, droop, segs_l=10, mat_idx=1, midrib_dip=0.06)
    for di in range(5):
        add_arched_frond(bm, crown - Vector((0, 0, 0.22)), di * 1.25 + 0.4, math.radians(-12.0), 1.95, 0.62, math.radians(50.0), segs_l=8, mat_idx=0, midrib_dip=0.05)

    mesh = bpy.data.meshes.new("JungleTreePalmCanopy")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_tree_palm_canopy", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Environment Assets 4-5: Crash-Broken Stump & Fallen Mossy Log
# ---------------------------------------------------------------------------
def build_jungle_snapped_stump(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """2.5-2.9m Jagged Shattered Tree Stump sheared by C-130 impact + scorch mark."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    n_rings = 14
    n_seg = 28
    rings = []
    for iz in range(n_rings + 1):
        tz = iz / float(n_rings)
        zz = tz * 2.25
        rad_b = 0.66 - 0.14 * (tz ** 0.7) + 0.24 * ((1.0 - tz) ** 2.6)
        row = []
        for iseg in range(n_seg):
            a = (iseg / float(n_seg)) * math.tau
            fl = 1.0 + 0.22 * ((1.0 - tz) ** 2.0) * math.cos(a * 5.0)
            r_v = rad_b * fl * (1.0 + 0.08 * math.sin(a * 7.0 + tz * 3.0))
            vz = zz
            if iz == n_rings:
                tooth = 0.45 * abs(math.sin(a * 4.5 + 0.4)) + 0.28 * max(0.0, math.cos(a * 7.0))
                vz = 2.15 + tooth - (0.35 if math.cos(a) > 0 else 0.0)
            row.append(bm.verts.new((math.cos(a) * r_v, math.sin(a) * r_v, vz)))
        rings.append(row)

    uv_l = bm.loops.layers.uv.verify()
    for iz in range(n_rings):
        for iseg in range(n_seg):
            isn = (iseg + 1) % n_seg
            f = bm.faces.new((rings[iz][iseg], rings[iz][isn], rings[iz + 1][isn], rings[iz + 1][iseg]))
            ang = (iseg / float(n_seg)) * math.tau
            f.material_index = 2 if (iz >= n_rings - 4 and math.cos(ang) > 0.25) else 0
            u0, u1 = iseg / float(n_seg), (iseg + 1) / float(n_seg)
            for lp, uv in zip(f.loops, [(u0, iz / float(n_rings)), (u1, iz / float(n_rings)), (u1, (iz + 1) / float(n_rings)), (u0, (iz + 1) / float(n_rings))]):
                lp[uv_l].uv = uv
    heart = bm.verts.new((0.0, 0.0, 2.28))
    for iseg in range(n_seg):
        isn = (iseg + 1) % n_seg
        f = bm.faces.new((rings[-1][iseg], rings[-1][isn], heart))
        f.material_index = 1
    for sa in (0.3, 1.0, 1.8, 2.6, 3.4, 4.3, 5.2, 5.8):
        add_tube_tapered(bm, [Vector((math.cos(sa) * 0.28, math.sin(sa) * 0.28, 2.05)), Vector((math.cos(sa) * 0.44, math.sin(sa) * 0.44, 2.86))], [0.08, 0.014], segs=6, mat_idx=1)
    # Torn flared surface roots at base
    for ri in range(5):
        ra = (ri / 5.0) * math.tau + 0.2
        add_tube_tapered(bm, [Vector((math.cos(ra) * 0.55, math.sin(ra) * 0.55, 0.42)), Vector((math.cos(ra) * 1.15, math.sin(ra) * 1.15, 0.06))], [0.16, 0.05], segs=6, mat_idx=0)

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


def build_jungle_fallen_log(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """5.8m Fallen Mossy Jungle Trunk with uprooted rootball & small ferns on top."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    pts = [
        Vector((-2.6, 0.0, 0.46)),
        Vector((-1.95, 0.05, 0.45)),
        Vector((-1.3, 0.08, 0.44)),
        Vector((-0.55, 0.01, 0.42)),
        Vector((0.2, -0.05, 0.40)),
        Vector((0.9, 0.01, 0.38)),
        Vector((1.6, 0.06, 0.36)),
        Vector((2.25, 0.04, 0.34)),
        Vector((2.85, 0.02, 0.32)),
    ]
    add_tube_tapered(bm, pts, [0.46, 0.43, 0.40, 0.38, 0.37, 0.35, 0.33, 0.29, 0.26], segs=18, mat_idx=0, noise_amp=0.13, seed=4.2)

    for ri in range(10):
        ang = (ri / 10.0) * math.tau + 0.3
        p_mid = Vector((-2.85, math.cos(ang) * 0.55, max(0.14, 0.46 + math.sin(ang) * 0.42)))
        p_end = Vector((-3.30 - 0.35 * (ri % 2), math.cos(ang) * 0.90, max(0.05, 0.46 + math.sin(ang) * 0.65)))
        add_tube_tapered(bm, [Vector((-2.45, math.cos(ang) * 0.25, 0.46 + math.sin(ang) * 0.25)), p_mid, p_end], [0.16, 0.09, 0.03], segs=6, mat_idx=0)

    for sa in (0.4, 1.5, 2.7, 4.0, 5.2):
        add_tube_tapered(bm, [Vector((2.80, math.cos(sa) * 0.16, 0.32 + math.sin(sa) * 0.14)), Vector((3.24, math.cos(sa) * 0.22, 0.34 + math.sin(sa) * 0.18))], [0.06, 0.01], segs=5, mat_idx=2)
    for fx, fy, fz in [(-1.1, 0.06, 0.78), (0.05, -0.04, 0.74), (1.1, 0.04, 0.68)]:
        for fi in range(7):
            add_arched_frond(bm, Vector((fx, fy, fz)), fi * (math.tau / 7.0) + fx, math.radians(38.0), 0.64, 0.20, math.radians(48.0), segs_l=4, mat_idx=1)

    mesh = bpy.data.meshes.new("JungleFallenLog")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_fallen_log", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["bark"])
    obj.data.materials.append(mats["leaf"])
    obj.data.materials.append(mats["splinter"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Environment Assets 6-9: Fern Cluster, Broadleaf Bush, Mossy Rocks A & B
# ---------------------------------------------------------------------------
def build_jungle_fern_cluster(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    rng = random.Random(606)
    center = Vector((0.0, 0.0, 0.06))
    for fi in range(14):
        tier = fi % 2
        yaw = (fi / 14.0) * math.tau + rng.uniform(-0.18, 0.18)
        pitch = math.radians(48.0 if tier == 0 else 28.0)
        flen = rng.uniform(0.75, 1.05) if tier == 1 else rng.uniform(0.55, 0.80)
        fw = rng.uniform(0.24, 0.34)
        droop = math.radians(58.0 if tier == 1 else 42.0)
        add_arched_frond(bm, center, yaw, pitch, flen, fw, droop, segs_l=6, mat_idx=0, midrib_dip=0.05)
    mesh = bpy.data.meshes.new("JungleFernCluster")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_fern_cluster", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["leaf"])
    finalize_mesh_obj(obj)
    return obj


def build_jungle_broadleaf_bush(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    rng = random.Random(707)
    for li in range(20):
        tier = li % 3
        yaw = (li / 20.0) * math.tau + rng.uniform(-0.22, 0.22)
        pitch = math.radians(58.0 - tier * 14.0)
        flen = rng.uniform(0.95, 1.38)
        fw = rng.uniform(0.46, 0.68)
        droop = math.radians(46.0 + tier * 10.0)
        off_r = Vector((math.cos(yaw) * 0.16, math.sin(yaw) * 0.16, 0.08 + (2 - tier) * 0.12))
        add_arched_frond(bm, off_r, yaw, pitch, flen, fw, droop, segs_l=5, mat_idx=0, midrib_dip=0.07)
        if li % 2 == 0:
            add_tube_tapered(bm, [Vector((0, 0, 0.0)), off_r + Vector((math.cos(yaw) * 0.22, math.sin(yaw) * 0.22, 0.18))], [0.035, 0.022], segs=4, mat_idx=1)
    mesh = bpy.data.meshes.new("JungleBroadleafBush")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_broadleaf_bush", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["leaf"])
    obj.data.materials.append(mats["bark"])
    finalize_mesh_obj(obj)
    return obj


def build_mossy_rock(name: str, mats: dict[str, bpy.types.Material], col: bpy.types.Collection, dims: tuple[float, float, float], seed: float, double: bool = True) -> bpy.types.Object:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()
    bmesh.ops.create_icosphere(bm, subdivisions=3, radius=1.0)
    for v in bm.verts:
        d = 1.0 + 0.34 * value_noise_3d(v.co, 2.2, seed) + 0.14 * value_noise_3d(v.co, 4.8, seed + 5.0)
        v.co = Vector((v.co.x * dims[0] * 0.5 * d, v.co.y * dims[1] * 0.5 * d, max(-0.08, v.co.z * dims[2] * 0.55 * d + dims[2] * 0.32)))
    if double:
        bm2 = bmesh.new()
        bmesh.ops.create_icosphere(bm2, subdivisions=2, radius=1.0)
        for v in bm2.verts:
            d = 1.0 + 0.30 * value_noise_3d(v.co, 2.4, seed + 13.0)
            v.co = Vector((dims[0] * 0.36 + v.co.x * dims[0] * 0.28 * d, -dims[1] * 0.22 + v.co.y * dims[1] * 0.28 * d, max(-0.04, v.co.z * dims[2] * 0.35 * d + dims[2] * 0.20)))
        tm = bpy.data.meshes.new("_r2")
        bm2.to_mesh(tm)
        bm2.free()
        bm.from_mesh(tm)
        bpy.data.meshes.remove(tm)
    for f in bm.faces:
        f.material_index = 0
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["rock"])
    finalize_mesh_obj(obj, auto_uv=True)
    return obj


# ---------------------------------------------------------------------------
# Environment Asset 10: C-130 Crash Skid Trail (~17m L x 6.0m W, low walkable center)
# ---------------------------------------------------------------------------
def build_jungle_crash_skid_trail(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    uv_l = bm.loops.layers.uv.verify()

    nx, ny = 24, 38
    width = 6.0
    length = 17.2
    grid = []
    for iy in range(ny + 1):
        ty = iy / float(ny)
        py = -length * 0.5 + ty * length
        # Slight organic S-curve skid trace
        curve_x = 0.42 * math.sin(ty * math.pi * 1.15)
        end_fade = math.sin(ty * math.pi) ** 0.45
        row = []
        for ix in range(nx + 1):
            tx = ix / float(nx)
            s = (tx - 0.5) * 2.0  # -1 .. +1 across width
            px = curve_x + s * (width * 0.5)
            abs_s = abs(s)
            if abs_s <= 0.55:
                # Flat walkable gouged center trough (0.015 .. 0.04m) + tiny rut ripples
                pz = 0.018 + 0.016 * (abs_s / 0.55) + 0.012 * value_noise_3d(Vector((px, py, 0.0)), 1.8, 3.0)
            elif abs_s <= 0.86:
                # Churned mud side berms (~0.36 - 0.48 m peak)
                bt = math.sin(((abs_s - 0.55) / 0.31) * math.pi)
                pz = (0.36 + 0.14 * value_noise_3d(Vector((px, py, 0.0)), 1.5, 7.0)) * bt * end_fade + 0.02
            else:
                # Taper back flush to 0.0 at outer perimeter
                ot = (1.0 - abs_s) / 0.14
                pz = max(0.0, 0.04 * ot)
            row.append(bm.verts.new((px, py, max(0.0, pz))))
        grid.append(row)

    for iy in range(ny):
        for ix in range(nx):
            s = ((ix + 0.5) / nx - 0.5) * 2.0
            f = bm.faces.new((grid[iy][ix], grid[iy][ix + 1], grid[iy + 1][ix + 1], grid[iy + 1][ix]))
            f.material_index = 1 if abs(s) <= 0.46 else 0  # Scorched avtur center vs churned mud berms
            u0, u1 = ix / float(nx) * 2.0, (ix + 1) / float(nx) * 2.0
            v0, v1 = iy / float(ny) * 5.0, (iy + 1) / float(ny) * 5.0
            for lp, uv in zip(f.loops, [(u0, v0), (u1, v0), (u1, v1), (u0, v1)]):
                lp[uv_l].uv = uv

    # Snapped roots & broken limbs protruding along churned mud berms
    rng = random.Random(1010)
    for bi in range(12):
        ty = 0.10 + (bi / 11.0) * 0.80
        py = -length * 0.5 + ty * length
        side = -1.0 if bi % 2 == 0 else 1.0
        px = 0.42 * math.sin(ty * math.pi * 1.15) + side * rng.uniform(1.85, 2.45)
        ang = rng.uniform(-0.8, 0.8) + (0.0 if side > 0 else math.pi)
        add_tube_tapered(
            bm,
            [Vector((px, py, 0.16)), Vector((px + math.cos(ang) * 0.55, py + math.sin(ang) * 0.55, 0.34)), Vector((px + math.cos(ang) * 0.95, py + math.sin(ang) * 0.85, 0.28))],
            [0.08, 0.055, 0.02],
            segs=5,
            mat_idx=2,
        )

    mesh = bpy.data.meshes.new("JungleCrashSkidTrail")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("jungle_crash_skid_trail", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["floor"])
    obj.data.materials.append(mats["charred"])
    obj.data.materials.append(mats["bark"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Pickups 3 & 4: Revolver + Holster & Manifest Dossier
# ---------------------------------------------------------------------------
def add_uv_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    mat_idx: int,
    bevel_w: float = 0.004,
    rot: Matrix = Matrix.Identity(4),
    uv_rect: tuple[float, float, float, float] = (0.05, 0.55, 0.95, 0.95),
    uv_top: tuple[float, float, float, float] | None = None,
) -> None:
    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    for v in bm_t.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm_t, geom=bm_t.edges[:], offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
    bm_t.faces.ensure_lookup_table()
    bm_t.normal_update()
    uv_l = bm_t.loops.layers.uv.verify()
    hx, hy, hz = max(1e-4, size.x * 0.5), max(1e-4, size.y * 0.5), max(1e-4, size.z * 0.5)
    for f in bm_t.faces:
        f.material_index = mat_idx
        u0, v0, u1, v1 = uv_top if (uv_top is not None and f.normal.z > 0.7) else uv_rect
        for lp in f.loops:
            if abs(f.normal.z) >= max(abs(f.normal.x), abs(f.normal.y)):
                tx = (lp.vert.co.x / hx) * 0.5 + 0.5
                ty = (lp.vert.co.y / hy) * 0.5 + 0.5
            elif abs(f.normal.x) >= abs(f.normal.y):
                tx = (lp.vert.co.y / hy) * 0.5 + 0.5
                ty = (lp.vert.co.z / hz) * 0.5 + 0.5
            else:
                tx = (lp.vert.co.x / hx) * 0.5 + 0.5
                ty = (lp.vert.co.z / hz) * 0.5 + 0.5
            lp[uv_l].uv = (u0 + tx * (u1 - u0), v0 + ty * (v1 - v0))
    bmesh.ops.transform(bm_t, matrix=Matrix.Translation(center) @ rot, verts=bm_t.verts)
    tm = bpy.data.meshes.new("_ub")
    bm_t.to_mesh(tm)
    bm_t.free()
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)


def add_uv_cyl(bm: bmesh.types.BMesh, xf: Matrix, r1: float, r2: float, depth: float, segs: int, mat_idx: int, uv_pt: tuple[float, float] = (0.25, 0.75)) -> None:
    res = bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segs, radius1=r1, radius2=r2, depth=depth, matrix=xf)
    uv_l = bm.loops.layers.uv.verify()
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            for lp in f.loops:
                lp[uv_l].uv = uv_pt


def build_pickup_revolver(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """~0.42 x 0.30 x 0.12 m Heavy Tactical Revolver resting cleanly atop open olive holster + 3 brass rounds."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # Open olive tactical canvas holster pad seated neatly beneath the gun (-0.04, 0.02, 0.015)
    hol_uv = (0.08, 0.06, 0.92, 0.44)
    add_uv_box(bm, Vector((-0.03, 0.02, 0.014)), Vector((0.30, 0.22, 0.028)), 0, bevel_w=0.006, uv_rect=hol_uv, uv_top=hol_uv)
    add_uv_box(bm, Vector((-0.03, 0.13, 0.010)), Vector((0.24, 0.09, 0.014)), 0, bevel_w=0.003, rot=Matrix.Rotation(math.radians(-4.0), 4, "X"), uv_rect=hol_uv, uv_top=hol_uv)
    add_uv_box(bm, Vector((-0.08, 0.01, 0.030)), Vector((0.036, 0.21, 0.008)), 0, bevel_w=0.002, uv_rect=hol_uv)

    # Heavy Revolver elevated cleanly atop holster pad (Z = 0.048 m, tilted ~16 deg so barrel, cylinder & grip read clearly!)
    rev_m = Matrix.Translation((-0.01, 0.0, 0.056)) @ Matrix.Rotation(math.radians(18.0), 4, "Z") @ Matrix.Rotation(math.radians(74.0), 4, "X")
    gun_uv = (0.08, 0.56, 0.92, 0.94)
    add_uv_box(bm, Vector((-0.01, 0.0, 0.0)), Vector((0.088, 0.054, 0.028)), 0, bevel_w=0.004, rot=rev_m, uv_rect=gun_uv)
    add_uv_cyl(bm, rev_m @ Matrix.Translation((0.125, 0.012, 0.0)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"), 0.013, 0.012, 0.175, 10, 0, (0.4, 0.75))
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.175, 0.014, 0.016)), 0, bevel_w=0.002, rot=rev_m @ Matrix.Translation((0.125, 0.025, 0.0)), uv_rect=gun_uv)
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.018, 0.018, 0.012)), 0, bevel_w=0.002, rot=rev_m @ Matrix.Translation((0.20, 0.036, 0.0)), uv_rect=gun_uv)
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.145, 0.020, 0.020)), 0, bevel_w=0.003, rot=rev_m @ Matrix.Translation((0.11, -0.002, 0.0)), uv_rect=gun_uv)
    add_uv_cyl(bm, rev_m @ Matrix.Translation((0.005, 0.008, 0.0)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"), 0.027, 0.027, 0.056, 12, 0, (0.6, 0.8))
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.024, 0.016, 0.012)), 0, bevel_w=0.002, rot=rev_m @ Matrix.Translation((-0.052, 0.026, 0.0)) @ Matrix.Rotation(math.radians(-30.0), 4, "Z"), uv_rect=gun_uv)
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.048, 0.028, 0.010)), 0, bevel_w=0.002, rot=rev_m @ Matrix.Translation((-0.012, -0.036, 0.0)), uv_rect=gun_uv)
    add_uv_box(bm, Vector((0.0, 0.0, 0.0)), Vector((0.048, 0.112, 0.034)), 1, bevel_w=0.007, rot=rev_m @ Matrix.Translation((-0.078, -0.054, 0.0)) @ Matrix.Rotation(math.radians(-26.0), 4, "Z"), uv_rect=(0.2, 0.2, 0.8, 0.8))

    # 3 Brass .357 rounds lying neatly beside holster front-right on Z = 0
    for rloc, rrot in [
        (Vector((0.135, -0.095, 0.010)), math.radians(16.0)),
        (Vector((0.165, -0.055, 0.010)), math.radians(-24.0)),
        (Vector((0.145, 0.035, 0.010)), math.radians(48.0)),
    ]:
        rm = Matrix.Translation(rloc) @ Matrix.Rotation(rrot, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "Y")
        add_uv_cyl(bm, rm, 0.009, 0.0088, 0.042, 8, 2, (0.5, 0.5))
        add_uv_cyl(bm, rm @ Matrix.Translation((0, 0, 0.026)), 0.008, 0.003, 0.014, 8, 3, (0.5, 0.5))

    mesh = bpy.data.meshes.new("PickupRevolverMilitary")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("pickup_revolver_military", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["gun_holster"])  # 0
    obj.data.materials.append(mats["wood_grip"])    # 1
    obj.data.materials.append(mats["brass"])        # 2
    obj.data.materials.append(mats["copper_tip"])   # 3
    finalize_mesh_obj(obj)
    return obj


def build_pickup_manifest_dossier(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    """~0.38 x 0.30 x 0.06 m Military Flight Manifest Clipboard & Folder slightly ajar + red tape + tactical pen."""
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    add_uv_box(bm, Vector((0.0, 0.0, 0.009)), Vector((0.30, 0.37, 0.014)), 0, bevel_w=0.004, uv_rect=(0.08, 0.56, 0.92, 0.94))
    add_uv_box(bm, Vector((-0.02, -0.01, 0.018)), Vector((0.30, 0.36, 0.008)), 0, bevel_w=0.003, rot=Matrix.Rotation(math.radians(-4.5), 4, "Z") @ Matrix.Rotation(math.radians(-2.0), 4, "Y"), uv_rect=(0.08, 0.06, 0.92, 0.44))
    # Steel corner bumper guards on bottom of clipboard
    for cx in (-0.142, 0.142):
        add_uv_box(bm, Vector((cx, -0.175, 0.010)), Vector((0.032, 0.032, 0.018)), 2, bevel_w=0.003, uv_rect=(0.2, 0.6, 0.8, 0.9))

    p_rot = Matrix.Rotation(math.radians(3.0), 4, "Z")
    add_uv_box(bm, Vector((0.0, -0.01, 0.028)), Vector((0.255, 0.325, 0.010)), 1, bevel_w=0.002, rot=p_rot, uv_rect=(0.04, 0.04, 0.96, 0.96), uv_top=(0.03, 0.03, 0.97, 0.97))

    bm_p = bmesh.new()
    bmesh.ops.create_grid(bm_p, x_segments=16, y_segments=18, size=1.0)
    uv_p = bm_p.loops.layers.uv.verify()
    for v in bm_p.verts:
        nx, ny = v.co.x, v.co.y
        v.co.x = nx * 0.125
        v.co.y = ny * 0.160 - 0.01
        curl = max(0.0, (nx + 0.5) * (-ny + 0.3)) * 0.024
        v.co.z = 0.036 + curl + 0.003 * math.sin(nx * 5.0 + ny * 4.0)
    for f in bm_p.faces:
        f.material_index = 1
        for lp in f.loops:
            lp[uv_p].uv = ((lp.vert.co.x / 0.25) + 0.5, ((lp.vert.co.y + 0.01) / 0.32) + 0.5)
    bmesh.ops.transform(bm_p, matrix=Matrix.Rotation(math.radians(6.0), 4, "Z"), verts=bm_p.verts)
    tm = bpy.data.meshes.new("_mp")
    bm_p.to_mesh(tm)
    bm_p.free()
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)

    add_uv_box(bm, Vector((0.0, 0.155, 0.042)), Vector((0.125, 0.038, 0.022)), 2, bevel_w=0.004, uv_rect=(0.2, 0.6, 0.8, 0.9))
    add_uv_box(bm, Vector((0.0, 0.172, 0.052)), Vector((0.075, 0.022, 0.010)), 2, bevel_w=0.002, uv_rect=(0.2, 0.6, 0.8, 0.9))
    add_uv_box(bm, Vector((-0.095, -0.145, 0.038)), Vector((0.095, 0.022, 0.005)), 3, bevel_w=0.001, rot=Matrix.Rotation(math.radians(28.0), 4, "Z"))
    pen_m = Matrix.Translation((0.085, -0.02, 0.048)) @ Matrix.Rotation(math.radians(-26.0), 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "X")
    add_uv_cyl(bm, pen_m, 0.007, 0.007, 0.155, 10, 2, (0.5, 0.8))
    add_uv_cyl(bm, pen_m @ Matrix.Translation((0, 0, -0.085)), 0.007, 0.0015, 0.018, 10, 2, (0.5, 0.8))

    mesh = bpy.data.meshes.new("PickupManifestDossier")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("pickup_manifest_dossier", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["gun_holster"])
    obj.data.materials.append(mats["paper"])
    obj.data.materials.append(mats["chrome"])
    obj.data.materials.append(mats["red_seal"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Player 1.75m Reference Gauge & Preview Renderers (EEVEE 1920x1080)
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
    # Keep root/mesh cleanly parented or reparent into target collection
    mesh_objs = [o for o in imported if o.type == "MESH"]
    roots = [o for o in imported if o.parent is None]
    for o in imported:
        link_to_collection(o, target_col)
    if roots:
        roots[0].name = name_prefix
        return roots[0]
    mesh_objs[0].name = name_prefix
    return mesh_objs[0]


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


def render_previews(
    env_objs: dict[str, bpy.types.Object],
    pickup_objs: dict[str, bpy.types.Object],
    stats: dict[str, tuple[int, tuple[float, float, float]]],
    mats: dict[str, bpy.types.Material],
    eevee_id: str,
) -> None:
    ENV_PREV_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = eevee_id
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    # Studio World (#222428)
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
    rim_d.energy = 680.0
    rim_d.size = 9.0
    rim_d.color = (0.72, 0.86, 1.0)
    rim_o = bpy.data.objects.new("Rim", rim_d)
    rim_o.location = (9.0, 12.0, 9.0)
    point_cam(rim_o, Vector((0.0, 0.0, 1.5)))
    link_to_collection(rim_o, st_col)

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 320.0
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
    cam_d.lens = 35.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    link_to_collection(cam_o, st_col)
    scene.camera = cam_o

    all_created = {**env_objs, **pickup_objs}
    for o in all_created.values():
        o.hide_render = True
        o.location = (0.0, 0.0, 0.0)

    tmp_f = ENV_PREV_DIR / "_tmp.png"

    # ------------------------------------------------------------------
    # PREVIEW 1: jungle_env_kit_sheet.png (5x2 Grid, 384x540 per cell = 1920x1080)
    # ------------------------------------------------------------------
    scene.render.resolution_x = 384
    scene.render.resolution_y = 540
    cam_d.lens = 32.0
    env_views = [
        ("jungle_tree_tall_a", "TREE TALL A", Vector((0.0, -17.5, 8.2)), Vector((0.0, 0.0, 5.6)), Vector((-3.6, -1.5, 0.0))),
        ("jungle_tree_tall_b", "TREE TALL B", Vector((0.0, -15.5, 7.2)), Vector((0.4, 0.0, 4.8)), Vector((-3.2, -1.3, 0.0))),
        ("jungle_tree_palm_canopy", "PALM CANOPY", Vector((0.0, -14.8, 6.8)), Vector((0.2, 0.0, 4.6)), Vector((-2.8, -1.2, 0.0))),
        ("jungle_tree_snapped_stump", "SNAPPED STUMP", Vector((1.6, -4.8, 2.5)), Vector((0.0, 0.0, 1.2)), Vector((-1.35, -0.5, 0.0))),
        ("jungle_fallen_log", "FALLEN LOG", Vector((0.0, -10.8, 4.6)), Vector((-0.4, 0.0, 0.55)), Vector((-3.5, -1.3, 0.0))),
        ("jungle_fern_cluster", "FERN CLUSTER", Vector((1.2, -3.2, 1.9)), Vector((0.0, 0.0, 0.48)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_broadleaf_bush", "BROADLEAF BUSH", Vector((1.4, -3.9, 2.3)), Vector((0.0, 0.0, 0.72)), Vector((-1.45, -0.6, 0.0))),
        ("jungle_mossy_rock_a", "MOSSY ROCK A", Vector((1.4, -3.6, 2.0)), Vector((0.0, 0.0, 0.55)), Vector((-1.35, -0.5, 0.0))),
        ("jungle_mossy_rock_b", "MOSSY ROCK B", Vector((1.2, -3.2, 1.8)), Vector((0.0, 0.0, 0.45)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_crash_skid_trail", "CRASH SKID TRAIL", Vector((7.5, -14.5, 9.2)), Vector((0.0, 0.0, 0.3)), Vector((-3.8, -2.0, 0.0))),
    ]
    sheet1 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    for idx, (k, label, cloc, ltgt, gloc) in enumerate(env_views):
        o = env_objs[k]
        o.hide_render = False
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
        o.hide_render = True
    for gx in (384, 768, 1152, 1536):
        sheet1[:, gx - 1 : gx + 1] = (68, 74, 84, 255)
    sheet1[539:541, :] = (68, 74, 84, 255)
    p1 = ENV_PREV_DIR / "jungle_env_kit_sheet.png"
    save_numpy_image_png(sheet1, p1, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p1}")

    # ------------------------------------------------------------------
    # PREVIEW 2: pickup_revolver_manifest_sheet.png (Revolver + Manifest + All 4 Scale)
    # ------------------------------------------------------------------
    rim_d.energy = 110.0
    rim_d.size = 2.4
    fill_d.energy = 75.0
    fill_d.size = 2.6
    cam_d.lens = 42.0

    sheet2 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    gauge.hide_render = True
    # Col 1 (660x1080): Revolver + Holster
    scene.render.resolution_x = 660
    scene.render.resolution_y = 1080
    rev = pickup_objs["pickup_revolver_military"]
    rev.hide_render = False
    rev.location = (-0.03, 0.0, 0.0)
    rev.rotation_euler = (0.0, 0.0, math.radians(-16.0))
    cam_o.location = (0.02, -0.78, 0.56)
    point_cam(cam_o, Vector((0.02, 0.0, 0.04)))
    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    sheet2[:, 0:660] = load_png_topdown(tmp_f)
    rev.hide_render = True

    # Col 2 (660x1080): Manifest Dossier
    man = pickup_objs["pickup_manifest_dossier"]
    man.hide_render = False
    man.location = (0.0, 0.0, 0.0)
    man.rotation_euler = (0.0, 0.0, math.radians(12.0))
    cam_o.location = (-0.04, -0.54, 0.46)
    point_cam(cam_o, Vector((0.0, 0.0, 0.02)))
    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    sheet2[:, 660:1320] = load_png_topdown(tmp_f)
    man.hide_render = True

    # Col 3 (600x1080): All 4 Pickups side-by-side vs PlayerGauge_175cm!
    imp_col = make_collection("PickupsScaleImp")
    med_imp = import_glb_readonly(PICKUP_DIR / "pickup_medkit_military.glb", imp_col, "Imp_Medkit")
    amm_imp = import_glb_readonly(PICKUP_DIR / "pickup_ammo_box_military.glb", imp_col, "Imp_Ammo")
    rev.hide_render = False
    man.hide_render = False
    gauge.hide_render = False
    gauge.location = (-0.52, -0.20, 0.0)
    med_imp.location = (-0.12, 0.16, 0.0)
    amm_imp.location = (0.36, 0.16, 0.0)
    rev.location = (-0.10, -0.28, 0.0)
    man.location = (0.34, -0.28, 0.0)
    scene.render.resolution_x = 600
    scene.render.resolution_y = 1080
    cam_o.location = (0.0, -3.55, 1.85)
    point_cam(cam_o, Vector((0.0, 0.0, 0.85)))
    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    sheet2[:, 1320:1920] = load_png_topdown(tmp_f)

    sheet2[:, 659:661] = (68, 74, 84, 255)
    sheet2[:, 1319:1321] = (68, 74, 84, 255)
    r_tr, r_dim = stats["pickup_revolver_military"]
    m_tr, m_dim = stats["pickup_manifest_dossier"]
    draw_text_rgba(sheet2, 16, 16, f"REVOLVER + HOLSTER | {r_tr} TRIS", (245, 225, 175, 255), scale=2)
    draw_text_rgba(sheet2, 16, 48, f"DIM: {r_dim[0]:.2f}X{r_dim[1]:.2f}X{r_dim[2]:.2f}M", (175, 215, 235, 255), scale=2)
    draw_text_rgba(sheet2, 676, 16, f"MANIFEST DOSSIER | {m_tr} TRIS", (245, 225, 175, 255), scale=2)
    draw_text_rgba(sheet2, 676, 48, f"DIM: {m_dim[0]:.2f}X{m_dim[1]:.2f}X{m_dim[2]:.2f}M", (175, 215, 235, 255), scale=2)
    draw_text_rgba(sheet2, 1336, 16, "ALL 4 PICKUPS VS 1.75M", (225, 232, 240, 255), scale=2)
    p2 = ENV_PREV_DIR / "pickup_revolver_manifest_sheet.png"
    save_numpy_image_png(sheet2, p2, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p2}")

    # Clean temporary studio lights & pickup scale duplicates before Diorama
    for o in list(st_col.objects) + list(imp_col.objects):
        if o not in (cam_o, gauge):
            bpy.data.objects.remove(o, do_unlink=True)
    for o in all_created.values():
        o.hide_render = True

    # ------------------------------------------------------------------
    # PREVIEW 3: area0_full_diorama_gamecam.png (Full Area 0 Night Jungle Diorama!)
    # ------------------------------------------------------------------
    nw = bpy.data.worlds.new("NightJungleWorld")
    scene.world = nw
    nbg = ensure_node_tree(nw).nodes.get("Background")
    if nbg:
        nbg.inputs["Color"].default_value = (0.012, 0.020, 0.044, 1.0)
        nbg.inputs["Strength"].default_value = 0.80

    dio_col = make_collection("Area0_Diorama")
    moon_d = bpy.data.lights.new("MoonSun", type="SUN")
    moon_d.energy = 0.62
    moon_d.color = (0.34, 0.48, 0.84)
    moon_o = bpy.data.objects.new("MoonSun", moon_d)
    moon_o.rotation_euler = (math.radians(42.0), math.radians(-16.0), math.radians(30.0))
    link_to_collection(moon_o, dio_col)

    # 110x110m Ground plane textured with 2048x2048 seamless jungle_mud_floor
    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=16, y_segments=16, size=55.0)
    uv_g = bm_g.loops.layers.uv.verify()
    for f in bm_g.faces:
        f.material_index = 0
        for lp in f.loops:
            lp[uv_g].uv = (lp.vert.co.x / 7.5, lp.vert.co.y / 7.5)
    mg = bpy.data.meshes.new("DioramaFloorMesh")
    bm_g.to_mesh(mg)
    bm_g.free()
    g_obj = bpy.data.objects.new("DioramaMudFloor", mg)
    g_obj.location = (0.0, 5.0, 0.0)
    g_obj.data.materials.append(mats["floor"])
    link_to_collection(g_obj, dio_col)

    # Import all 7 C-130 Wreck GLBs (read-only) & place at exact Area 0 coordinates (Godot Y-up -> Blender Z-up, Z_bl = Y_gd, Y_bl = -Z_gd)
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

    c_pal_proto = import_glb_readonly(C130_DIR / "c130_prop_cargo_pallet.glb", dio_col, "D_Pal1")
    c_pal_proto.location = (4.6, -10.2, 0.0)
    c_pal_proto.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    c_pal_proto.scale = (0.95, 0.95, 0.95)
    make_linked_duplicate(c_pal_proto, dio_col, (-14.6, -5.8, 0.0), 18.0, 1.05)
    make_linked_duplicate(c_pal_proto, dio_col, (-13.8, 6.4, 0.0), -14.0, 0.95)

    c_chu_proto = import_glb_readonly(C130_DIR / "c130_prop_parachute_pack.glb", dio_col, "D_Chute1")
    c_chu_proto.location = (-5.2, -9.6, 0.0)
    c_chu_proto.rotation_euler = (0.0, 0.0, math.radians(-38.0))
    make_linked_duplicate(c_chu_proto, dio_col, (8.2, -5.8, 0.0), 42.0, 0.92)
    make_linked_duplicate(c_chu_proto, dio_col, (-8.8, 4.6, 0.0), -115.0, 1.05)

    c_deb_proto = import_glb_readonly(C130_DIR / "c130_prop_wreck_debris.glb", dio_col, "D_Debris1")
    c_deb_proto.location = (4.2, -13.8, 0.0)
    c_deb_proto.rotation_euler = (0.0, 0.0, math.radians(28.0))
    make_linked_duplicate(c_deb_proto, dio_col, (-4.8, -1.8, 0.0), -52.0, 0.94)
    make_linked_duplicate(c_deb_proto, dio_col, (5.6, 8.2, 0.0), -18.0, 1.08)

    # Place all 4 Military Pickups at exact Area 0 gameplay spots
    p_med = import_glb_readonly(PICKUP_DIR / "pickup_medkit_military.glb", dio_col, "D_PickMedkit")
    p_med.location = (-4.25, -10.45, 0.04)
    p_med.rotation_euler = (0.0, 0.0, math.radians(-22.0))
    p_amm = import_glb_readonly(PICKUP_DIR / "pickup_ammo_box_military.glb", dio_col, "D_PickAmmo1")
    p_amm.location = (3.75, -11.20, 0.0)
    p_amm.rotation_euler = (0.0, 0.0, math.radians(-18.0))
    make_linked_duplicate(p_amm, dio_col, (5.25, -11.35, 0.0), 28.0, 1.0)
    p_rev = pickup_objs["pickup_revolver_military"]
    p_rev.hide_render = False
    p_rev.location = (9.8, -1.5, 0.0)
    p_rev.rotation_euler = (0.0, 0.0, math.radians(24.0))
    p_man = pickup_objs["pickup_manifest_dossier"]
    p_man.hide_render = False
    p_man.location = (-9.4, 3.2, 0.0)
    p_man.rotation_euler = (0.0, 0.0, math.radians(-16.0))

    # Place Crash Skid Trail connecting Center Engine toward Cargo/North trail
    skid = env_objs["jungle_crash_skid_trail"]
    skid.hide_render = False
    skid.location = (1.6, -2.5, 0.0)
    skid.rotation_euler = (0.0, 0.0, math.radians(-14.0))

    # Place Crash-Broken Stumps & Fallen Logs along crash perimeter
    stump = env_objs["jungle_tree_snapped_stump"]
    stump.hide_render = False
    stump.location = (-8.5, -13.2, 0.0)
    stump.rotation_euler = (0.0, 0.0, math.radians(32.0))
    make_linked_duplicate(stump, dio_col, (8.6, 8.8, 0.0), -110.0, 0.92)

    flog = env_objs["jungle_fallen_log"]
    flog.hide_render = False
    flog.location = (-8.4, -8.5, 0.0)
    flog.rotation_euler = (0.0, 0.0, math.radians(-68.0))
    make_linked_duplicate(flog, dio_col, (7.6, -13.5, 0.0), 54.0, 0.95)
    make_linked_duplicate(flog, dio_col, (-5.2, 12.2, 0.0), 22.0, 1.0)

    # Surround West, North, East perimeter & far background with dense Tropical Jungle!
    rng_j = random.Random(4040)
    tree_protos = [env_objs["jungle_tree_tall_a"], env_objs["jungle_tree_tall_b"], env_objs["jungle_tree_palm_canopy"]]
    for tp in tree_protos:
        tp.hide_render = False
    env_objs["jungle_tree_tall_a"].location = (-23.5, -8.0, 0.0)
    env_objs["jungle_tree_tall_b"].location = (23.8, -6.5, 0.0)
    env_objs["jungle_tree_palm_canopy"].location = (-21.0, 14.5, 0.0)

    # Ring of outer perimeter & far vista jungle trees (excluding South camera corridor y < -18 & |x| < 18)
    tree_spots = [
        (-24.0, 4.0), (-23.0, 15.0), (-18.5, 20.5), (-11.5, 21.8), (11.5, 21.8), (18.5, 20.5), (23.5, 13.5), (24.5, 2.5),
        (-21.5, -16.5), (22.0, -15.5), (-29.0, -4.0), (-28.5, 10.0), (-26.0, 22.5), (-16.0, 28.0), (-6.5, 29.0),
        (7.2, 28.5), (16.5, 27.0), (26.5, 21.0), (29.5, 8.0), (29.0, -5.0),
        (-13.0, 35.0), (-3.5, 37.5), (5.5, 36.5), (14.5, 34.5), (-22.5, 32.0), (22.5, 32.0),
    ]
    for tx, ty in tree_spots:
        proto = tree_protos[rng_j.randrange(len(tree_protos))]
        make_linked_duplicate(proto, dio_col, (tx, ty, 0.0), rng_j.uniform(0.0, 360.0), rng_j.uniform(0.88, 1.18))

    # Undergrowth bushes, ferns & mossy rocks lining the perimeter & tree bases
    bush_p = env_objs["jungle_broadleaf_bush"]
    fern_p = env_objs["jungle_fern_cluster"]
    rocka_p = env_objs["jungle_mossy_rock_a"]
    rockb_p = env_objs["jungle_mossy_rock_b"]
    for uo in (bush_p, fern_p, rocka_p, rockb_p):
        uo.hide_render = False
    bush_p.location = (-21.8, -4.2, 0.0)
    fern_p.location = (-7.5, -12.0, 0.0)
    rocka_p.location = (-10.5, 14.5, 0.0)
    rockb_p.location = (8.8, 13.5, 0.0)

    for bx, by in [(-22.0, 8.5), (-19.5, 16.5), (-12.2, 19.5), (12.2, 19.5), (20.2, 15.5), (22.5, 5.5), (21.5, -10.5), (-20.8, -12.5)]:
        make_linked_duplicate(bush_p, dio_col, (bx, by, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.92, 1.25))
    for fx, fy in [(6.8, -11.5), (-6.2, -7.2), (-16.8, -7.2), (16.5, -8.5), (-12.0, 12.5), (11.5, 12.8), (-4.0, 19.5), (3.8, 19.5)]:
        make_linked_duplicate(fern_p, dio_col, (fx, fy, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))
    for rx, ry in [(-18.5, 10.5), (18.8, 10.2), (-5.8, 22.5), (6.2, 22.0)]:
        make_linked_duplicate(rocka_p if rx < 0 else rockb_p, dio_col, (rx, ry, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))

    # Player16 1.75m gauge standing inside Cargo Bay
    gauge.hide_render = False
    gauge.location = (0.0, -17.6, 0.0)

    # Full Horror Atmospheric Lighting (Cargo Red + Turboprop Fire + Cockpit Beacon + Wing Cold + Pickup Spots + Flashlight)
    lights_spec = [
        ("CabRedS", "POINT", (0.0, -18.5, 2.75), (1.0, 0.16, 0.12), 180.0, 0.35),
        ("CabRedN", "POINT", (0.0, -14.2, 2.85), (1.0, 0.16, 0.12), 150.0, 0.35),
        ("EngFire", "POINT", (0.2, -4.1, 1.40), (1.0, 0.46, 0.14), 480.0, 0.45),
        ("CockpitBcn", "POINT", (14.9, 0.35, 1.85), (1.0, 0.14, 0.14), 280.0, 0.30),
        ("WingCold", "POINT", (-14.2, 0.6, 2.0), (0.58, 0.76, 1.0), 160.0, 0.55),
        ("TrailMoon", "POINT", (0.0, 22.0, 4.5), (0.52, 0.68, 0.92), 260.0, 0.8),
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

    draw_text_rgba(dio_arr, 22, 18, "AREA 0 FULL NIGHT DIORAMA - C-130 + 4 PICKUPS + TROPICAL JUNGLE KIT", (245, 225, 175, 255), scale=2)
    draw_text_rgba(dio_arr, 22, 52, "CARGO BAY (MEDKIT L / AMMO R) / SKID TRAIL + TURBOPROP FIRE / COCKPIT + WING + BUTTRESS JUNGLE", (175, 218, 238, 255), scale=2)
    p3 = ENV_PREV_DIR / "area0_full_diorama_gamecam.png"
    save_numpy_image_png(dio_arr, p3, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p3}")


def main() -> int:
    ENV_DIR.mkdir(parents=True, exist_ok=True)
    ENV_TEX_DIR.mkdir(parents=True, exist_ok=True)
    ENV_PREV_DIR.mkdir(parents=True, exist_ok=True)
    PICKUP_DIR.mkdir(parents=True, exist_ok=True)
    for gd in (SCRIPT_DIR / ".gdignore", ENV_PREV_DIR / ".gdignore"):
        if not gd.exists():
            gd.write_text("", encoding="utf-8")

    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER] Version: {bpy.app.version_string} | EEVEE Engine: {eevee_id}")

    floor_tex = build_jungle_floor_textures()
    prop_tex = build_jungle_prop_textures()
    pick_tex = build_revolver_manifest_textures()

    env_mats = {
        "floor": make_pbr_mat("Mat_JungleMudFloor", floor_tex, metallic=0.02, uv_scale=1.0, norm_str=1.10),
        "bark": make_pbr_mat("Mat_JungleBark", prop_tex["bark"], metallic=0.02, uv_scale=1.4, norm_str=1.05),
        "leaf": make_pbr_mat("Mat_JungleFoliage", prop_tex["leaf"], metallic=0.02, uv_scale=1.0, norm_str=0.95),
        "rock": make_pbr_mat("Mat_JungleMossRock", prop_tex["rock"], metallic=0.05, uv_scale=1.4, norm_str=1.05),
        "splinter": make_flat_pbr_mat("Mat_SplinteredWood", (0.28, 0.21, 0.13, 1.0), rough=0.88, metallic=0.0),
        "charred": make_flat_pbr_mat("Mat_CharredAvtur", (0.018, 0.018, 0.017, 1.0), rough=0.94, metallic=0.02),
    }
    pick_mats = {
        "gun_holster": make_pbr_mat("Mat_RevolverHolster", pick_tex["gun_holster"], metallic=0.42, uv_scale=1.0, norm_str=0.95),
        "paper": make_pbr_mat("Mat_ManifestPaper", pick_tex["paper"], metallic=0.0, uv_scale=1.0, norm_str=0.80),
        "wood_grip": make_flat_pbr_mat("Mat_DarkGrip", (0.095, 0.062, 0.042, 1.0), rough=0.82, metallic=0.02),
        "brass": make_flat_pbr_mat("Mat_BrassShell", (0.56, 0.40, 0.14, 1.0), rough=0.30, metallic=0.88),
        "copper_tip": make_flat_pbr_mat("Mat_CopperTip", (0.46, 0.22, 0.11, 1.0), rough=0.34, metallic=0.84),
        "chrome": make_flat_pbr_mat("Mat_SteelClip", (0.36, 0.38, 0.40, 1.0), rough=0.36, metallic=0.84),
        "red_seal": make_flat_pbr_mat("Mat_RedSeal", (0.36, 0.06, 0.05, 1.0), rough=0.84, metallic=0.0),
    }

    env_col = make_collection("JungleEnvKit")
    pick_col = make_collection("NewPickups")

    env_objs = {
        "jungle_tree_tall_a": build_jungle_tree_tall_a(env_mats, env_col),
        "jungle_tree_tall_b": build_jungle_tree_tall_b(env_mats, env_col),
        "jungle_tree_palm_canopy": build_jungle_tree_palm_canopy(env_mats, env_col),
        "jungle_tree_snapped_stump": build_jungle_snapped_stump(env_mats, env_col),
        "jungle_fallen_log": build_jungle_fallen_log(env_mats, env_col),
        "jungle_fern_cluster": build_jungle_fern_cluster(env_mats, env_col),
        "jungle_broadleaf_bush": build_jungle_broadleaf_bush(env_mats, env_col),
        "jungle_mossy_rock_a": build_mossy_rock("jungle_mossy_rock_a", env_mats, env_col, (2.1, 1.7, 1.35), seed=5.5, double=True),
        "jungle_mossy_rock_b": build_mossy_rock("jungle_mossy_rock_b", env_mats, env_col, (1.6, 1.3, 0.95), seed=19.2, double=False),
        "jungle_crash_skid_trail": build_jungle_crash_skid_trail(env_mats, env_col),
    }
    pickup_objs = {
        "pickup_revolver_military": build_pickup_revolver(pick_mats, pick_col),
        "pickup_manifest_dossier": build_pickup_manifest_dossier(pick_mats, pick_col),
    }

    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== JUNGLE KIT & PICKUPS GLB EXPORT SUMMARY ===")
    for name, obj in env_objs.items():
        tr = count_tris(obj)
        dx, dy, dz = get_dims(obj)
        stats[name] = (tr, (dx, dy, dz))
        out_p = ENV_DIR / f"{name}.glb"
        export_glb(obj, out_p)
        print(f"  [ENV] {out_p.name:30s} | {tr:5d} tris | Dim=({dx:.2f}m x {dy:.2f}m x {dz:.2f}m)")

    for name, obj in pickup_objs.items():
        tr = count_tris(obj)
        dx, dy, dz = get_dims(obj)
        stats[name] = (tr, (dx, dy, dz))
        out_p = PICKUP_DIR / f"{name}.glb"
        export_glb(obj, out_p)
        print(f"  [PCK] {out_p.name:30s} | {tr:5d} tris | Dim=({dx:.2f}m x {dy:.2f}m x {dz:.2f}m)")

    # Save master kit .blend before diorama assembly
    blend_p = ENV_DIR / "area0_jungle_kit.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_p))
    print(f"[BLEND] Saved {blend_p}")

    render_previews(env_objs, pickup_objs, stats, env_mats, eevee_id)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
