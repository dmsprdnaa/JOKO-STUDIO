#!/usr/bin/env python3
"""
Blender 5.3.1 Headless Generator (v2 Polish Pass): Area 0 Crash Site Hero Plane Wreck Assets.
Creates 4 cohesive modular PBR-textured `.glb` assets + `.blend` + 2 EEVEE 1920x1080 audit previews.
Compatible strictly with Blender 4.2 - 5.3.x APIs (dynamic EEVEE detection, zero deprecation warnings,
pure `numpy` + `bpy.data.images` 2048x2048 PBR textures).

Outputs:
  - res://assets/models/area_0_wreck/plane_fuselage_split.glb
  - res://assets/models/area_0_wreck/plane_cockpit_wreck.glb
  - res://assets/models/area_0_wreck/plane_wing_broken.glb
  - res://assets/models/area_0_wreck/plane_engine_debris.glb
  - res://assets/models/area_0_wreck/area_0_plane_wreck.blend
  - res://assets/models/area_0_wreck/preview/area0_wreck_asset_sheet.png
  - res://assets/models/area_0_wreck/preview/area0_wreck_gamecam_preview.png
"""

import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
OUT_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_wreck"
TEX_DIR = OUT_DIR / "textures"
PREVIEW_DIR = OUT_DIR / "preview"


# ---------------------------------------------------------------------------
# Minimal 5x7 Pixel Bitmap Font (zero PIL dependency inside Blender Python)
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
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "=": ["00000", "11111", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def draw_text_rgba(buf: np.ndarray, x: int, y: int, text: str, col: tuple[int, int, int, int], scale: int = 2) -> None:
    h, w, _ = buf.shape
    text = text.upper()
    pad_x, pad_y = 8, 5
    tw = len(text) * 6 * scale + pad_x * 2
    th = 7 * scale + pad_y * 2
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + tw), min(h, y + th)
    buf[y0:y1, x0:x1, :3] = (buf[y0:y1, x0:x1, :3].astype(np.float32) * 0.25 + np.array([14, 16, 20]) * 0.75).astype(np.uint8)
    buf[y0:y1, x0:x0 + 2, :3] = (92, 102, 118)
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
# Blender 5.x Safe Helpers
# ---------------------------------------------------------------------------
def clear_scene() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_eevee_engine_id() -> str:
    enum_ids = [e.identifier for e in bpy.context.scene.render.bl_rna.properties["engine"].enum_items]
    for candidate in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "EEVEE"):
        if candidate in enum_ids:
            return candidate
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
    weight_sum = 0.0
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
        v00 = grid[y0, x0]
        v10 = grid[y0, x1]
        v01 = grid[y1, x0]
        v11 = grid[y1, x1]
        vx0 = v00 * (1.0 - tx) + v10 * tx
        vx1 = v01 * (1.0 - tx) + v11 * tx
        acc += (vx0 * (1.0 - ty) + vx1 * ty) * amp
        weight_sum += amp
    return np.clip(acc / max(1e-5, weight_sum), 0.0, 1.0)


def save_numpy_image_png(arr_u8: np.ndarray, filepath: Path, colorspace: str = "sRGB") -> bpy.types.Image:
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
    im.pack()
    return im


def height_to_normal_rgba(height_map: np.ndarray, strength: float = 4.5) -> np.ndarray:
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
# Crisp 2048x2048 PBR Textures (Sharp Seams, Rivets, Chipped Metal, Soot)
# ---------------------------------------------------------------------------
def build_pbr_texture_sets() -> dict[str, dict[str, bpy.types.Image]]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    res = 2048

    n_macro = fbm_noise_2d(res, 111, [(6, 0.50), (14, 0.32), (32, 0.18)])
    n_micro = fbm_noise_2d(res, 222, [(40, 0.45), (96, 0.35), (220, 0.20)])
    n_soot = fbm_noise_2d(res, 333, [(5, 0.48), (12, 0.34), (28, 0.18)])
    n_rust = fbm_noise_2d(res, 444, [(10, 0.46), (26, 0.34), (64, 0.20)])

    yy, xx = np.mgrid[0:res, 0:res]
    base_col = np.zeros((res, res, 3), dtype=np.float32)

    # Faded desaturated olive-grey aircraft paint (#565d58 .. #747870)
    base_col[:, :, 0] = 88.0 + n_macro * 22.0 + (n_micro - 0.5) * 14.0
    base_col[:, :, 1] = 94.0 + n_macro * 22.0 + (n_micro - 0.5) * 14.0
    base_col[:, :, 2] = 88.0 + n_macro * 19.0 + (n_micro - 0.5) * 12.0

    # Faded chipped identity stripe along V ~ [0.42 .. 0.50]
    stripe_mask = (yy >= int(res * 0.42)) & (yy <= int(res * 0.50))
    stripe_chip = ((n_rust < 0.58) & (n_micro > 0.22)).astype(np.float32)
    stripe_rgb = np.array([112.0, 48.0, 40.0], dtype=np.float32)
    base_col[stripe_mask] = (
        base_col[stripe_mask] * (1.0 - 0.78 * stripe_chip[stripe_mask, None])
        + stripe_rgb * (0.78 * stripe_chip[stripe_mask, None])
    )

    # Sharp Panel Seams (every 256px X, 512px Y) + Chipped Bright Aluminium Rim Highlights!
    mx = xx % 256
    my = yy % 512
    seam_groove = (mx <= 3) | (my <= 3)
    seam_edge_chip = (((mx >= 4) & (mx <= 7)) | ((my >= 4) & (my <= 7))) & (n_micro > 0.42)

    # Crisp circular 4x4 rivet rows spaced cleanly 18 px from panel seams every 32 px
    rx_band = (mx == 18) | (mx == 238)
    ry_band = (my == 18) | (my == 494)
    rx_d = np.minimum(mx % 32, 32 - (mx % 32))
    ry_d = np.minimum(my % 32, 32 - (my % 32))
    rivet_dots = (
        (((np.abs(mx - 18) <= 2) | (np.abs(mx - 238) <= 2)) & (ry_d <= 2))
        | (((np.abs(my - 18) <= 2) | (np.abs(my - 494) <= 2)) & (rx_d <= 2))
    ) & (~seam_groove)

    # Directional longitudinal crash streaks & paint scratches (sharp bare metal)
    rng = np.random.default_rng(909)
    bare_metal_mask = np.zeros((res, res), dtype=np.float32)
    # Sharp thresholded paint peel islands near panel noise peaks
    bare_metal_mask = np.where((n_micro > 0.76) & (n_macro > 0.56), 0.90, 0.0).astype(np.float32)
    for _ in range(340):
        sx = int(rng.integers(0, res))
        sy = int(rng.integers(0, res))
        slen = int(rng.integers(32, 190))
        dx_s = float(rng.uniform(-1.0, 1.0))
        dy_s = float(rng.uniform(-0.22, 0.22))
        thick = 2 if rng.random() < 0.45 else 1
        for k in range(slen):
            px = int(sx + dx_s * k) % res
            py = int(sy + dy_s * k) % res
            bare_metal_mask[py : min(res, py + thick), px] = 1.0

    # Localized rust near seams/rivets + heavy matte soot
    near_seam = ((mx <= 28) | (mx >= 228) | (my <= 28) | (my >= 484)).astype(np.float32)
    rust_amt = np.clip((n_rust * (0.65 + 0.55 * near_seam) - 0.56) * 3.4, 0.0, 0.94)
    soot_amt = np.clip((n_soot - 0.53) * 2.8, 0.0, 0.95)

    metal_rgb = np.array([124.0, 130.0, 134.0], dtype=np.float32)
    rust_rgb = np.array([76.0, 44.0, 28.0], dtype=np.float32)
    soot_rgb = np.array([16.0, 18.0, 17.0], dtype=np.float32)

    # Apply chipped seam edge metal & seam grooves
    base_col[seam_edge_chip] = metal_rgb * 0.92
    base_col = base_col * (1.0 - bare_metal_mask[:, :, None] * 0.85) + metal_rgb * (bare_metal_mask[:, :, None] * 0.85)
    base_col = base_col * (1.0 - rust_amt[:, :, None]) + rust_rgb * rust_amt[:, :, None]
    base_col[seam_groove] = np.array([22.0, 24.0, 24.0], dtype=np.float32)
    base_col[rivet_dots] = np.array([58.0, 62.0, 64.0], dtype=np.float32)
    base_col = base_col * (1.0 - soot_amt[:, :, None]) + soot_rgb * soot_amt[:, :, None]

    hull_base_rgba = np.empty((res, res, 4), dtype=np.uint8)
    hull_base_rgba[:, :, :3] = np.clip(base_col, 12, 200).astype(np.uint8)
    hull_base_rgba[:, :, 3] = 255

    # High-contrast Roughness: soot=0.92-0.98, paint/rust=0.74-0.86, exposed bare metal=0.36-0.48
    rough_hull = 0.78 + (n_micro - 0.5) * 0.12 + rust_amt * 0.08
    bare_comb = np.maximum(bare_metal_mask, seam_edge_chip.astype(np.float32))
    rough_hull = rough_hull * (1.0 - bare_comb * 0.85) + 0.39 * (bare_comb * 0.85)
    rough_hull = rough_hull * (1.0 - soot_amt) + 0.95 * soot_amt
    rough_hull_u8 = np.clip(rough_hull * 255.0, 88, 250).astype(np.uint8)
    hull_rough_rgba = np.stack([rough_hull_u8, rough_hull_u8, rough_hull_u8, np.full_like(rough_hull_u8, 255)], axis=-1)

    height_hull = 0.52 + (n_macro - 0.5) * 0.16 + (n_micro - 0.5) * 0.10
    height_hull[seam_groove] -= 0.42
    height_hull[rivet_dots] += 0.22
    height_hull -= bare_metal_mask * 0.18
    hull_norm_rgba = height_to_normal_rgba(height_hull, strength=4.6)

    # ------------------------------------------------------------------
    # Set 2: Burnt Frame & Engine Metal (`burnt`, 2048x2048)
    # ------------------------------------------------------------------
    burnt_col = np.zeros((res, res, 3), dtype=np.float32)
    burnt_col[:, :, 0] = 44.0 + n_macro * 22.0 + (n_micro - 0.5) * 14.0
    burnt_col[:, :, 1] = 46.0 + n_macro * 21.0 + (n_micro - 0.5) * 14.0
    burnt_col[:, :, 2] = 49.0 + n_macro * 19.0 + (n_micro - 0.5) * 12.0

    corrug = np.sin((xx.astype(np.float32) / res) * 2.0 * math.pi * 48.0) * 0.5 + 0.5
    burnt_col *= (0.86 + 0.22 * corrug[:, :, None])
    b_rust = np.clip((n_rust - 0.50) * 2.6, 0.0, 0.86)
    b_soot = np.clip((n_soot - 0.40) * 2.4, 0.0, 0.96)
    burnt_col = burnt_col * (1.0 - b_rust[:, :, None]) + rust_rgb * b_rust[:, :, None]
    burnt_col = burnt_col * (1.0 - bare_metal_mask[:, :, None] * 0.65) + metal_rgb * (bare_metal_mask[:, :, None] * 0.65)
    burnt_col[seam_groove] *= 0.45
    burnt_col = burnt_col * (1.0 - b_soot[:, :, None]) + soot_rgb * b_soot[:, :, None]

    burnt_base_rgba = np.empty((res, res, 4), dtype=np.uint8)
    burnt_base_rgba[:, :, :3] = np.clip(burnt_col, 10, 170).astype(np.uint8)
    burnt_base_rgba[:, :, 3] = 255

    rough_burnt = 0.80 + (n_micro - 0.5) * 0.10 + b_rust * 0.08
    rough_burnt = rough_burnt * (1.0 - bare_metal_mask * 0.7) + 0.40 * (bare_metal_mask * 0.7)
    rough_burnt = rough_burnt * (1.0 - b_soot) + 0.95 * b_soot
    rough_burnt_u8 = np.clip(rough_burnt * 255.0, 90, 250).astype(np.uint8)
    burnt_rough_rgba = np.stack([rough_burnt_u8, rough_burnt_u8, rough_burnt_u8, np.full_like(rough_burnt_u8, 255)], axis=-1)

    height_burnt = 0.5 + corrug * 0.18 + (n_micro - 0.5) * 0.16 - bare_metal_mask * 0.20
    height_burnt[seam_groove] -= 0.30
    burnt_norm_rgba = height_to_normal_rgba(height_burnt, strength=4.8)

    return {
        "hull": {
            "base": save_numpy_image_png(hull_base_rgba, TEX_DIR / "tex_wreck_hull_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(hull_rough_rgba, TEX_DIR / "tex_wreck_hull_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(hull_norm_rgba, TEX_DIR / "tex_wreck_hull_normal.png", "Non-Color"),
        },
        "burnt": {
            "base": save_numpy_image_png(burnt_base_rgba, TEX_DIR / "tex_wreck_burnt_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(burnt_rough_rgba, TEX_DIR / "tex_wreck_burnt_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(burnt_norm_rgba, TEX_DIR / "tex_wreck_burnt_normal.png", "Non-Color"),
        },
    }


def make_pbr_material(name: str, tex_set: dict[str, bpy.types.Image], tint: tuple[float, float, float, float], metallic: float = 0.25, uv_scale: float = 2.2) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tex_coord.outputs["UV"], mapping.inputs["Vector"])

    img_base = nt.nodes.new("ShaderNodeTexImage")
    img_base.image = tex_set["base"]
    nt.links.new(mapping.outputs["Vector"], img_base.inputs["Vector"])

    mix_tint = nt.nodes.new("ShaderNodeMix")
    mix_tint.data_type = "RGBA"
    mix_tint.blend_type = "MULTIPLY"
    mix_in_fac = next(s for s in mix_tint.inputs if s.name == "Factor" and s.type == "VALUE")
    mix_in_a = next(s for s in mix_tint.inputs if s.name == "A" and s.type == "RGBA")
    mix_in_b = next(s for s in mix_tint.inputs if s.name == "B" and s.type == "RGBA")
    mix_out = next(s for s in mix_tint.outputs if s.name == "Result" and s.type == "RGBA")
    mix_in_fac.default_value = 1.0
    mix_in_b.default_value = tint
    nt.links.new(img_base.outputs["Color"], mix_in_a)
    nt.links.new(mix_out, bsdf.inputs["Base Color"])

    img_rough = nt.nodes.new("ShaderNodeTexImage")
    img_rough.image = tex_set["rough"]
    nt.links.new(mapping.outputs["Vector"], img_rough.inputs["Vector"])
    nt.links.new(img_rough.outputs["Color"], bsdf.inputs["Roughness"])

    img_norm = nt.nodes.new("ShaderNodeTexImage")
    img_norm.image = tex_set["norm"]
    nt.links.new(mapping.outputs["Vector"], img_norm.inputs["Vector"])
    norm_node = nt.nodes.new("ShaderNodeNormalMap")
    norm_node.inputs["Strength"].default_value = 1.05
    nt.links.new(img_norm.outputs["Color"], norm_node.inputs["Color"])
    nt.links.new(norm_node.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_glass_shard_material() -> bpy.types.Material:
    mat = bpy.data.materials.new("Mat_ShatteredGlass")
    nt = ensure_node_tree(mat)
    bsdf = nt.nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.14, 0.19, 0.21, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.08
        bsdf.inputs["Roughness"].default_value = 0.16
        bsdf.inputs["Alpha"].default_value = 0.62
    mat.blend_method = "BLEND" if hasattr(mat, "blend_method") else "OPAQUE"
    return mat


# ---------------------------------------------------------------------------
# Procedural BMesh Sculpting Helpers
# ---------------------------------------------------------------------------
def value_noise_3d(p: Vector, freq: float, seed_off: float = 0.0) -> float:
    x = p.x * freq + seed_off
    y = p.y * freq + seed_off * 1.37
    z = p.z * freq + seed_off * 2.11
    return (
        math.sin(x * 1.7 + math.cos(y * 1.3))
        + math.cos(y * 1.9 + math.sin(z * 1.5))
        + math.sin(z * 2.1 + math.cos(x * 1.1))
    ) / 3.0


def add_bent_tube(bm: bmesh.types.BMesh, pts: list[Vector], radius: float, segs: int, mat_idx: int) -> None:
    rings = []
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == len(pts) - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        binorm = tan.cross(up).normalized()
        norm = binorm.cross(tan).normalized()
        ring = []
        for s in range(segs):
            a = (s / float(segs)) * 2.0 * math.pi
            ring.append(bm.verts.new(p + (binorm * math.cos(a) + norm * math.sin(a)) * radius))
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = mat_idx


def add_box_part(bm: bmesh.types.BMesh, mat: Matrix, sx: float, sy: float, sz: float, mat_idx: int, cuts: int = 0) -> None:
    bm_tmp = bmesh.new()
    bmesh.ops.create_cube(bm_tmp, size=1.0)
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm_tmp, edges=bm_tmp.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm_tmp.verts:
        v.co = mat @ Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    for f in bm_tmp.faces:
        f.material_index = mat_idx
    tmp_m = bpy.data.meshes.new("_tmp_box")
    bm_tmp.to_mesh(tmp_m)
    bm_tmp.free()
    bm.from_mesh(tmp_m)
    bpy.data.meshes.remove(tmp_m)


def finalize_and_uv(obj: bpy.types.Object) -> None:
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

    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.smart_project(angle_limit=math.radians(66.0), island_margin=0.02)
    bpy.ops.object.mode_set(mode="OBJECT")


def count_mesh_tris(obj: bpy.types.Object) -> int:
    deps = bpy.context.evaluated_depsgraph_get()
    eval_obj = obj.evaluated_get(deps)
    mesh = eval_obj.to_mesh()
    mesh.calc_loop_triangles()
    tris = len(mesh.loop_triangles)
    eval_obj.to_mesh_clear()
    return tris


def get_world_dims(obj: bpy.types.Object) -> tuple[float, float, float]:
    xs = [v.co.x for v in obj.data.vertices]
    ys = [v.co.y for v in obj.data.vertices]
    zs = [v.co.z for v in obj.data.vertices]
    return (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


# ---------------------------------------------------------------------------
# Asset 1: plane_fuselage_split (Zona 0A — Slimmed ~4.8-5.1m W matching Cockpit, South < 0.85m!)
# ---------------------------------------------------------------------------
def build_fuselage_split(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    ny = 28
    n_arc = 34
    y_min, y_max = -4.05, 4.05

    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []

    for iy in range(ny + 1):
        ty = iy / float(ny)
        y_base = y_min + ty * (y_max - y_min)
        row_out = []
        row_in = []

        # Camera-safe low South rim (ty < 0.28 -> Z <= 0.82m), jagged upper side walls (~1.75-1.95m)
        south_fade = min(1.0, max(0.0, (ty - 0.08) / 0.24))
        north_tear = 1.0 - max(0.0, (ty - 0.80) / 0.22) * 0.34

        for ia in range(n_arc + 1):
            ta = ia / float(n_arc)
            s = (ta - 0.5) * 2.0
            abs_s = abs(s)

            # Proportioned commuter fuselage: ~3.5m flat walkable inner cabin aisle, total outer width ~4.8-5.1m!
            if abs_s <= 0.60:
                x = (s / 0.60) * 1.72
                z = 0.04
                nx_in, nz_in = 0.0, 1.0
            else:
                wall_t = (abs_s - 0.60) / 0.40
                sign_x = 1.0 if s > 0 else -1.0
                max_wall_ang = math.radians(26.0 + 76.0 * south_fade * north_tear)
                # Aggressive jagged torn sheet metal along top rim + subtle curl outward at tip
                rim_jag = 0.14 * math.sin(ty * 27.0 + sign_x * 1.8) + 0.09 * value_noise_3d(Vector((sign_x, ty * 6.0, 0.0)), 3.6, 4.0)
                ang = -0.10 + wall_t * (max_wall_ang + rim_jag * wall_t)
                curl_x = max(0.0, wall_t - 0.82) * 0.55 * sign_x * math.sin(ty * 19.0 + sign_x)
                x = sign_x * (1.72 + math.sin(min(ang, 1.38)) * 0.72 - max(0.0, ang - 1.15) * 0.48) + curl_x
                z = 0.04 + max(0.0, math.sin(max(0.0, ang) * 0.90)) * 1.86 * (0.38 + 0.62 * wall_t)
                nx_in, nz_in = -sign_x * 0.92, 0.35

            y = y_base
            if iy == 0:
                y += 0.36 * math.sin(ta * 23.0) + 0.20 * value_noise_3d(Vector((x, y_base, z)), 2.8, 1.0)
            elif iy == ny:
                y -= 0.42 * math.cos(ta * 21.0) + 0.22 * value_noise_3d(Vector((x, y_base, z)), 2.8, 2.0)

            if abs_s > 0.58:
                dent = 0.09 * value_noise_3d(Vector((x, y, z)), 1.6, 7.0) + 0.045 * value_noise_3d(Vector((x, y, z)), 4.2, 11.0)
                x += (-1.0 if s > 0 else 1.0) * dent
                z = max(0.04, z + dent * 0.35)

            p_out = Vector((x, y, max(0.0, z)))
            thick = 0.10
            p_in = p_out + Vector((nx_in * thick, 0.0, nz_in * thick))
            if abs_s <= 0.60:
                p_in.z = 0.06
                p_out.z = 0.0

            row_out.append(bm.verts.new(p_out))
            row_in.append(bm.verts.new(p_in))
        outer_grid.append(row_out)
        inner_grid.append(row_in)

    bm.verts.ensure_lookup_table()

    for iy in range(ny):
        for ia in range(n_arc):
            s = ((ia + 0.5) / n_arc - 0.5) * 2.0
            # Punched broken cabin window cutouts along side walls
            is_window = (abs(s) > 0.76 and abs(s) < 0.89) and (iy in (9, 10, 14, 15, 19, 20))
            if is_window:
                continue
            f_out = bm.faces.new((outer_grid[iy][ia], outer_grid[iy][ia + 1], outer_grid[iy + 1][ia + 1], outer_grid[iy + 1][ia]))
            f_out.material_index = 0
            f_in = bm.faces.new((inner_grid[iy][ia], inner_grid[iy + 1][ia], inner_grid[iy + 1][ia + 1], inner_grid[iy][ia + 1]))
            f_in.material_index = 1 if abs(s) <= 0.62 else 0

    for iy in range(ny):
        for ia in (0, n_arc):
            if ia == 0:
                f = bm.faces.new((outer_grid[iy][ia], outer_grid[iy + 1][ia], inner_grid[iy + 1][ia], inner_grid[iy][ia]))
            else:
                f = bm.faces.new((outer_grid[iy][ia], inner_grid[iy][ia], inner_grid[iy + 1][ia], outer_grid[iy + 1][ia]))
            f.material_index = 1
    for ia in range(n_arc):
        for iy in (0, ny):
            if iy == 0:
                f = bm.faces.new((outer_grid[iy][ia], inner_grid[iy][ia], inner_grid[iy][ia + 1], outer_grid[iy][ia + 1]))
            else:
                f = bm.faces.new((outer_grid[iy][ia], outer_grid[iy][ia + 1], inner_grid[iy][ia + 1], inner_grid[iy][ia]))
            f.material_index = 1

    # 7 exposed internal fuselage C-ribs + 4 longitudinal stringers
    for iy_rib in (4, 8, 12, 16, 20, 23, 26):
        y_r = y_min + (iy_rib / float(ny)) * (y_max - y_min)
        south_fade = min(1.0, max(0.0, (iy_rib / float(ny) - 0.08) / 0.24))
        for side in (-1.0, 1.0):
            rib_segs = 6
            prev_ring = None
            for k in range(rib_segs + 1):
                tk = k / float(rib_segs)
                h_max = 0.68 + 1.12 * south_fade
                ang = tk * 1.18
                rx = side * (1.64 + math.sin(ang) * 0.60 - max(0.0, ang - 0.95) * 0.32)
                rz = 0.06 + (tk ** 1.1) * h_max
                w_r, d_r = 0.075, 0.085
                ring = [
                    bm.verts.new((rx - side * d_r, y_r - w_r, rz)),
                    bm.verts.new((rx, y_r - w_r, rz)),
                    bm.verts.new((rx, y_r + w_r, rz)),
                    bm.verts.new((rx - side * d_r, y_r + w_r, rz)),
                ]
                if prev_ring is not None:
                    for q in range(4):
                        q_n = (q + 1) % 4
                        f = bm.faces.new((prev_ring[q], prev_ring[q_n], ring[q_n], ring[q]))
                        f.material_index = 1
                prev_ring = ring

    # 4 longitudinal inner wall stringers
    for side in (-1.0, 1.0):
        for sz in (0.58, 1.12):
            sx_s = side * (2.06 if sz < 0.8 else 2.22)
            sm = Matrix.Translation((sx_s, 0.45, sz))
            add_box_part(bm, sm, 0.07, 5.8, 0.07, 1)

    # 3 sagging torn interior cables/hydraulic conduits along inner side walls
    cable_paths = [
        [Vector((-2.12, -1.8, 1.15)), Vector((-1.92, -0.6, 0.62)), Vector((-2.02, 0.8, 0.44)), Vector((-2.15, 2.2, 0.95))],
        [Vector((2.10, -1.1, 1.08)), Vector((1.94, 0.2, 0.56)), Vector((2.08, 1.6, 0.88))],
        [Vector((-1.95, 2.1, 1.32)), Vector((-1.80, 3.2, 0.72)), Vector((-1.70, 4.18, 0.42))],
    ]
    for cp in cable_paths:
        add_bent_tube(bm, cp, radius=0.032, segs=7, mat_idx=2)

    # Broken/tilted commuter seats with tubular leg frames tucked neatly along outer cabin walls (center 3.1m clear!)
    seat_coords = [
        (-1.68, -1.75, math.radians(16.0), math.radians(-12.0)),
        (-1.72, 1.25, math.radians(-19.0), math.radians(10.0)),
        (1.68, -0.75, math.radians(14.0), math.radians(18.0)),
        (1.70, 2.05, math.radians(-24.0), math.radians(-11.0)),
    ]
    for sx, sy, rz_rot, rx_tilt in seat_coords:
        base_m = Matrix.Translation((sx, sy, 0.34)) @ Matrix.Rotation(rz_rot, 4, "Z") @ Matrix.Rotation(rx_tilt, 4, "X")
        add_box_part(bm, base_m, 0.56, 0.52, 0.16, 1)
        add_box_part(bm, base_m @ Matrix.Translation((0.0, -0.20, 0.32)) @ Matrix.Rotation(math.radians(-14.0), 4, "X"), 0.54, 0.14, 0.62, 1)
        # Seat frame legs & armrest
        for lx in (-0.22, 0.22):
            add_box_part(bm, base_m @ Matrix.Translation((lx, 0.0, -0.18)), 0.06, 0.42, 0.28, 2)
            add_box_part(bm, base_m @ Matrix.Translation((lx, -0.02, 0.16)), 0.06, 0.40, 0.06, 2)

    # Torn buckled floor plate shards near front/rear fracture edges
    for fx, fy, fz_r in [(-0.85, 3.35, 0.22), (0.95, -3.20, -0.35), (1.30, 2.85, 0.55)]:
        pm = Matrix.Translation((fx, fy, 0.07)) @ Matrix.Rotation(fz_r, 4, "Z") @ Matrix.Rotation(math.radians(7.0), 4, "X")
        add_box_part(bm, pm, 0.85, 0.65, 0.05, 1)

    mesh = bpy.data.meshes.new("PlaneFuselageSplit")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("plane_fuselage_split", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["hull_olive"])
    obj.data.materials.append(mats["burnt_frame"])
    obj.data.materials.append(mats["scorched_soot"])
    finalize_and_uv(obj)
    return obj


# ---------------------------------------------------------------------------
# Asset 2: plane_cockpit_wreck (Zona 0B — Deep Dents, Jagged Rear Tear, Shattered Glass)
# ---------------------------------------------------------------------------
def build_cockpit_wreck(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx_len = 28
    n_ring = 32
    rings_out: list[list[bmesh.types.BMVert]] = []
    rings_in: list[list[bmesh.types.BMVert]] = []

    for ix in range(nx_len + 1):
        tx = ix / float(nx_len)
        x_pos = -2.45 + tx * 5.25

        # Rear fuselage width ~3.6m (rad_y ~ 1.80) matching Fuselage Split's commuter hull!
        if tx < 0.40:
            rad_y = 1.78
            rad_z = 1.32
            center_z = 0.90
        else:
            nt = (tx - 0.40) / 0.60
            rad_y = 1.78 * (1.0 - 0.82 * (nt ** 1.32))
            rad_z = 1.32 * (1.0 - 0.84 * (nt ** 1.32))
            center_z = 0.90 - nt * 0.46

        row_o = []
        row_i = []
        for ir in range(n_ring):
            ang = (ir / float(n_ring)) * 2.0 * math.pi
            vy = math.cos(ang) * rad_y
            vz = center_z + math.sin(ang) * rad_z

            if vz < 0.08:
                vz = 0.04 + (vz - 0.08) * 0.12

            # Deep asymmetric nosecone impact crush & belly buckling (removes smooth capsule feel!)
            if tx > 0.68:
                crush = (tx - 0.68) / 0.32
                nose_bash = 0.30 * crush * max(0.0, math.cos(ang + 0.55))
                vy *= (1.0 - 0.24 * crush)
                vz -= 0.24 * crush * (0.4 + 0.6 * abs(math.sin(ang * 2.5)))
                x_bash = -nose_bash
            else:
                x_bash = 0.0

            dent = 0.15 * value_noise_3d(Vector((x_pos, vy, vz)), 1.9, 19.0) + 0.065 * value_noise_3d(Vector((x_pos, vy, vz)), 4.6, 23.0)
            px = x_pos + x_bash

            # Jagged rear fracture teeth at ix=0
            if ix == 0:
                px += 0.48 * math.sin(ang * 6.0) + 0.26 * math.cos(ang * 11.0)
            elif ix == 1:
                px += 0.20 * math.sin(ang * 6.0)

            p_out = Vector((px, vy * (1.0 + dent * 0.52), max(0.0, vz + dent * 0.60)))
            radial = Vector((0.0, -math.cos(ang), -math.sin(ang))).normalized()
            p_in = p_out + radial * 0.10
            p_in.z = max(0.04, p_in.z)
            row_o.append(bm.verts.new(p_out))
            row_i.append(bm.verts.new(p_in))
        rings_out.append(row_o)
        rings_in.append(row_i)

    bm.verts.ensure_lookup_table()

    for ix in range(nx_len):
        for ir in range(n_ring):
            ir_n = (ir + 1) % n_ring
            ang = ((ir + 0.5) / float(n_ring)) * 2.0 * math.pi
            # 1) 4-pane shattered cockpit windshield opening (ix 12..17)
            in_front_arc = (0.12 * math.pi <= ang <= 0.88 * math.pi)
            is_mullion = (abs(ang - 0.50 * math.pi) < 0.09) or (abs(ang - 0.28 * math.pi) < 0.07) or (abs(ang - 0.72 * math.pi) < 0.07)
            is_windshield = (12 <= ix <= 17) and in_front_arc and (not is_mullion)
            # 2) Gaping torn hull breach on lower-right cheek (ix 5..10, side arc)
            is_side_breach = (5 <= ix <= 9) and (1.58 * math.pi <= ang <= 1.88 * math.pi)
            if is_windshield or is_side_breach:
                continue
            f_o = bm.faces.new((rings_out[ix][ir], rings_out[ix][ir_n], rings_out[ix + 1][ir_n], rings_out[ix + 1][ir]))
            f_o.material_index = 2 if ix >= 20 else 0
            f_i = bm.faces.new((rings_in[ix][ir], rings_in[ix + 1][ir], rings_in[ix + 1][ir_n], rings_in[ix][ir_n]))
            f_i.material_index = 1

    for ir in range(n_ring):
        ir_n = (ir + 1) % n_ring
        f = bm.faces.new((rings_out[0][ir], rings_in[0][ir], rings_in[0][ir_n], rings_out[0][ir_n]))
        f.material_index = 1
    nose_tip = bm.verts.new((2.68, -0.14, 0.36))
    for ir in range(n_ring):
        ir_n = (ir + 1) % n_ring
        f = bm.faces.new((rings_out[nx_len][ir], rings_out[nx_len][ir_n], nose_tip))
        f.material_index = 2

    # Protruding rear torn stringers, curved broken ribs, and dangling pipes/cables at rear fracture (-X)
    for ang_s in (0.35, 0.95, 2.20, 2.75, 3.65, 5.45):
        sy = math.cos(ang_s) * 1.62
        sz = max(0.24, 0.88 + math.sin(ang_s) * 1.16)
        sm = Matrix.Translation((-2.62, sy, sz)) @ Matrix.Rotation(math.radians(8.0 * math.sin(ang_s)), 4, "Z")
        add_box_part(bm, sm, 0.85, 0.08, 0.08, 1)

    rear_cables = [
        [Vector((-2.25, -0.85, 1.32)), Vector((-2.72, -0.95, 0.88)), Vector((-3.05, -0.82, 0.42))],
        [Vector((-2.30, 0.72, 1.24)), Vector((-2.80, 0.86, 0.74)), Vector((-3.12, 0.65, 0.34))],
        [Vector((-2.20, 0.10, 1.58)), Vector((-2.68, 0.24, 1.12)), Vector((-2.92, 0.18, 0.66))],
    ]
    for rc in rear_cables:
        add_bent_tube(bm, rc, radius=0.036, segs=7, mat_idx=2)

    # Interior cockpit: angled dashboard/glareshield + instrument hood + pilot yokes + 2 tilted seats
    cons_m = Matrix.Translation((0.55, 0.0, 0.72)) @ Matrix.Rotation(math.radians(16.0), 4, "Y")
    add_box_part(bm, cons_m, 0.68, 1.95, 0.56, 1)
    add_box_part(bm, cons_m @ Matrix.Translation((0.08, 0.0, 0.34)), 0.42, 1.75, 0.16, 2)  # raised glareshield visor

    for py, rot_z in [(-0.56, 0.25), (0.56, -0.18)]:
        sm = Matrix.Translation((-0.62, py, 0.48)) @ Matrix.Rotation(rot_z, 4, "Z") @ Matrix.Rotation(0.16, 4, "Y")
        add_box_part(bm, sm, 0.56, 0.52, 0.22, 1)
        add_box_part(bm, sm @ Matrix.Translation((-0.22, 0.0, 0.38)), 0.16, 0.50, 0.74, 1)
        # Control yoke column + crossbar wheel
        ym = Matrix.Translation((0.12, py, 0.68)) @ Matrix.Rotation(math.radians(-24.0), 4, "Y")
        add_box_part(bm, ym, 0.07, 0.07, 0.48, 2)
        add_box_part(bm, ym @ Matrix.Translation((0.0, 0.0, 0.24)), 0.06, 0.32, 0.06, 2)

    # Jagged triangular glass shards in corners of broken windshield (material index 3 = Mat_ShatteredGlass)
    shard_specs = [
        (0.62, -0.78, 1.46, 0.36, 0.28, -0.45, 0.35),
        (0.95, 0.86, 1.38, 0.32, 0.26, 0.48, -0.32),
        (1.08, -0.22, 1.54, 0.28, 0.22, -0.20, 0.42),
    ]
    for sx, sy, sz, sw, sh, rx, ry in shard_specs:
        v1 = bm.verts.new((sx, sy, sz))
        v2 = bm.verts.new((sx + sw, sy + sh * math.cos(rx), sz - sh * 0.4))
        v3 = bm.verts.new((sx + sw * 0.3, sy - sh * 0.2, sz - sh * 0.85))
        f = bm.faces.new((v1, v2, v3))
        f.material_index = 3

    mesh = bpy.data.meshes.new("PlaneCockpitWreck")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("plane_cockpit_wreck", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(-5.0), math.radians(5.0), math.radians(-14.0))
    obj.data.materials.append(mats["hull_olive"])
    obj.data.materials.append(mats["burnt_frame"])
    obj.data.materials.append(mats["scorched_soot"])
    obj.data.materials.append(mats["shattered_glass"])
    finalize_and_uv(obj)
    return obj


# ---------------------------------------------------------------------------
# Asset 3: plane_wing_broken (Zona 0C — Sharp Spars/Ribs/Pipes & Torn Flap)
# ---------------------------------------------------------------------------
def build_wing_broken(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx_span = 36
    n_prof = 34
    span_len = 5.8
    rings: list[list[bmesh.types.BMVert]] = []

    for ix in range(nx_span + 1):
        tx = ix / float(nx_span)
        x = -span_len * 0.5 + tx * span_len
        chord = 3.05 * (1.0 - 0.34 * tx)
        thick = 0.46 * (1.0 - 0.38 * tx)

        row = []
        for ip in range(n_prof):
            ang = (ip / float(n_prof)) * 2.0 * math.pi
            yc = 0.5 * math.cos(ang) * chord + tx * 0.48
            zc = 0.5 * math.sin(ang) * thick * (0.75 + 0.25 * math.cos(ang))
            if math.sin(ang) > 0:
                zc += 0.06 * thick
            xj = x
            if ix == 0:
                xj += 0.36 * math.sin(ang * 5.0) + 0.16 * value_noise_3d(Vector((x, yc, zc)), 2.5, 5.0)
            elif ix == nx_span:
                xj -= 0.28 * math.cos(ang * 4.0) + 0.14 * value_noise_3d(Vector((x, yc, zc)), 2.5, 9.0)
            dent = 0.055 * value_noise_3d(Vector((xj, yc, zc)), 2.0, 31.0)
            row.append(bm.verts.new((xj, yc, zc + dent)))
        rings.append(row)

    bm.verts.ensure_lookup_table()
    for ix in range(nx_span):
        for ip in range(n_prof):
            ip_n = (ip + 1) % n_prof
            ang = ((ip + 0.5) / float(n_prof)) * 2.0 * math.pi
            if (ix in (8, 9, 10, 11)) and (0.24 * math.pi <= ang <= 0.66 * math.pi):
                continue
            f = bm.faces.new((rings[ix][ip], rings[ix][ip_n], rings[ix + 1][ip_n], rings[ix + 1][ip]))
            f.material_index = 0 if (2 <= ix <= nx_span - 3) else 2

    # 4 protruding torn I-beam wing spars + hydraulic pipes + curved wiring at root fracture (-X)
    for spar_y in (-0.68, -0.14, 0.38, 0.82):
        sm = Matrix.Translation((-span_len * 0.5 - 0.48, spar_y, 0.0)) @ Matrix.Rotation(math.radians(8.0 if spar_y > 0 else -9.0), 4, "Z")
        add_box_part(bm, sm, 1.42, 0.15, 0.30, 1)
        add_box_part(bm, sm, 1.44, 0.24, 0.05, 1)  # upper I-beam flange

    wing_pipes = [
        [Vector((-span_len * 0.5 + 0.35, -0.35, 0.02)), Vector((-span_len * 0.5 - 0.55, -0.45, -0.04)), Vector((-span_len * 0.5 - 1.05, -0.28, -0.16))],
        [Vector((-span_len * 0.5 + 0.30, 0.22, 0.04)), Vector((-span_len * 0.5 - 0.48, 0.35, 0.10)), Vector((-span_len * 0.5 - 0.96, 0.52, -0.08))],
    ]
    for wp in wing_pipes:
        add_bent_tube(bm, wp, radius=0.042, segs=8, mat_idx=2)

    # 5 internal structural wing ribs exposed at root, inspection bay, and tip
    for rx_pos, ry_off, ch_len in [
        (-span_len * 0.5 + 0.18, 0.0, 2.60),
        (-1.42, 0.08, 2.38),
        (-0.88, 0.14, 2.25),
        (-0.34, 0.20, 2.15),
        (span_len * 0.5 - 0.18, 0.44, 1.78),
    ]:
        add_box_part(bm, Matrix.Translation((rx_pos, ry_off, 0.0)), 0.11, ch_len, 0.32, 1)

    # Bent trailing-edge flaps + hinge brackets hanging off rear (+Y chord)
    for fx, fw, rx_deg in [(-0.92, 1.95, 18.0), (1.18, 1.80, -13.0)]:
        fm = Matrix.Translation((fx, 1.54, -0.06)) @ Matrix.Rotation(math.radians(rx_deg), 4, "X") @ Matrix.Rotation(math.radians(-7.0), 4, "Z")
        add_box_part(bm, fm, fw, 0.62, 0.14, 0, cuts=1)
        for hx in (-fw * 0.32, fw * 0.32):
            add_box_part(bm, fm @ Matrix.Translation((hx, -0.34, 0.0)), 0.12, 0.28, 0.18, 1)

    # Curled torn inspection plate
    pm = Matrix.Translation((-0.65, 0.26, 0.30)) @ Matrix.Rotation(math.radians(32.0), 4, "Y") @ Matrix.Rotation(math.radians(-12.0), 4, "Z")
    add_box_part(bm, pm, 1.02, 0.76, 0.06, 1, cuts=1)

    mesh = bpy.data.meshes.new("PlaneWingBroken")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("plane_wing_broken", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(-7.5), math.radians(6.0), math.radians(12.0))
    obj.data.materials.append(mats["hull_olive"])
    obj.data.materials.append(mats["burnt_frame"])
    obj.data.materials.append(mats["scorched_soot"])
    finalize_and_uv(obj)
    return obj


# ---------------------------------------------------------------------------
# Asset 4: plane_engine_debris (Area Tengah — Blown Cowling, Internals, 3 Bold Props, Irregular Shards)
# ---------------------------------------------------------------------------
def build_engine_debris(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx = 20
    n_ring = 28
    rings_out = []
    rings_in = []

    for ix in range(nx + 1):
        tx = ix / float(nx)
        x = -0.95 + tx * 1.90
        r_y = 0.58 - 0.13 * (tx ** 1.6)
        r_z = 0.53 - 0.11 * (tx ** 1.6)

        row_o = []
        row_i = []
        for ir in range(n_ring):
            ang = (ir / float(n_ring)) * 2.0 * math.pi
            vy = math.cos(ang) * r_y
            vz = 0.52 + math.sin(ang) * r_z
            if vz < 0.10:
                vz = 0.04 + (vz - 0.10) * 0.2
            dent = 0.095 * value_noise_3d(Vector((x, vy, vz)), 2.9, 43.0)
            p_o = Vector((x, vy * (1.0 + dent), max(0.0, vz + dent * 0.65)))
            radial = Vector((0.0, -math.cos(ang), -math.sin(ang))).normalized()
            p_i = p_o + radial * 0.075
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        rings_out.append(row_o)
        rings_in.append(row_i)

    bm.verts.ensure_lookup_table()
    for ix in range(nx):
        for ir in range(n_ring):
            ir_n = (ir + 1) % n_ring
            ang = ((ir + 0.5) / float(n_ring)) * 2.0 * math.pi
            # Wide blown-open cowling gap along top & front-side exposing internal engine block + exhaust!
            if (3 <= ix <= 15) and (-0.15 * math.pi <= ang <= 0.68 * math.pi):
                continue
            f_o = bm.faces.new((rings_out[ix][ir], rings_out[ix][ir_n], rings_out[ix + 1][ir_n], rings_out[ix + 1][ir]))
            f_o.material_index = 2 if ix >= 11 else 0
            f_i = bm.faces.new((rings_in[ix][ir], rings_in[ix + 1][ir], rings_in[ix + 1][ir_n], rings_in[ix][ir_n]))
            f_i.material_index = 1

    # Internal engine core block + 6 radial cylinder heads + bent exhaust manifold pipes + mounting frame!
    rcore = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=18,
        radius1=0.33, radius2=0.27, depth=1.42,
        matrix=Matrix.Translation((-0.04, 0.0, 0.48)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
    )
    for v in rcore["verts"]:
        for f in v.link_faces:
            f.material_index = 1

    for ci in range(6):
        cang = (ci / 6.0) * 2.0 * math.pi + 0.3
        cm = Matrix.Translation((-0.05, math.cos(cang) * 0.30, 0.48 + math.sin(cang) * 0.30)) @ Matrix.Rotation(cang, 4, "X")
        add_box_part(bm, cm, 0.42, 0.20, 0.16, 2)

    for fi in range(12):
        fang = (fi / 12.0) * 2.0 * math.pi
        fm = Matrix.Translation((0.62, math.cos(fang) * 0.24, 0.48 + math.sin(fang) * 0.24)) @ Matrix.Rotation(fang, 4, "X") @ Matrix.Rotation(math.radians(28.0), 4, "Z")
        add_box_part(bm, fm, 0.08, 0.035, 0.26, 2)

    # Bent exhaust pipes snaking out of exposed engine bay
    exhausts = [
        [Vector((-0.15, 0.28, 0.68)), Vector((-0.65, 0.48, 0.62)), Vector((-1.15, 0.56, 0.36))],
        [Vector((0.05, 0.32, 0.42)), Vector((-0.55, 0.54, 0.30)), Vector((-1.10, 0.46, 0.14))],
    ]
    for ex in exhausts:
        add_bent_tube(bm, ex, radius=0.058, segs=8, mat_idx=2)

    # Propeller hub spinner cone (+X)
    rhub = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=20,
        radius1=0.28, radius2=0.05, depth=0.52,
        matrix=Matrix.Translation((1.16, 0.0, 0.48)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
    )
    for v in rhub["verts"]:
        for f in v.link_faces:
            f.material_index = 2

    # 3 LARGE, unmistakable bent/broken propeller blades (~1.5m span, total Z max ~1.25m!)
    blade_specs = [
        # (roll_angle, blade_len, curl_back_rad, twist_x_rad, bend_sign)
        (math.radians(34.0), 0.92, math.radians(52.0), math.radians(26.0)),   # Blade 1: sweeping curved bend backward & up (~1.22m)
        (math.radians(150.0), 0.58, math.radians(-22.0), math.radians(-20.0)), # Blade 2: jagged snapped mid-blade
        (math.radians(275.0), 0.88, math.radians(35.0), math.radians(-28.0)),  # Blade 3: driven obliquely into ground/side
    ]
    for b_ang, b_len, bend_y, twist_x in blade_specs:
        bm_blade = bmesh.new()
        bmesh.ops.create_cube(bm_blade, size=1.0)
        bmesh.ops.subdivide_edges(bm_blade, edges=bm_blade.edges[:], cuts=4, use_grid_fill=True)
        for v in bm_blade.verts:
            t_b = v.co.z + 0.5
            v.co.x *= 0.068
            v.co.y *= (0.24 - 0.08 * t_b)
            v.co.z = t_b * b_len
            tw = twist_x * t_b
            ny = v.co.y * math.cos(tw) - v.co.x * math.sin(tw)
            nx_v = v.co.y * math.sin(tw) + v.co.x * math.cos(tw)
            # Curl backward along -X near tip
            v.co.x = nx_v - (t_b ** 1.7) * math.sin(bend_y) * 0.44
            v.co.y = ny
        xf = Matrix.Translation((1.08, 0.0, 0.48)) @ Matrix.Rotation(b_ang, 4, "X")
        bmesh.ops.transform(bm_blade, matrix=xf, verts=bm_blade.verts)
        for v in bm_blade.verts:
            if v.co.z < 0.03:
                v.co.z = 0.03
        for f in bm_blade.faces:
            f.material_index = 2
        tmp_m = bpy.data.meshes.new("_tmp_blade")
        bm_blade.to_mesh(tmp_m)
        bm_blade.free()
        bm.from_mesh(tmp_m)
        bpy.data.meshes.remove(tmp_m)

    # 4 irregular torn/curled sheet-metal aluminum shards scattered organically (NO flat rectangular boards!)
    irregular_shards = [
        [(0.32, 0.72), (0.98, 0.66), (1.16, 1.08), (0.64, 1.32), (0.18, 1.06)],
        [(-0.22, -0.78), (0.42, -0.84), (0.58, -1.24), (-0.08, -1.36), (-0.48, -1.04)],
        [(-0.92, -0.52), (-0.36, -0.68), (-0.44, -1.08), (-1.12, -0.96)],
        [(-0.72, 0.74), (-0.18, 0.86), (-0.28, 1.24), (-0.88, 1.12)],
    ]
    for si, poly_pts in enumerate(irregular_shards):
        bot_v = []
        top_v = []
        for pi, (px, py) in enumerate(poly_pts):
            curl_z = 0.03 + (0.09 if pi % 2 == 1 else 0.01) + 0.03 * math.sin(si + pi)
            bot_v.append(bm.verts.new((px, py, max(0.01, curl_z - 0.03))))
            top_v.append(bm.verts.new((px, py, curl_z + 0.015)))
        f_top = bm.faces.new(top_v)
        f_top.material_index = 0 if si % 2 == 0 else 2
        f_bot = bm.faces.new(list(reversed(bot_v)))
        f_bot.material_index = 1
        n_p = len(poly_pts)
        for pi in range(n_p):
            pn = (pi + 1) % n_p
            fs = bm.faces.new((bot_v[pi], bot_v[pn], top_v[pn], top_v[pi]))
            fs.material_index = 1

    mesh = bpy.data.meshes.new("PlaneEngineDebris")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("plane_engine_debris", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(6.0), math.radians(-4.0), math.radians(16.0))
    obj.data.materials.append(mats["hull_olive"])
    obj.data.materials.append(mats["burnt_frame"])
    obj.data.materials.append(mats["scorched_soot"])
    finalize_and_uv(obj)
    return obj


# ---------------------------------------------------------------------------
# Player16 Scale Reference Gauge (1.75 m tall) for Previews Only
# ---------------------------------------------------------------------------
def build_player_scale_gauge(name: str, height_m: float = 1.75, col: bpy.types.Collection = None) -> bpy.types.Object:
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((0.0, 0.0, 0.62)) @ Matrix.Diagonal((0.46, 0.28, 1.24, 1.0)))
    bmesh.ops.create_uvsphere(bm, u_segments=12, v_segments=8, radius=0.255, matrix=Matrix.Translation((0.0, 0.0, 1.495)))
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    if col:
        link_to_collection(obj, col)
    else:
        bpy.context.scene.collection.objects.link(obj)
    min_z = min(v.co.z for v in obj.data.vertices)
    max_z = max(v.co.z for v in obj.data.vertices)
    scale_z = height_m / max(0.01, max_z - min_z)
    for v in obj.data.vertices:
        v.co.z = (v.co.z - min_z) * scale_z
    mat = bpy.data.materials.new(f"Mat_{name}")
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = (0.28, 0.62, 0.72, 1.0)
        bsdf.inputs["Roughness"].default_value = 0.75
    obj.data.materials.append(mat)
    return obj


def export_single_glb(obj: bpy.types.Object, filepath: Path) -> None:
    orig_loc = obj.location.copy()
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
    obj.location = orig_loc


# ---------------------------------------------------------------------------
# Preview Rendering Helpers (1920x1080 EEVEE Headless)
# ---------------------------------------------------------------------------
def load_png_as_rgba_topdown(filepath: Path) -> np.ndarray:
    im = bpy.data.images.load(str(filepath))
    w, h = im.size
    pix = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(pix)
    arr = np.clip(pix.reshape((h, w, 4)) * 255.0, 0, 255).astype(np.uint8)
    bpy.data.images.remove(im)
    return np.flipud(arr)


def point_camera_at(cam_obj: bpy.types.Object, target: Vector) -> None:
    direction = target - cam_obj.location
    cam_obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()


def render_previews(
    assets: dict[str, bpy.types.Object],
    stats: dict[str, tuple[int, tuple[float, float, float]]],
    eevee_id: str,
) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    gdignore = PREVIEW_DIR / ".gdignore"
    if not gdignore.exists():
        gdignore.write_text("", encoding="utf-8")

    scene = bpy.context.scene
    scene.render.engine = eevee_id
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    world = bpy.data.worlds.new("StudioWorld")
    scene.world = world
    bg = ensure_node_tree(world).nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.042, 0.046, 0.056, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    studio_col = make_collection("StudioPreviewRig")

    key_data = bpy.data.lights.new("StudioKey", type="SUN")
    key_data.energy = 2.8
    key_data.color = (1.0, 0.96, 0.90)
    key_obj = bpy.data.objects.new("StudioKey", key_data)
    key_obj.rotation_euler = (math.radians(46.0), math.radians(-20.0), math.radians(35.0))
    link_to_collection(key_obj, studio_col)

    rim_data = bpy.data.lights.new("StudioRim", type="AREA")
    rim_data.energy = 480.0
    rim_data.size = 6.0
    rim_data.color = (0.72, 0.85, 1.0)
    rim_obj = bpy.data.objects.new("StudioRim", rim_data)
    rim_obj.location = (6.0, 8.0, 6.2)
    point_camera_at(rim_obj, Vector((0.0, 0.0, 0.8)))
    link_to_collection(rim_obj, studio_col)

    fill_data = bpy.data.lights.new("StudioFill", type="AREA")
    fill_data.energy = 210.0
    fill_data.size = 7.0
    fill_data.color = (0.86, 0.89, 0.96)
    fill_obj = bpy.data.objects.new("StudioFill", fill_data)
    fill_obj.location = (-6.5, -7.0, 4.5)
    point_camera_at(fill_obj, Vector((0.0, 0.0, 0.8)))
    link_to_collection(fill_obj, studio_col)

    bm_pad = bmesh.new()
    bmesh.ops.create_cone(bm_pad, cap_ends=True, cap_tris=False, segments=32, radius1=5.4, radius2=5.4, depth=0.06, matrix=Matrix.Translation((0.0, 0.0, -0.032)))
    m_pad = bpy.data.meshes.new("StudioPad")
    bm_pad.to_mesh(m_pad)
    bm_pad.free()
    pad_obj = bpy.data.objects.new("StudioPad", m_pad)
    link_to_collection(pad_obj, studio_col)
    pad_mat = bpy.data.materials.new("Mat_StudioPad")
    p_bsdf = ensure_node_tree(pad_mat).nodes.get("Principled BSDF")
    if p_bsdf:
        p_bsdf.inputs["Base Color"].default_value = (0.065, 0.072, 0.082, 1.0)
        p_bsdf.inputs["Roughness"].default_value = 0.94
    pad_obj.data.materials.append(pad_mat)

    gauge_obj = build_player_scale_gauge("ScaleGauge_175cm", 1.75, studio_col)

    cam_data = bpy.data.cameras.new("PreviewCam")
    cam_data.lens = 36.0
    cam_obj = bpy.data.objects.new("PreviewCam", cam_data)
    link_to_collection(cam_obj, studio_col)
    scene.camera = cam_obj

    scene.render.resolution_x = 960
    scene.render.resolution_y = 540

    for a in assets.values():
        a.hide_render = True
        a.location = (0.0, 0.0, 0.0)

    sheet_order = [
        ("plane_fuselage_split", "FUSELAGE SPLIT V2 (ZONA 0A)", Vector((-5.4, -7.2, 4.2)), Vector((0.2, 0.0, 0.90)), Vector((-3.6, -1.6, 0.0))),
        ("plane_cockpit_wreck", "COCKPIT WRECK V2 (ZONA 0B)", Vector((4.2, -5.8, 3.3)), Vector((0.0, 0.0, 0.85)), Vector((-3.4, -1.2, 0.0))),
        ("plane_wing_broken", "WING BROKEN V2 (ZONA 0C)", Vector((4.4, -6.6, 3.3)), Vector((0.1, 0.0, 0.68)), Vector((-3.5, -1.4, 0.0))),
        ("plane_engine_debris", "ENGINE DEBRIS V2 (TENGAH)", Vector((2.6, -3.7, 2.0)), Vector((0.18, 0.0, 0.52)), Vector((-2.0, -0.7, 0.0))),
    ]

    canvas_sheet = np.zeros((1080, 1920, 4), dtype=np.uint8)
    tmp_render = PREVIEW_DIR / "_tmp_tile.png"

    for idx, (key, title, cam_loc, look_tgt, gauge_loc) in enumerate(sheet_order):
        obj = assets[key]
        obj.hide_render = False
        gauge_obj.location = gauge_loc
        cam_obj.location = cam_loc
        point_camera_at(cam_obj, look_tgt)
        scene.render.filepath = str(tmp_render)
        bpy.ops.render.render(write_still=True)
        tile = load_png_as_rgba_topdown(tmp_render)

        gx = (idx % 2) * 960
        gy = (idx // 2) * 540
        canvas_sheet[gy : gy + 540, gx : gx + 960] = tile
        tris, (dx, dy, dz) = stats[key]
        draw_text_rgba(canvas_sheet, gx + 16, gy + 14, f"{title} | {tris} TRIS", (245, 225, 170, 255), scale=2)
        draw_text_rgba(canvas_sheet, gx + 16, gy + 48, f"DIM: {dx:.2f}M X {dy:.2f}M X {dz:.2f}M | GAUGE=1.75M", (175, 215, 235, 255), scale=2)
        obj.hide_render = True

    if tmp_render.exists():
        tmp_render.unlink()

    canvas_sheet[:, 959:961] = (62, 68, 78, 255)
    canvas_sheet[539:541, :] = (62, 68, 78, 255)
    sheet_path = PREVIEW_DIR / "area0_wreck_asset_sheet.png"
    save_numpy_image_png(canvas_sheet, sheet_path, "sRGB")
    print(f"[PREVIEW] Saved {sheet_path}")

    # Game-Cam Night Horror Test Render (1920x1080)
    for o in studio_col.objects:
        if o != cam_obj and o != gauge_obj:
            o.hide_render = True

    night_world = bpy.data.worlds.new("NightGameWorld")
    scene.world = night_world
    nbg = ensure_node_tree(night_world).nodes.get("Background")
    if nbg:
        nbg.inputs["Color"].default_value = (0.015, 0.025, 0.052, 1.0)
        nbg.inputs["Strength"].default_value = 0.85

    night_col = make_collection("NightGameCamRig")
    moon_d = bpy.data.lights.new("MoonLight", type="SUN")
    moon_d.energy = 0.55
    moon_d.color = (0.34, 0.46, 0.78)
    moon_o = bpy.data.objects.new("MoonLight", moon_d)
    moon_o.rotation_euler = (math.radians(42.0), math.radians(-10.0), math.radians(35.0))
    link_to_collection(moon_o, night_col)

    bm_g = bmesh.new()
    bmesh.ops.create_cube(bm_g, size=1.0, matrix=Matrix.Translation((0.0, 2.0, -0.25)) @ Matrix.Diagonal((50.0, 50.0, 0.5, 1.0)))
    m_g = bpy.data.meshes.new("NightGround")
    bm_g.to_mesh(m_g)
    bm_g.free()
    g_obj = bpy.data.objects.new("NightGround", m_g)
    g_mat = bpy.data.materials.new("Mat_NightGround")
    gb = ensure_node_tree(g_mat).nodes.get("Principled BSDF")
    if gb:
        gb.inputs["Base Color"].default_value = (0.042, 0.048, 0.055, 1.0)
        gb.inputs["Roughness"].default_value = 0.94
    g_obj.data.materials.append(g_mat)
    link_to_collection(g_obj, night_col)

    assets["plane_fuselage_split"].hide_render = False
    assets["plane_fuselage_split"].location = (0.0, -4.5, 0.0)
    assets["plane_engine_debris"].hide_render = False
    assets["plane_engine_debris"].location = (-0.6, 3.0, 0.0)
    assets["plane_engine_debris"].rotation_euler = (0.0, 0.0, math.radians(-32.0))
    assets["plane_cockpit_wreck"].hide_render = False
    assets["plane_cockpit_wreck"].location = (6.8, 4.2, 0.0)
    assets["plane_wing_broken"].hide_render = False
    assets["plane_wing_broken"].location = (-7.2, 3.5, 0.0)

    gauge_obj.hide_render = False
    gauge_obj.location = (0.0, -4.2, 0.0)

    fire_d = bpy.data.lights.new("FirePoint", type="POINT")
    fire_d.energy = 210.0
    fire_d.color = (1.0, 0.44, 0.14)
    fire_d.shadow_soft_size = 0.35
    fire_o = bpy.data.objects.new("FirePoint", fire_d)
    fire_o.location = (0.1, 2.2, 1.15)
    link_to_collection(fire_o, night_col)

    red_d = bpy.data.lights.new("CockpitRedBeacon", type="POINT")
    red_d.energy = 155.0
    red_d.color = (1.0, 0.12, 0.12)
    red_d.shadow_soft_size = 0.25
    red_o = bpy.data.objects.new("CockpitRedBeacon", red_d)
    red_o.location = (6.3, 2.6, 1.75)
    link_to_collection(red_o, night_col)

    wing_d = bpy.data.lights.new("WingColdLight", type="POINT")
    wing_d.energy = 75.0
    wing_d.color = (0.58, 0.74, 1.0)
    wing_d.shadow_soft_size = 0.45
    wing_o = bpy.data.objects.new("WingColdLight", wing_d)
    wing_o.location = (-6.5, 1.8, 1.65)
    link_to_collection(wing_o, night_col)

    # Strong flashlight beam swept toward Engine Debris + Cockpit to highlight 2048px seams/rivets & roughness!
    spot_d = bpy.data.lights.new("PlayerFlashlight", type="SPOT")
    spot_d.energy = 340.0
    spot_d.color = (1.0, 0.94, 0.84)
    spot_d.spot_size = math.radians(44.0)
    spot_d.spot_blend = 0.42
    spot_o = bpy.data.objects.new("PlayerFlashlight", spot_d)
    spot_o.location = (0.2, -3.9, 1.05)
    point_camera_at(spot_o, Vector((1.8, 3.0, 0.65)))
    link_to_collection(spot_o, night_col)

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    cam_data.lens = 35.0
    cam_obj.location = (0.0, -14.8, 6.2)
    point_camera_at(cam_obj, Vector((0.0, 1.8, 0.6)))

    tmp_gc = PREVIEW_DIR / "_tmp_gamecam.png"
    scene.render.filepath = str(tmp_gc)
    bpy.ops.render.render(write_still=True)

    gc_arr = load_png_as_rgba_topdown(tmp_gc)
    if tmp_gc.exists():
        tmp_gc.unlink()

    draw_text_rgba(gc_arr, 24, 20, "AREA 0 WRECK V2 — NIGHT HORROR GAME-CAM PREVIEW (2048 PBR + PROPS)", (245, 225, 170, 255), scale=2)
    draw_text_rgba(gc_arr, 24, 54, "LIGHTING: MOONLIGHT + ORANGE FIRE + RED BEACON + FLASHLIGHT | GAUGE=1.75M", (175, 215, 235, 255), scale=2)

    gc_path = PREVIEW_DIR / "area0_wreck_gamecam_preview.png"
    save_numpy_image_png(gc_arr, gc_path, "sRGB")
    print(f"[PREVIEW] Saved {gc_path}")

    for a in assets.values():
        a.hide_render = False
    assets["plane_fuselage_split"].location = (0.0, 0.0, 0.0)
    assets["plane_engine_debris"].location = (0.0, 6.5, 0.0)
    assets["plane_engine_debris"].rotation_euler = (0.0, 0.0, 0.0)
    assets["plane_cockpit_wreck"].location = (9.0, 4.5, 0.0)
    assets["plane_wing_broken"].location = (-9.0, 4.5, 0.0)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for gd_p in (SCRIPT_DIR / ".gdignore", PREVIEW_DIR / ".gdignore"):
        if not gd_p.exists():
            gd_p.write_text("", encoding="utf-8")

    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER] Version: {bpy.app.version_string} | EEVEE Engine: {eevee_id}")

    tex_sets = build_pbr_texture_sets()
    mats = {
        "hull_olive": make_pbr_material("Mat_WreckHullOlive", tex_sets["hull"], (0.86, 0.88, 0.84, 1.0), metallic=0.25, uv_scale=2.2),
        "burnt_frame": make_pbr_material("Mat_WreckBurntFrame", tex_sets["burnt"], (0.74, 0.74, 0.74, 1.0), metallic=0.38, uv_scale=2.2),
        "scorched_soot": make_pbr_material("Mat_WreckScorchedSoot", tex_sets["burnt"], (0.34, 0.32, 0.30, 1.0), metallic=0.14, uv_scale=2.4),
        "shattered_glass": make_glass_shard_material(),
    }

    wreck_col = make_collection("Area0PlaneWreck")
    assets = {
        "plane_fuselage_split": build_fuselage_split(mats, wreck_col),
        "plane_cockpit_wreck": build_cockpit_wreck(mats, wreck_col),
        "plane_wing_broken": build_wing_broken(mats, wreck_col),
        "plane_engine_debris": build_engine_debris(mats, wreck_col),
    }

    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== GLB EXPORT SUMMARY V2 ===")
    for name, obj in assets.items():
        tris = count_mesh_tris(obj)
        dx, dy, dz = get_world_dims(obj)
        stats[name] = (tris, (dx, dy, dz))
        glb_path = OUT_DIR / f"{name}.glb"
        export_single_glb(obj, glb_path)
        print(f"  [GLB] {glb_path.name:28s} | {tris:5d} tris | Dim(X,Y,Z)=({dx:.2f}m x {dy:.2f}m x {dz:.2f}m)")

    render_previews(assets, stats, eevee_id)

    blend_path = OUT_DIR / "area_0_plane_wreck.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[BLEND] Saved {blend_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
