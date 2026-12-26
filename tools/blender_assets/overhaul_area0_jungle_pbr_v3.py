#!/usr/bin/env python3
"""
Blender 5.3.1 Texture & Material PBR Overhaul (v3) for `res://assets/models/env_tropical_jungle/`:
  - Preserves ALL v2/v1 geometries from existing GLBs (re-imports cleanly, swaps/upgrades 5 dedicated
    high-contrast Scharr-normal PBR material sets with baked micro-AO & Non-Color Roughness/Normal,
    packs all textures into GLBs, and fixes UV consistency where needed).
  - Generates 2048x2048 tileable `jungle_mud_floor_*` (clods, pebbles, skid grooves, leaves, wet gloss 0.16-0.32).
  - Renders 3 EEVEE 1920x1080 audit PNGs:
      1) jungle_texture_closeup_sheet.png (2x2 raking-light PBR inspection)
      2) jungle_env_kit_sheet.png (all 10 assets w/ ground shadows)
      3) area0_full_diorama_gamecam.png (Moonlight SUN + Bounded Volumetric Fog Box + Active Shadows on all assets)

Strict Isolation:
  - ZERO edits to Godot scenes/scripts, C-130 GLBs (`area_0_c130_wreck/`), or 4 Pickup GLBs (`area_0_pickups/`).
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
    "&": ["01100", "10010", "10100", "01000", "10101", "10010", "01101"],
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


# ---------------------------------------------------------------------------
# High-Detail Vectorized Procedural Noise: FBM, Ridged, Seamless Worley F1/F2, Scharr Normal
# ---------------------------------------------------------------------------
def fbm_noise_2d(res: int, seed: int, octaves: list[tuple[int, float]], stretch_x: float = 1.0, stretch_y: float = 1.0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    acc = np.zeros((res, res), dtype=np.float32)
    w_sum = 0.0
    yy, xx = np.mgrid[0:res, 0:res]
    for freq, amp in octaves:
        fx_n = max(2, int(round(freq * stretch_x)))
        fy_n = max(2, int(round(freq * stretch_y)))
        grid = rng.random((fy_n, fx_n), dtype=np.float32)
        fx = (xx.astype(np.float32) / res) * fx_n
        fy = (yy.astype(np.float32) / res) * fy_n
        x0 = np.floor(fx).astype(np.int32) % fx_n
        y0 = np.floor(fy).astype(np.int32) % fy_n
        x1 = (x0 + 1) % fx_n
        y1 = (y0 + 1) % fy_n
        tx = fx - np.floor(fx)
        ty = fy - np.floor(fy)
        tx = tx * tx * (3.0 - 2.0 * tx)
        ty = ty * ty * (3.0 - 2.0 * ty)
        vx0 = grid[y0, x0] * (1.0 - tx) + grid[y0, x1] * tx
        vx1 = grid[y1, x0] * (1.0 - tx) + grid[y1, x1] * tx
        acc += (vx0 * (1.0 - ty) + vx1 * ty) * amp
        w_sum += amp
    return np.clip(acc / max(1e-5, w_sum), 0.0, 1.0)


def worley_2d(res: int, cells_x: int, cells_y: int, seed: int, warp_u: np.ndarray | None = None, warp_v: np.ndarray | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Seamless tiled 2D Worley/Voronoi returning (F1, F2 - F1) for sharp cellular cracks & clods."""
    rng = np.random.default_rng(seed)
    pts_x = rng.uniform(0.10, 0.90, (cells_y, cells_x)).astype(np.float32)
    pts_y = rng.uniform(0.10, 0.90, (cells_y, cells_x)).astype(np.float32)

    yy, xx = np.mgrid[0:res, 0:res]
    u = xx.astype(np.float32) / res
    v = yy.astype(np.float32) / res
    if warp_u is not None:
        u = np.mod(u + warp_u, 1.0)
    if warp_v is not None:
        v = np.mod(v + warp_v, 1.0)

    gx = u * cells_x
    gy = v * cells_y
    cx0 = np.floor(gx).astype(np.int32) % cells_x
    cy0 = np.floor(gy).astype(np.int32) % cells_y
    fx = gx - np.floor(gx)
    fy = gy - np.floor(gy)

    d1 = np.full((res, res), 9.0, dtype=np.float32)
    d2 = np.full((res, res), 9.0, dtype=np.float32)
    for dy in (-1, 0, 1):
        ny = (cy0 + dy) % cells_y
        for dx in (-1, 0, 1):
            nx = (cx0 + dx) % cells_x
            px = dx + pts_x[ny, nx] - fx
            py = dy + pts_y[ny, nx] - fy
            dist = np.sqrt(px * px + py * py)
            mask1 = dist < d1
            d2 = np.where(mask1, d1, np.minimum(d2, dist))
            d1 = np.where(mask1, dist, d1)
    return d1, np.clip(d2 - d1, 0.0, 2.0)


def scharr_normal_rgba(height_map: np.ndarray, strength: float = 5.0) -> np.ndarray:
    """High-precision 3x3 Scharr gradient -> Normal RGBA map (crisp pores, cracks & fibers)."""
    h, w = height_map.shape
    l_m1 = np.roll(np.roll(height_map, 1, axis=0), 1, axis=1)
    l_0 = np.roll(height_map, 1, axis=1)
    l_p1 = np.roll(np.roll(height_map, -1, axis=0), 1, axis=1)
    r_m1 = np.roll(np.roll(height_map, 1, axis=0), -1, axis=1)
    r_0 = np.roll(height_map, -1, axis=1)
    r_p1 = np.roll(np.roll(height_map, -1, axis=0), -1, axis=1)
    u_0 = np.roll(height_map, 1, axis=0)
    d_0 = np.roll(height_map, -1, axis=0)

    gx = ((3.0 * (r_m1 - l_m1) + 10.0 * (r_0 - l_0) + 3.0 * (r_p1 - l_p1)) / 32.0) * strength
    gy = ((3.0 * (l_p1 - l_m1) + 10.0 * (d_0 - u_0) + 3.0 * (r_p1 - r_m1)) / 32.0) * strength
    nx = -gx
    ny = -gy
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
# 5 Dedicated V3 High-Detail PBR Texture Sets
# ---------------------------------------------------------------------------
def build_v3_rock_textures() -> dict[str, bpy.types.Image]:
    """1) Volcanic Basalt + Voronoi Sharp Fissures + Mineral Speckles + Moss & Pale Lichen (1024x1024)."""
    res = 1024
    n_mac = fbm_noise_2d(res, 4101, [(6, 0.50), (16, 0.32), (38, 0.18)])
    n_mic = fbm_noise_2d(res, 4102, [(48, 0.45), (120, 0.35), (260, 0.20)])
    n_moss = fbm_noise_2d(res, 4103, [(5, 0.50), (14, 0.34), (36, 0.16)])

    # Domain-warped multi-scale Voronoi cracks
    wu = (n_mac - 0.5) * 0.08
    wv = (n_mic - 0.5) * 0.04
    f1_big, edge_big = worley_2d(res, 6, 6, 4110, wu, wv)
    f1_med, edge_med = worley_2d(res, 15, 15, 4111, wu * 0.6, wv * 0.6)

    crack_big = np.clip(1.0 - edge_big / 0.055, 0.0, 1.0) ** 1.4
    crack_med = np.clip(1.0 - edge_med / 0.045, 0.0, 1.0) ** 1.6
    cracks = np.maximum(crack_big, crack_med * 0.72)
    pores = np.clip((0.28 - n_mic) / 0.28, 0.0, 1.0) ** 2.0

    # Basalt/Andesite base (#2d3032 .. #474a4d -> 45..74) + edge-wear highlights on ridge crests
    ridge_crest = np.clip((edge_big - 0.05) * 4.5, 0.0, 1.0) * n_mac
    speckle = (n_mic > 0.76).astype(np.float32) * 0.35
    col = np.zeros((res, res, 3), dtype=np.float32)
    col[:, :, 0] = 43.0 + n_mac * 22.0 + ridge_crest * 24.0 + speckle * 32.0
    col[:, :, 1] = 46.0 + n_mac * 22.0 + ridge_crest * 25.0 + speckle * 32.0
    col[:, :, 2] = 48.0 + n_mac * 23.0 + ridge_crest * 24.0 + speckle * 30.0

    # Baked micro-AO inside Voronoi cracks & pitted pores!
    ao = 1.0 - cracks * 0.68 - pores * 0.32
    col *= ao[:, :, None]

    # Damp olive moss (#273d1e .. #364f24) + pale lichen crusts (#6c7563) in fissures & upper patches
    moss_m = np.clip((n_moss - 0.50 + crack_med * 0.25) * 2.6, 0.0, 0.90)
    moss_rgb = np.stack([36.0 + n_mic * 18.0, 56.0 + n_mic * 26.0, 28.0 + n_mic * 12.0], axis=-1)
    col = col * (1.0 - moss_m[:, :, None]) + moss_rgb * moss_m[:, :, None]

    lichen_m = np.clip((n_mic - 0.72) * (n_moss - 0.48) * 9.0, 0.0, 0.75)
    col = col * (1.0 - lichen_m[:, :, None]) + np.array([104.0, 114.0, 96.0]) * lichen_m[:, :, None]

    base_u8 = np.dstack([np.clip(col, 10, 138).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])

    # Roughness: wet basalt facets (0.48-0.65) vs matte moss/cracks (0.85-0.95)
    rough = 0.54 + (n_mic - 0.5) * 0.14 - ridge_crest * 0.08
    rough = rough * (1.0 - np.maximum(moss_m, cracks * 0.8)) + 0.90 * np.maximum(moss_m, cracks * 0.8)
    rough_u8 = np.clip(rough * 255.0, 118, 244).astype(np.uint8)
    rough_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)

    h_map = 0.56 + (1.0 - f1_big) * 0.22 + (n_mic - 0.5) * 0.16 - cracks * 0.48 - pores * 0.18 + moss_m * 0.10
    norm_rgba = scharr_normal_rgba(h_map, strength=7.8)

    return {
        "base": save_numpy_image_png(base_u8, ENV_TEX_DIR / "tex_v3_rock_basecolor.png", "sRGB"),
        "rough": save_numpy_image_png(rough_rgba, ENV_TEX_DIR / "tex_v3_rock_roughness.png", "Non-Color"),
        "norm": save_numpy_image_png(norm_rgba, ENV_TEX_DIR / "tex_v3_rock_normal.png", "Non-Color"),
    }


def build_v3_bark_and_split_textures() -> dict[str, dict[str, bpy.types.Image]]:
    """2) Deep Ridged Jungle Bark + Muddy/Charred Split Wood + Ringed Palm Trunk (1024x1024 each)."""
    res = 1024
    n_mac = fbm_noise_2d(res, 4201, [(6, 0.50), (16, 0.34), (42, 0.16)])
    n_mic = fbm_noise_2d(res, 4202, [(44, 0.45), (112, 0.35), (240, 0.20)])
    n_moss = fbm_noise_2d(res, 4203, [(8, 0.52), (22, 0.32), (54, 0.16)])
    yy, xx = np.mgrid[0:res, 0:res]

    # --- A) Deep Vertical Ridged Jungle Bark ---
    wu = (n_mac - 0.5) * 0.06
    wv = (n_mic - 0.5) * 0.03
    f1_bark, edge_bark = worley_2d(res, 22, 5, 4210, wu, wv)
    furrow_sin = np.abs(np.sin((xx.astype(np.float32) / res) * math.tau * 22.0 + n_mac * 4.2))
    deep_groove = np.clip(1.0 - edge_bark / 0.075, 0.0, 1.0) * 0.65 + np.clip(1.0 - furrow_sin / 0.28, 0.0, 1.0) * 0.55
    deep_groove = np.clip(deep_groove, 0.0, 1.0)

    bark_c = np.zeros((res, res, 3), dtype=np.float32)
    bark_c[:, :, 0] = 44.0 + n_mac * 22.0 + (1.0 - deep_groove) * 18.0 + (n_mic - 0.5) * 12.0
    bark_c[:, :, 1] = 39.0 + n_mac * 19.0 + (1.0 - deep_groove) * 16.0 + (n_mic - 0.5) * 10.0
    bark_c[:, :, 2] = 32.0 + n_mac * 14.0 + (1.0 - deep_groove) * 12.0 + (n_mic - 0.5) * 8.0
    bark_c *= (1.0 - deep_groove * 0.66)[:, :, None]  # Baked dark furrow AO!

    moss_b = np.clip((n_moss - 0.54 + deep_groove * 0.14) * 2.5, 0.0, 0.80)
    bark_c = bark_c * (1.0 - moss_b[:, :, None]) + np.array([38.0, 56.0, 29.0]) * moss_b[:, :, None]
    bark_base = np.dstack([np.clip(bark_c, 12, 92).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])

    bark_r = np.clip((0.72 + deep_groove * 0.16 - moss_b * 0.12 + (n_mic - 0.5) * 0.10) * 255.0, 130, 240).astype(np.uint8)
    bark_rough = np.stack([bark_r, bark_r, bark_r, np.full_like(bark_r, 255)], axis=-1)
    h_bark = 0.55 + (1.0 - deep_groove) * 0.34 + (n_mic - 0.5) * 0.14
    bark_norm = scharr_normal_rgba(h_bark, strength=7.5)

    # --- B) Splintered Split Timber (fibrous grain + mud + charred rim) ---
    fibers = fbm_noise_2d(res, 4220, [(10, 0.40), (26, 0.35), (72, 0.25)], stretch_x=0.30, stretch_y=3.2)
    spl_groove = np.clip((0.44 - fibers) / 0.44, 0.0, 1.0) ** 1.5
    spl_c = np.zeros((res, res, 3), dtype=np.float32)
    spl_c[:, :, 0] = 74.0 + fibers * 26.0 + (n_mic - 0.5) * 14.0
    spl_c[:, :, 1] = 61.0 + fibers * 22.0 + (n_mic - 0.5) * 12.0
    spl_c[:, :, 2] = 47.0 + fibers * 17.0 + (n_mic - 0.5) * 10.0
    spl_c *= (1.0 - spl_groove * 0.56)[:, :, None]
    mud_s = np.clip((n_mac - 0.52) * 2.1, 0.0, 0.68)
    spl_c = spl_c * (1.0 - mud_s[:, :, None]) + np.array([38.0, 32.0, 25.0]) * mud_s[:, :, None]

    spl_base = np.dstack([np.clip(spl_c, 16, 112).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    spl_r = np.clip((0.82 + spl_groove * 0.10 + (n_mic - 0.5) * 0.08) * 255.0, 160, 245).astype(np.uint8)
    spl_rough = np.stack([spl_r, spl_r, spl_r, np.full_like(spl_r, 255)], axis=-1)
    spl_norm = scharr_normal_rgba(0.5 + fibers * 0.42 + (n_mic - 0.5) * 0.10, strength=7.2)

    # --- C) Ringed Palm Trunk Scars (horizontal concentric rings along V) ---
    v_f = yy.astype(np.float32) / res
    ring_phase = (v_f * 18.0 + n_mac * 0.45) % 1.0
    ring_step = np.clip(ring_phase, 0.0, 1.0)
    ring_crease = np.exp(-((ring_phase / 0.12) ** 2))
    palm_c = np.zeros((res, res, 3), dtype=np.float32)
    palm_c[:, :, 0] = 46.0 + ring_step * 22.0 + (n_mic - 0.5) * 12.0
    palm_c[:, :, 1] = 43.0 + ring_step * 20.0 + (n_mic - 0.5) * 11.0
    palm_c[:, :, 2] = 36.0 + ring_step * 15.0 + (n_mic - 0.5) * 9.0
    palm_c *= (1.0 - ring_crease * 0.62)[:, :, None]
    palm_c = palm_c * (1.0 - moss_b[:, :, None] * 0.75) + np.array([38.0, 52.0, 29.0]) * (moss_b[:, :, None] * 0.75)
    palm_base = np.dstack([np.clip(palm_c, 14, 90).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    palm_r = np.clip((0.72 + ring_crease * 0.16 + (n_mic - 0.5) * 0.10) * 255.0, 130, 238).astype(np.uint8)
    palm_rough = np.stack([palm_r, palm_r, palm_r, np.full_like(palm_r, 255)], axis=-1)
    palm_norm = scharr_normal_rgba(0.5 + ring_step * 0.30 - ring_crease * 0.36 + (n_mic - 0.5) * 0.12, strength=7.0)

    return {
        "bark": {
            "base": save_numpy_image_png(bark_base, ENV_TEX_DIR / "tex_v3_bark_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(bark_rough, ENV_TEX_DIR / "tex_v3_bark_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(bark_norm, ENV_TEX_DIR / "tex_v3_bark_normal.png", "Non-Color"),
        },
        "split": {
            "base": save_numpy_image_png(spl_base, ENV_TEX_DIR / "tex_v3_splitwood_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(spl_rough, ENV_TEX_DIR / "tex_v3_splitwood_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(spl_norm, ENV_TEX_DIR / "tex_v3_splitwood_normal.png", "Non-Color"),
        },
        "palm": {
            "base": save_numpy_image_png(palm_base, ENV_TEX_DIR / "tex_v3_palm_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(palm_rough, ENV_TEX_DIR / "tex_v3_palm_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(palm_norm, ENV_TEX_DIR / "tex_v3_palm_normal.png", "Non-Color"),
        },
    }


def build_v3_foliage_textures() -> dict[str, dict[str, bpy.types.Image]]:
    """
    4) Detailed Tropical Foliage PBR Sets (1024x1024):
       - A) Solid Leaf Blade (`palm_fronds`, `fern_cluster`, `broadleaf_bush`): crisp central midrib + pinnate lateral veins, wet waxy sheen (0.35-0.55) + brownish edge wear.
       - B) Alpha-Clipped Leaf Spray (`tree_tall_a/b` v2): upgraded sharp pinnate veins, micro-AO at stem base, waxy specular highlights & Scharr normal veins!
    """
    res = 1024
    n_mac = fbm_noise_2d(res, 4301, [(8, 0.50), (20, 0.34), (48, 0.16)])
    n_mic = fbm_noise_2d(res, 4302, [(44, 0.45), (108, 0.35), (240, 0.20)])
    yy, xx = np.mgrid[0:res, 0:res]

    # --- A) Solid Leaf Blade (U=0.5 center midrib, V=0..1 base to tip) ---
    u_abs = np.abs(xx.astype(np.float32) / res - 0.5) * 2.0  # 0 at midrib -> 1 at outer leaf margin
    v_tip = 1.0 - (yy.astype(np.float32) / res)              # 0 at base (bottom) -> 1 at tip (top)
    midrib = np.exp(-((u_abs / 0.055) ** 2)) * (1.0 - v_tip * 0.35)
    # Angled pinnate lateral veins radiating cleanly from center midrib
    vein_wave = np.sin((v_tip * 20.0 - u_abs * 3.8) * math.pi)
    lat_vein = np.clip((vein_wave - 0.72) / 0.28, 0.0, 1.0) * np.clip(1.0 - u_abs * 0.35, 0.2, 1.0)

    leaf_c = np.zeros((res, res, 3), dtype=np.float32)
    base_ao = 0.68 + 0.32 * np.clip(v_tip * 1.4, 0.0, 1.0)
    leaf_c[:, :, 0] = (17.0 + v_tip * 16.0 + n_mac * 12.0) * base_ao
    leaf_c[:, :, 1] = (31.0 + v_tip * 26.0 + n_mac * 18.0) * base_ao
    leaf_c[:, :, 2] = (16.0 + v_tip * 10.0 + n_mac * 8.0) * base_ao
    # Highlight ribs & lateral veins slightly lighter olive-green
    vein_tot = np.maximum(midrib, lat_vein * 0.70)
    leaf_c = leaf_c * (1.0 - vein_tot[:, :, None] * 0.38) + np.array([48.0, 68.0, 32.0]) * (vein_tot[:, :, None] * 0.38)
    # Subtle muddy/dry brown blotches along some outer leaf margins
    dry_edge = np.clip((u_abs - 0.58) * 2.5 * (n_mac - 0.45) * 3.2, 0.0, 0.72)
    leaf_c = leaf_c * (1.0 - dry_edge[:, :, None]) + np.array([58.0, 44.0, 26.0]) * dry_edge[:, :, None]

    blade_base = np.dstack([np.clip(leaf_c, 10, 96).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    # Wet waxy roughness (0.36 - 0.55) vs rougher dried brown edge (0.82)
    blade_rf = 0.44 + (n_mic - 0.5) * 0.12 - midrib * 0.06
    blade_rf = blade_rf * (1.0 - dry_edge) + 0.84 * dry_edge
    blade_ru = np.clip(blade_rf * 255.0, 88, 224).astype(np.uint8)
    blade_rough = np.stack([blade_ru, blade_ru, blade_ru, np.full_like(blade_ru, 255)], axis=-1)
    h_blade = 0.48 + midrib * 0.38 + lat_vein * 0.18 + (n_mic - 0.5) * 0.06
    blade_norm = scharr_normal_rgba(h_blade, strength=5.6)

    # --- B) Alpha-Clipped Branch Spray Texture (34 sharp drip-tip veined leaves) ---
    alpha = np.zeros((res, res), dtype=np.float32)
    twig_mask = np.zeros((res, res), dtype=np.float32)
    leaf_shade = np.zeros((res, res), dtype=np.float32)
    vein_h = np.zeros((res, res), dtype=np.float32)
    dry_blotch = np.zeros((res, res), dtype=np.float32)

    def paint_seg(p0: tuple[float, float], p1: tuple[float, float], r0: float, r1: float) -> None:
        vx, vy = p1[0] - p0[0], p1[1] - p0[1]
        L2 = max(1e-3, vx * vx + vy * vy)
        bx0, bx1 = max(0, int(min(p0[0], p1[0]) - r0 - 4)), min(res, int(max(p0[0], p1[0]) + r0 + 5))
        by0, by1 = max(0, int(min(p0[1], p1[1]) - r0 - 4)), min(res, int(max(p0[1], p1[1]) + r0 + 5))
        gx, gy = xx[by0:by1, bx0:bx1], yy[by0:by1, bx0:bx1]
        t = np.clip(((gx - p0[0]) * vx + (gy - p0[1]) * vy) / L2, 0.0, 1.0)
        dist = np.sqrt((gx - (p0[0] + t * vx)) ** 2 + (gy - (p0[1] + t * vy)) ** 2)
        hit = dist <= (r0 * (1.0 - t) + r1 * t)
        twig_mask[by0:by1, bx0:bx1][hit] = 1.0
        alpha[by0:by1, bx0:bx1][hit] = 1.0
        vein_h[by0:by1, bx0:bx1][hit] = np.maximum(vein_h[by0:by1, bx0:bx1][hit], 0.52)

    def paint_veined_leaf(base: tuple[float, float], ang: float, length: float, width: float, shade_val: float, seed_v: float) -> None:
        ca, sa = math.cos(ang), math.sin(ang)
        tip_x, tip_y = base[0] + ca * length, base[1] + sa * length
        bx0, bx1 = max(0, int(min(base[0], tip_x) - width - 12)), min(res, int(max(base[0], tip_x) + width + 12))
        by0, by1 = max(0, int(min(base[1], tip_y) - width - 12)), min(res, int(max(base[1], tip_y) + width + 12))
        if bx1 <= bx0 or by1 <= by0:
            return
        gx = xx[by0:by1, bx0:bx1].astype(np.float32) - base[0]
        gy = yy[by0:by1, bx0:bx1].astype(np.float32) - base[1]
        u = (gx * ca + gy * sa) / max(1.0, length)
        v = (-gx * sa + gy * ca) / max(1.0, width * 0.5)
        curve_off = 0.14 * np.sin(np.clip(u, 0.0, 1.0) * math.pi) * (1.0 if seed_v > 0.5 else -1.0)
        vc = np.abs(v - curve_off)
        uc = np.clip(u, 0.0, 1.0)
        half_w = np.sin((uc ** 0.72) * math.pi) * ((1.0 - uc * 0.35) ** 0.65) * 1.06 * (0.94 + 0.06 * np.sin(uc * 26.0))
        inside = (u >= 0.0) & (u <= 1.0) & (vc <= half_w)
        if not np.any(inside):
            return
        alpha[by0:by1, bx0:bx1][inside] = 1.0
        twig_mask[by0:by1, bx0:bx1][inside] = 0.0
        m_rib = np.exp(-((vc / 0.085) ** 2)) * (1.0 - uc * 0.35)
        l_vein = np.clip((np.sin((uc * 14.0 - vc * 2.4) * math.pi) - 0.62) / 0.38, 0.0, 1.0)
        # Micro-AO darker at stem base + lighter tip + bright vein relief
        lsh = np.clip(shade_val * (0.65 + 0.45 * uc) + np.maximum(m_rib, l_vein * 0.65) * 0.25, 0.0, 1.0)
        leaf_shade[by0:by1, bx0:bx1][inside] = lsh[inside]
        vh = 0.22 + m_rib * 0.48 + l_vein * 0.24
        vein_h[by0:by1, bx0:bx1][inside] = vh[inside]
        if seed_v > 0.72:
            db = np.clip((uc - 0.62) * 2.5 * (vc * 1.2), 0.0, 0.65)
            dry_blotch[by0:by1, bx0:bx1][inside] = db[inside]

    main_pts = [(512, 995), (522, 810), (506, 610), (518, 415), (504, 240), (512, 120)]
    for i in range(len(main_pts) - 1):
        paint_seg(main_pts[i], main_pts[i + 1], 11.0 - i * 1.4, 9.6 - i * 1.4)
    twig_branches = [
        ((518, 860), (245, 735), 7.5, 2.5), ((516, 820), (790, 695), 7.5, 2.5),
        ((508, 665), (175, 505), 7.0, 2.2), ((510, 615), (845, 455), 7.0, 2.2),
        ((515, 460), (225, 290), 6.2, 2.0), ((514, 420), (805, 265), 6.2, 2.0),
        ((506, 265), (330, 125), 5.0, 1.8), ((508, 240), (700, 115), 5.0, 1.8),
    ]
    rng = random.Random(2205)
    for b0, b1, r0, r1 in twig_branches:
        paint_seg(b0, b1, r0, r1)
        b_ang = math.atan2(b1[1] - b0[1], b1[0] - b0[0])
        for k in range(5):
            tk = 0.25 + (k / 4.0) * 0.72
            bx, by = b0[0] + (b1[0] - b0[0]) * tk, b0[1] + (b1[1] - b0[1]) * tk
            for side in (-1.0, 1.0):
                if k == 4 and side < 0:
                    continue
                la = b_ang + side * rng.uniform(0.48, 0.92)
                llen = rng.uniform(118.0, 182.0) * (1.0 - 0.16 * tk)
                paint_veined_leaf((bx, by), la, llen, llen * rng.uniform(0.32, 0.42), rng.uniform(0.28, 0.80), rng.random())
        paint_veined_leaf(b1, b_ang + rng.uniform(-0.14, 0.14), rng.uniform(140.0, 185.0), 56.0, rng.uniform(0.45, 0.85), rng.random())
    for da in (-0.55, 0.0, 0.55):
        paint_veined_leaf((510, 130), -math.pi * 0.5 + da, rng.uniform(135.0, 175.0), 52.0, rng.uniform(0.50, 0.88), rng.random())

    sp_c = np.zeros((res, res, 3), dtype=np.float32)
    gm = np.clip(leaf_shade * 0.76 + n_mac * 0.24, 0.0, 1.0)
    sp_c[:, :, 0] = 15.0 + gm * 28.0
    sp_c[:, :, 1] = 28.0 + gm * 38.0
    sp_c[:, :, 2] = 16.0 + gm * 18.0
    sp_c = sp_c * (1.0 - dry_blotch[:, :, None]) + np.array([60.0, 46.0, 26.0]) * dry_blotch[:, :, None]
    is_tw = twig_mask > 0.5
    sp_c[is_tw] = np.array([46.0, 38.0, 30.0]) + n_mic[is_tw, None] * 14.0

    sp_base = np.empty((res, res, 4), dtype=np.uint8)
    sp_base[:, :, :3] = np.clip(sp_c, 10, 98).astype(np.uint8)
    sp_base[:, :, 3] = np.where(alpha > 0.5, 255, 0).astype(np.uint8)

    # Wet waxy roughness (0.36 - 0.54)
    sp_rf = 0.45 - leaf_shade * 0.08 + (n_mic - 0.5) * 0.10 + dry_blotch * 0.34
    sp_rf[is_tw] = 0.82
    sp_ru = np.clip(sp_rf * 255.0, 88, 230).astype(np.uint8)
    sp_rough = np.stack([sp_ru, sp_ru, sp_ru, np.full_like(sp_ru, 255)], axis=-1)
    sp_norm = scharr_normal_rgba(vein_h + (n_mic - 0.5) * 0.06, strength=5.8)

    return {
        "blade": {
            "base": save_numpy_image_png(blade_base, ENV_TEX_DIR / "tex_v3_leaf_blade_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(blade_rough, ENV_TEX_DIR / "tex_v3_leaf_blade_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(blade_norm, ENV_TEX_DIR / "tex_v3_leaf_blade_normal.png", "Non-Color"),
        },
        "spray": {
            "base": save_numpy_image_png(sp_base, ENV_TEX_DIR / "tex_v3_leaf_spray_rgba.png", "sRGB"),
            "rough": save_numpy_image_png(sp_rough, ENV_TEX_DIR / "tex_v3_leaf_spray_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(sp_norm, ENV_TEX_DIR / "tex_v3_leaf_spray_normal.png", "Non-Color"),
        },
    }


def build_v3_mud_floor_textures() -> dict[str, bpy.types.Image]:
    """
    5) 2048x2048 Seamless Tileable Tropical Mud Floor & Crash Skid Texture:
       - Voronoi mud clods + embedded pebbles + directional longitudinal skid grooves + leaf litter + wet puddles (roughness 0.16..0.32!)
    """
    res = 2048
    n_mac = fbm_noise_2d(res, 4501, [(6, 0.50), (16, 0.34), (40, 0.16)])
    n_mic = fbm_noise_2d(res, 4502, [(48, 0.45), (120, 0.35), (260, 0.20)])
    n_wet = fbm_noise_2d(res, 4503, [(5, 0.55), (13, 0.30), (30, 0.15)])
    n_skid = fbm_noise_2d(res, 4504, [(14, 0.42), (38, 0.34), (92, 0.24)], stretch_x=2.6, stretch_y=0.35)

    # Churned Voronoi mud clods & small pebbles
    f1_clod, edge_clod = worley_2d(res, 20, 20, 4510, (n_mac - 0.5) * 0.05, (n_mic - 0.5) * 0.05)
    f1_peb, _ = worley_2d(res, 56, 56, 4511)
    clod_seams = np.clip(1.0 - edge_clod / 0.09, 0.0, 1.0)
    pebble_dots = np.clip((0.18 - f1_peb) / 0.18, 0.0, 1.0) ** 1.5

    # Directional skid scratch grooves
    skid_ruts = np.clip((0.42 - n_skid) / 0.42, 0.0, 1.0)

    col = np.zeros((res, res, 3), dtype=np.float32)
    col[:, :, 0] = 28.0 + n_mac * 20.0 + (n_mic - 0.5) * 12.0 + pebble_dots * 28.0
    col[:, :, 1] = 26.0 + n_mac * 18.0 + (n_mic - 0.5) * 11.0 + pebble_dots * 26.0
    col[:, :, 2] = 21.0 + n_mac * 13.0 + (n_mic - 0.5) * 8.0 + pebble_dots * 24.0

    # Baked micro-AO inside clod seams & skid ruts
    ao = 1.0 - clod_seams * 0.34 - skid_ruts * 0.24
    col *= ao[:, :, None]

    # Moss & fallen leaf/twig litter
    moss_m = np.clip((fbm_noise_2d(res, 4505, [(7, 0.52), (18, 0.32), (44, 0.16)]) - 0.56) * 2.5, 0.0, 0.72)
    col = col * (1.0 - moss_m[:, :, None]) + np.array([34.0, 46.0, 26.0]) * moss_m[:, :, None]

    rng = np.random.default_rng(4590)
    leaf_mask = np.zeros((res, res), dtype=np.float32)
    twig_mask = np.zeros((res, res), dtype=np.float32)
    for _ in range(1100):
        lx, ly = int(rng.integers(0, res)), int(rng.integers(0, res))
        ang = float(rng.uniform(0.0, math.tau))
        ca, sa = math.cos(ang), math.sin(ang)
        rx, ry = int(rng.integers(10, 24)), int(rng.integers(4, 9))
        for dy_l in range(-rx, rx + 1):
            for dx_l in range(-rx, rx + 1):
                if ((dx_l * ca + dy_l * sa) / rx) ** 2 + ((-dx_l * sa + dy_l * ca) / ry) ** 2 <= 1.0:
                    leaf_mask[(ly + dy_l) % res, (lx + dx_l) % res] = 1.0
    for _ in range(320):
        sx, sy = int(rng.integers(0, res)), int(rng.integers(0, res))
        ang = float(rng.uniform(0.0, math.tau))
        ca, sa = math.cos(ang), math.sin(ang)
        for k in range(int(rng.integers(24, 72))):
            px, py = int(sx + ca * k) % res, int(sy + sa * k) % res
            twig_mask[py, px] = 1.0
            twig_mask[(py + 1) % res, px] = 1.0

    col = col * (1.0 - leaf_mask[:, :, None] * 0.62) + np.array([46.0, 39.0, 26.0]) * (leaf_mask[:, :, None] * 0.62)
    col = col * (1.0 - twig_mask[:, :, None] * 0.72) + np.array([38.0, 31.0, 22.0]) * (twig_mask[:, :, None] * 0.72)

    # Slick wet mud puddles (specular roughness 0.16..0.32!)
    puddle = np.clip((n_wet - 0.54) * 3.4, 0.0, 1.0)
    col *= (1.0 - puddle[:, :, None] * 0.30)

    base_u8 = np.dstack([np.clip(col, 12, 82).astype(np.uint8), np.full((res, res), 255, dtype=np.uint8)])
    rough = 0.88 + (n_mic - 0.5) * 0.08 + leaf_mask * 0.04
    rough = rough * (1.0 - puddle) + (0.18 + n_mic * 0.12) * puddle
    rough_u8 = np.clip(rough * 255.0, 42, 246).astype(np.uint8)
    rough_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)

    h_map = (
        0.54
        + (1.0 - f1_clod) * 0.24
        + pebble_dots * 0.22
        + (n_mic - 0.5) * 0.16
        - skid_ruts * 0.20
        + leaf_mask * 0.08
        + twig_mask * 0.14
    )
    h_map = h_map * (1.0 - puddle * 0.78) + 0.32 * (puddle * 0.78)
    norm_rgba = scharr_normal_rgba(h_map, strength=7.2)

    return {
        "base": save_numpy_image_png(base_u8, ENV_TEX_DIR / "jungle_mud_floor_albedo.png", "sRGB"),
        "rough": save_numpy_image_png(rough_rgba, ENV_TEX_DIR / "jungle_mud_floor_roughness.png", "Non-Color"),
        "norm": save_numpy_image_png(norm_rgba, ENV_TEX_DIR / "jungle_mud_floor_normal.png", "Non-Color"),
    }


# ---------------------------------------------------------------------------
# Shader Material Constructors
# ---------------------------------------------------------------------------
def make_pbr_mat(name: str, tex_set: dict[str, bpy.types.Image], uv_scale: float = 1.0, norm_str: float = 1.4, metallic: float = 0.02, clip_alpha: bool = False, tint: tuple[float, float, float, float] | None = None) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    if clip_alpha:
        mat.blend_method = "CLIP"
        mat.alpha_threshold = 0.5
    mat.use_backface_culling = False if clip_alpha else mat.use_backface_culling
    if clip_alpha and hasattr(mat, "use_backface_culling_shadow"):
        mat.use_backface_culling_shadow = False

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
    if clip_alpha:
        ib.extension = "CLIP"
    nt.links.new(mp.outputs["Vector"], ib.inputs["Vector"])
    if tint is not None:
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        mx.blend_type = "MULTIPLY"
        next(s for s in mx.inputs if s.name == "Factor" and s.type == "VALUE").default_value = 1.0
        next(s for s in mx.inputs if s.name == "B" and s.type == "RGBA").default_value = tint
        nt.links.new(ib.outputs["Color"], next(s for s in mx.inputs if s.name == "A" and s.type == "RGBA"))
        nt.links.new(next(s for s in mx.outputs if s.name == "Result" and s.type == "RGBA"), bsdf.inputs["Base Color"])
    else:
        nt.links.new(ib.outputs["Color"], bsdf.inputs["Base Color"])
    if clip_alpha:
        nt.links.new(ib.outputs["Alpha"], bsdf.inputs["Alpha"])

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


def make_flat_pbr_mat(name: str, rgba: tuple[float, float, float, float], rough: float = 0.90, metallic: float = 0.02) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


def make_bounded_fog_mat(name: str = "Mat_BoundedJungleFog") -> bpy.types.Material:
    """Height-gradient layered low-lying forest mist + subtle 3D noise (never blocks Sunlight!)."""
    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Color"].default_value = (0.36, 0.48, 0.62, 1.0)
    pv.inputs["Anisotropy"].default_value = 0.54
    nt.links.new(pv.outputs["Volume"], out.inputs["Volume"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

    # Generated Z = 0..1 across 16m fog domain height; keep mist thickest in bottom 0..3m (Z < 0.20)
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    e_mid = ramp.color_ramp.elements.new(0.18)
    e_mid.color = (0.42, 0.42, 0.42, 1.0)
    ramp.color_ramp.elements[-1].position = 0.55
    ramp.color_ramp.elements[-1].color = (0.06, 0.06, 0.06, 1.0)
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])

    ns = nt.nodes.new("ShaderNodeTexNoise")
    ns.inputs["Scale"].default_value = 0.14
    ns.inputs["Detail"].default_value = 3.0
    nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])

    mul_n = nt.nodes.new("ShaderNodeMath")
    mul_n.operation = "MULTIPLY"
    nt.links.new(ramp.outputs["Color"], mul_n.inputs[0])
    nt.links.new(ns.outputs["Fac"], mul_n.inputs[1])

    mul_d = nt.nodes.new("ShaderNodeMath")
    mul_d.operation = "MULTIPLY"
    mul_d.inputs[1].default_value = 0.075
    nt.links.new(mul_n.outputs["Value"], mul_d.inputs[0])
    nt.links.new(mul_d.outputs["Value"], pv.inputs["Density"])
    return mat


# ---------------------------------------------------------------------------
# Scene & UV / Material Assignment Helpers
# ---------------------------------------------------------------------------
def make_collection(name: str) -> bpy.types.Collection:
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    return col


def link_to_collection(obj: bpy.types.Object, col: bpy.types.Collection) -> None:
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    col.objects.link(obj)


def import_glb(filepath: Path, target_col: bpy.types.Collection, name: str) -> bpy.types.Object:
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(filepath))
    imported = [o for o in bpy.data.objects if o not in before]
    for o in imported:
        link_to_collection(o, target_col)
    roots = [o for o in imported if o.parent is None]
    root = roots[0] if roots else imported[0]
    root.name = name
    return root


def export_glb(obj: bpy.types.Object, filepath: Path) -> None:
    orig = obj.location.copy()
    obj.location = (0.0, 0.0, 0.0)
    bpy.ops.object.select_all(action="DESELECT")

    def sel(o: bpy.types.Object) -> None:
        o.select_set(True)
        for ch in o.children:
            sel(ch)

    sel(obj)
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


def reproject_box_uv(obj: bpy.types.Object, scale_uv: float = 0.85, mat_indices: set[int] | None = None) -> None:
    """Apply clean uniform triplanar world-scale box UVs so rocks & split wood never stretch."""
    for ch in ([obj] + list(obj.children)):
        if ch.type != "MESH":
            continue
        bm = bmesh.new()
        bm.from_mesh(ch.data)
        bm.faces.ensure_lookup_table()
        bm.normal_update()
        uv_l = bm.loops.layers.uv.verify()
        for f in bm.faces:
            if mat_indices is not None and f.material_index not in mat_indices:
                continue
            fn = f.normal
            ax, ay, az = abs(fn.x), abs(fn.y), abs(fn.z)
            for lp in f.loops:
                co = lp.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x * scale_uv, co.y * scale_uv
                elif ax >= ay:
                    u, v = co.y * scale_uv, co.z * scale_uv
                else:
                    u, v = co.x * scale_uv, co.z * scale_uv
                lp[uv_l].uv = (u, v)
        bm.to_mesh(ch.data)
        bm.free()


def replace_materials_on_obj(obj: bpy.types.Object, mapping: dict[str, bpy.types.Material]) -> None:
    for ch in ([obj] + list(obj.children)):
        if ch.type != "MESH":
            continue
        for i, m in enumerate(ch.data.materials):
            if m is None:
                continue
            mn = m.name
            for key, new_m in mapping.items():
                if key in mn:
                    ch.data.materials[i] = new_m
                    break


def set_shadow_recursive(obj: bpy.types.Object, cast: bool = True) -> None:
    if hasattr(obj, "visible_shadow"):
        obj.visible_shadow = cast
    for ch in obj.children:
        set_shadow_recursive(ch, cast)


def set_hide_recursive(obj: bpy.types.Object, hide: bool) -> None:
    obj.hide_render = hide
    for ch in obj.children:
        set_hide_recursive(ch, hide)


def make_linked_duplicate(src_root: bpy.types.Object, col: bpy.types.Collection, loc: tuple[float, float, float], rot_z_deg: float, scale_u: float = 1.0) -> bpy.types.Object:
    new_root = src_root.copy()
    link_to_collection(new_root, col)
    new_root.location = loc
    new_root.rotation_euler = (0.0, 0.0, math.radians(rot_z_deg))
    new_root.scale = (scale_u, scale_u, scale_u)
    set_shadow_recursive(new_root, True)
    for ch in src_root.children:
        c2 = ch.copy()
        c2.parent = new_root
        link_to_collection(c2, col)
        set_shadow_recursive(c2, True)
    return new_root


def get_hierarchy_stats(obj: bpy.types.Object) -> tuple[int, tuple[float, float, float]]:
    deps = bpy.context.evaluated_depsgraph_get()
    tot = 0
    xs, ys, zs = [], [], []

    def walk(o: bpy.types.Object, xf: Matrix) -> None:
        nonlocal tot
        cur = xf @ o.matrix_local
        if o.type == "MESH":
            eo = o.evaluated_get(deps)
            m = eo.to_mesh()
            m.calc_loop_triangles()
            tot += len(m.loop_triangles)
            for v in m.vertices:
                w = cur @ v.co
                xs.append(w.x)
                ys.append(w.y)
                zs.append(w.z)
            eo.to_mesh_clear()
        for ch in o.children:
            walk(ch, cur)

    walk(obj, Matrix.Identity(4))
    return tot, (max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs))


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
    set_shadow_recursive(obj, True)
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


def configure_eevee_shadows(scene: bpy.types.Scene) -> None:
    ee = scene.eevee
    for prop, val in [
        ("use_shadows", True),
        ("shadow_resolution_scale", 1.0),
        ("shadow_ray_count", 2),
        ("shadow_step_count", 6),
        ("use_volumetric_shadows", True),
        ("volumetric_samples", 64),
        ("volumetric_shadow_samples", 16),
        ("volumetric_tile_size", "4"),
        ("volumetric_start", 0.5),
        ("volumetric_end", 120.0),
    ]:
        if hasattr(ee, prop):
            try:
                setattr(ee, prop, val)
            except Exception as ex:
                print(f"[WARN] eevee.{prop}={val} skipped: {ex}")


def main() -> int:
    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER v3] Version: {bpy.app.version_string} | EEVEE: {eevee_id}")

    # 1. Build 5 Dedicated High-Contrast PBR Texture Sets
    rock_tex = build_v3_rock_textures()
    wood_tex = build_v3_bark_and_split_textures()
    fol_tex = build_v3_foliage_textures()
    mud_tex = build_v3_mud_floor_textures()

    mats = {
        "rock": make_pbr_mat("Mat_V3_MossyRock", rock_tex, uv_scale=1.15, norm_str=1.65, metallic=0.04),
        "bark": make_pbr_mat("Mat_V3_JungleBark", wood_tex["bark"], uv_scale=1.4, norm_str=1.55, metallic=0.02),
        "split": make_pbr_mat("Mat_V3_SplitWood", wood_tex["split"], uv_scale=1.5, norm_str=1.45, metallic=0.01),
        "palm": make_pbr_mat("Mat_V3_PalmTrunk", wood_tex["palm"], uv_scale=1.2, norm_str=1.50, metallic=0.02),
        "leaf_blade": make_pbr_mat("Mat_V3_LeafBlade", fol_tex["blade"], uv_scale=1.0, norm_str=1.15, metallic=0.0),
        "leaf_clip": make_pbr_mat("Mat_V3_LeafSprayClip", fol_tex["spray"], uv_scale=1.0, norm_str=1.15, metallic=0.0, clip_alpha=True),
        "mud_floor": make_pbr_mat("Mat_V3_JungleMudFloor", mud_tex, uv_scale=1.0, norm_str=1.45, metallic=0.02),
        "charred_bark": make_pbr_mat("Mat_V3_CharredBark", wood_tex["bark"], uv_scale=1.4, norm_str=1.55, metallic=0.02, tint=(0.24, 0.22, 0.20, 1.0)),
        "skid_scorched": make_pbr_mat("Mat_V3_SkidScorchedMud", mud_tex, uv_scale=1.1, norm_str=1.50, metallic=0.02, tint=(0.45, 0.42, 0.38, 1.0)),
    }

    # 2. Import Existing Preserved Geometries, Fix UVs Safely & Upgrade Materials + Re-Export
    kit_col = make_collection("JungleKit_V3")
    env_specs = [
        ("jungle_tree_tall_a", {"Bark": mats["bark"], "Foliage": mats["leaf_clip"]}, None),
        ("jungle_tree_tall_b", {"Bark": mats["bark"], "Foliage": mats["leaf_clip"]}, None),
        ("jungle_tree_palm_canopy", {"Bark": mats["palm"], "Foliage": mats["leaf_blade"]}, None),
        ("jungle_tree_snapped_stump", {"Bark": mats["bark"], "Splinter": mats["split"], "Charred": mats["charred_bark"]}, {1}),
        ("jungle_fallen_log", {"Bark": mats["bark"], "Foliage": mats["leaf_blade"], "Splinter": mats["split"]}, {2}),
        ("jungle_fern_cluster", {"Foliage": mats["leaf_blade"]}, None),
        ("jungle_broadleaf_bush", {"Foliage": mats["leaf_blade"], "Bark": mats["bark"]}, None),
        ("jungle_mossy_rock_a", {"Rock": mats["rock"]}, {0}),
        ("jungle_mossy_rock_b", {"Rock": mats["rock"]}, {0}),
        ("jungle_crash_skid_trail", {"Floor": mats["mud_floor"], "Charred": mats["skid_scorched"], "Bark": mats["bark"]}, None),
    ]

    env_objs: dict[str, bpy.types.Object] = {}
    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== JUNGLE V3 PBR OVERHAUL EXPORT SUMMARY ===")
    for name, mat_map, uv_mats in env_specs:
        p = ENV_DIR / f"{name}.glb"
        obj = import_glb(p, kit_col, name)
        if uv_mats is not None:
            reproject_box_uv(obj, scale_uv=0.75 if "rock" in name else 1.25, mat_indices=uv_mats)
        replace_materials_on_obj(obj, mat_map)
        set_shadow_recursive(obj, True)
        env_objs[name] = obj
        tr, dim = get_hierarchy_stats(obj)
        stats[name] = (tr, dim)
        export_glb(obj, p)
        print(f"  [V3] {p.name:30s} | {tr:5d} tris | Dim=({dim[0]:.2f}m x {dim[1]:.2f}m x {dim[2]:.2f}m)")

    # Verify Non-Color settings explicitly
    for n, im in [("rock_norm", rock_tex["norm"]), ("rock_rough", rock_tex["rough"]), ("bark_norm", wood_tex["bark"]["norm"]), ("mud_norm", mud_tex["norm"]), ("mud_rough", mud_tex["rough"])]:
        print(f"  [TEX_CS] {n:12s} colorspace={im.colorspace_settings.name} packed={im.packed_file is not None}")

    # ------------------------------------------------------------------
    # EEVEE Setup for Previews 1 & 2 (Studio Shadows + Side Raking Light)
    # ------------------------------------------------------------------
    scene = bpy.context.scene
    scene.render.engine = eevee_id
    configure_eevee_shadows(scene)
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
    key_d = bpy.data.lights.new("RakeKeySun", type="SUN")
    key_d.energy = 3.6
    key_d.color = (1.0, 0.96, 0.90)
    key_d.use_shadow = True
    key_d.angle = math.radians(2.5)
    key_o = bpy.data.objects.new("RakeKeySun", key_d)
    key_o.rotation_euler = (math.radians(52.0), math.radians(-22.0), math.radians(42.0))
    link_to_collection(key_o, st_col)

    rim_d = bpy.data.lights.new("Rim", type="AREA")
    rim_d.energy = 420.0
    rim_d.size = 6.0
    rim_d.color = (0.70, 0.85, 1.0)
    rim_d.use_shadow = True
    rim_o = bpy.data.objects.new("Rim", rim_d)
    rim_o.location = (7.0, 9.0, 6.5)
    point_cam(rim_o, Vector((0.0, 0.0, 1.0)))
    link_to_collection(rim_o, st_col)

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 190.0
    fill_d.size = 8.0
    fill_d.color = (0.86, 0.90, 0.98)
    fill_o = bpy.data.objects.new("Fill", fill_d)
    fill_o.location = (-7.0, -8.0, 5.0)
    point_cam(fill_o, Vector((0.0, 0.0, 1.0)))
    link_to_collection(fill_o, st_col)

    bm_pad = bmesh.new()
    bmesh.ops.create_cone(bm_pad, cap_ends=True, cap_tris=False, segments=36, radius1=14.0, radius2=14.0, depth=0.04, matrix=Matrix.Translation((0.0, 0.0, -0.022)))
    m_pad = bpy.data.meshes.new("PadM")
    bm_pad.to_mesh(m_pad)
    bm_pad.free()
    pad_o = bpy.data.objects.new("StudioPad", m_pad)
    pad_o.data.materials.append(make_flat_pbr_mat("Mat_Pad", (0.024, 0.026, 0.030, 1.0), rough=0.90))
    link_to_collection(pad_o, st_col)

    gauge = build_player_gauge(st_col)
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 36.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    link_to_collection(cam_o, st_col)
    scene.camera = cam_o

    for o in env_objs.values():
        set_hide_recursive(o, True)
        o.location = (0.0, 0.0, 0.0)

    tmp_f = ENV_PREV_DIR / "_tmp_v3.png"

    # ------------------------------------------------------------------
    # PREVIEW 1 (NEW): jungle_texture_closeup_sheet.png (2x2 Raking Side-Light Audit)
    # ------------------------------------------------------------------
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    gauge.hide_render = True
    cam_d.lens = 42.0

    # Add a low raking spot light for dramatic surface relief on normals & glossy mud/leaves
    rake_d = bpy.data.lights.new("RakeSideLight", type="SPOT")
    rake_d.energy = 120.0
    rake_d.color = (1.0, 0.90, 0.76)
    rake_d.spot_size = math.radians(52.0)
    rake_d.spot_blend = 0.45
    rake_d.use_shadow = True
    rake_o = bpy.data.objects.new("RakeSideLight", rake_d)
    link_to_collection(rake_o, st_col)

    sheet_cu = np.zeros((1080, 1920, 4), dtype=np.uint8)
    closeup_specs = [
        ("jungle_mossy_rock_a", "CLOSEUP 1: MOSSY ROCK A (VORONOI CRACKS & LICHEN)", Vector((0.4, -2.05, 1.35)), Vector((0.1, 0.0, 0.52)), Vector((-2.4, -1.6, 1.4))),
        ("jungle_tree_snapped_stump", "CLOSEUP 2: BARK RIDGES & SPLIT TIMBER FIBERS", Vector((-0.6, -2.55, 2.25)), Vector((0.0, 0.0, 1.65)), Vector((-2.8, -1.2, 2.8))),
        ("jungle_broadleaf_bush", "CLOSEUP 3: LEAF MIDRIB/VEINS & WAXY WET SHEEN", Vector((0.3, -2.15, 1.45)), Vector((0.0, 0.0, 0.62)), Vector((-2.2, -1.8, 1.8))),
        ("jungle_crash_skid_trail", "CLOSEUP 4: CRASH SKID MUD CLODS & WET PUDDLE SPECULAR", Vector((1.6, -4.40, 2.20)), Vector((0.0, 0.0, 0.12)), Vector((-3.5, -2.2, 1.8))),
    ]
    for idx, (k, title, cloc, ltgt, rloc) in enumerate(closeup_specs):
        o = env_objs[k]
        set_hide_recursive(o, False)
        if k == "jungle_broadleaf_bush":
            set_hide_recursive(env_objs["jungle_fern_cluster"], False)
            env_objs["jungle_fern_cluster"].location = (1.15, -0.45, 0.0)
        cam_o.location = cloc
        point_cam(cam_o, ltgt)
        rake_o.location = rloc
        point_cam(rake_o, ltgt)
        scene.render.filepath = str(tmp_f)
        bpy.ops.render.render(write_still=True)
        tile = load_png_topdown(tmp_f)
        gx, gy = (idx % 2) * 960, (idx // 2) * 540
        sheet_cu[gy : gy + 540, gx : gx + 960] = tile
        draw_text_rgba(sheet_cu, gx + 14, gy + 12, title, (245, 225, 175, 255), scale=2)
        set_hide_recursive(o, True)
        if k == "jungle_broadleaf_bush":
            set_hide_recursive(env_objs["jungle_fern_cluster"], True)
            env_objs["jungle_fern_cluster"].location = (0.0, 0.0, 0.0)

    rake_o.hide_render = True
    sheet_cu[:, 959:961] = (72, 78, 88, 255)
    sheet_cu[539:541, :] = (72, 78, 88, 255)
    p_cu = ENV_PREV_DIR / "jungle_texture_closeup_sheet.png"
    save_numpy_image_png(sheet_cu, p_cu, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p_cu}")

    # ------------------------------------------------------------------
    # PREVIEW 2: jungle_env_kit_sheet.png (5x2 Full Kit w/ Active Shadows)
    # ------------------------------------------------------------------
    scene.render.resolution_x = 384
    scene.render.resolution_y = 540
    cam_d.lens = 32.0
    gauge.hide_render = False
    env_views = [
        ("jungle_tree_tall_a", "TREE TALL A V3", Vector((0.0, -18.5, 8.4)), Vector((0.0, 0.0, 5.8)), Vector((-4.0, -1.5, 0.0))),
        ("jungle_tree_tall_b", "TREE TALL B V3", Vector((0.0, -16.5, 7.6)), Vector((0.4, 0.0, 5.0)), Vector((-3.5, -1.4, 0.0))),
        ("jungle_tree_palm_canopy", "PALM CANOPY V3", Vector((0.0, -14.8, 6.8)), Vector((0.2, 0.0, 4.6)), Vector((-2.8, -1.2, 0.0))),
        ("jungle_tree_snapped_stump", "SNAPPED STUMP V3", Vector((1.6, -5.2, 2.7)), Vector((0.1, 0.0, 1.3)), Vector((-1.45, -0.5, 0.0))),
        ("jungle_fallen_log", "FALLEN LOG V3", Vector((0.0, -10.8, 4.6)), Vector((-0.4, 0.0, 0.55)), Vector((-3.5, -1.3, 0.0))),
        ("jungle_fern_cluster", "FERN CLUSTER V3", Vector((1.2, -3.2, 1.9)), Vector((0.0, 0.0, 0.48)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_broadleaf_bush", "BROADLEAF BUSH V3", Vector((1.4, -3.9, 2.3)), Vector((0.0, 0.0, 0.72)), Vector((-1.45, -0.6, 0.0))),
        ("jungle_mossy_rock_a", "MOSSY ROCK A V3", Vector((1.4, -3.6, 2.0)), Vector((0.0, 0.0, 0.55)), Vector((-1.35, -0.5, 0.0))),
        ("jungle_mossy_rock_b", "MOSSY ROCK B V3", Vector((1.2, -3.2, 1.8)), Vector((0.0, 0.0, 0.45)), Vector((-1.15, -0.5, 0.0))),
        ("jungle_crash_skid_trail", "CRASH SKID V3", Vector((7.5, -14.5, 9.2)), Vector((0.0, 0.0, 0.3)), Vector((-3.8, -2.0, 0.0))),
    ]
    sheet1 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    for idx, (k, label, cloc, ltgt, gloc) in enumerate(env_views):
        o = env_objs[k]
        set_hide_recursive(o, False)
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
        set_hide_recursive(o, True)
    for gx in (384, 768, 1152, 1536):
        sheet1[:, gx - 1 : gx + 1] = (68, 74, 84, 255)
    sheet1[539:541, :] = (68, 74, 84, 255)
    p1 = ENV_PREV_DIR / "jungle_env_kit_sheet.png"
    save_numpy_image_png(sheet1, p1, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p1}")

    # ------------------------------------------------------------------
    # PREVIEW 3: area0_full_diorama_gamecam.png (Moonlight + Bounded Fog + All Shadows)
    # ------------------------------------------------------------------
    for o in list(st_col.objects):
        if o not in (cam_o, gauge):
            bpy.data.objects.remove(o, do_unlink=True)

    # Dark night sky backdrop (#0d1829-like ambient so shadows stay richly readable)
    nw = bpy.data.worlds.new("NightMoonWorld")
    scene.world = nw
    nbg = ensure_node_tree(nw).nodes.get("Background")
    if nbg:
        nbg.inputs["Color"].default_value = (0.026, 0.052, 0.110, 1.0)
        nbg.inputs["Strength"].default_value = 0.40

    dio_col = make_collection("Area0_Diorama_V3")

    # Strong Cinematic Moonlight SUN (#9ec7f5) at ~36 deg elevation casting crisp angled shadows!
    moon_d = bpy.data.lights.new("MoonSun", type="SUN")
    moon_d.energy = 2.05
    moon_d.color = (0.62, 0.78, 0.96)
    moon_d.use_shadow = True
    moon_d.angle = math.radians(2.8)
    if hasattr(moon_d, "shadow_cascade_max_distance"):
        moon_d.shadow_cascade_max_distance = 110.0
    moon_o = bpy.data.objects.new("MoonSun", moon_d)
    moon_o.rotation_euler = (math.radians(54.0), math.radians(-16.0), math.radians(-36.0))
    link_to_collection(moon_o, dio_col)

    # Ground plane with v3 2048x2048 mud floor (tiled 16x16 across 70m plane)
    bm_g = bmesh.new()
    bmesh.ops.create_grid(bm_g, x_segments=16, y_segments=16, size=65.0)
    uv_g = bm_g.loops.layers.uv.verify()
    for f in bm_g.faces:
        f.material_index = 0
        for lp in f.loops:
            lp[uv_g].uv = (lp.vert.co.x / 6.5, lp.vert.co.y / 6.5)
    mg = bpy.data.meshes.new("DioramaFloorMesh")
    bm_g.to_mesh(mg)
    bm_g.free()
    g_obj = bpy.data.objects.new("DioramaMudFloor", mg)
    g_obj.location = (0.0, 6.0, 0.0)
    g_obj.data.materials.append(mats["mud_floor"])
    link_to_collection(g_obj, dio_col)
    set_shadow_recursive(g_obj, True)

    # Bounded Volumetric Fog Domain Box (76 x 76 x 16 m) - visible_shadow=False so Sunlight shines cleanly through!
    bm_fog = bmesh.new()
    bmesh.ops.create_cube(bm_fog, size=1.0, matrix=Matrix.Translation((0.0, 0.0, 0.5)) @ Matrix.Diagonal((76.0, 76.0, 16.0, 1.0)))
    m_fog = bpy.data.meshes.new("BoundedFogBoxMesh")
    bm_fog.to_mesh(m_fog)
    bm_fog.free()
    fog_obj = bpy.data.objects.new("BoundedVolumetricFogBox", m_fog)
    fog_obj.location = (0.0, 8.0, -0.05)
    fog_obj.data.materials.append(make_bounded_fog_mat())
    link_to_collection(fog_obj, dio_col)
    set_shadow_recursive(fog_obj, False)

    # Import read-only C-130 Wreck & 4 Pickups (with shadow casting enabled on all!)
    c_fus = import_glb(C130_DIR / "c130_fuselage_cargo.glb", dio_col, "D_Fuselage")
    c_fus.location = (0.0, -18.2, 0.0)
    c_eng = import_glb(C130_DIR / "c130_turboprop_engine_debris.glb", dio_col, "D_Engine")
    c_eng.location = (0.0, -4.2, -0.05)
    c_eng.rotation_euler = (0.0, 0.0, math.radians(28.0))
    c_cok = import_glb(C130_DIR / "c130_cockpit_nose.glb", dio_col, "D_Cockpit")
    c_cok.location = (14.8, 0.5, -0.07)
    c_cok.rotation_euler = (0.0, 0.0, math.radians(22.0))
    c_wng = import_glb(C130_DIR / "c130_wing_high_broken.glb", dio_col, "D_Wing")
    c_wng.location = (-15.0, 0.8, 0.0)
    c_wng.rotation_euler = (0.0, 0.0, math.radians(135.0))

    c_pal = import_glb(C130_DIR / "c130_prop_cargo_pallet.glb", dio_col, "D_Pal1")
    c_pal.location = (4.6, -10.2, 0.0)
    c_pal.rotation_euler = (0.0, 0.0, math.radians(-24.0))
    c_pal.scale = (0.95, 0.95, 0.95)
    make_linked_duplicate(c_pal, dio_col, (-14.6, -5.8, 0.0), 18.0, 1.05)
    make_linked_duplicate(c_pal, dio_col, (-13.8, 6.4, 0.0), -14.0, 0.95)

    c_chu = import_glb(C130_DIR / "c130_prop_parachute_pack.glb", dio_col, "D_Chute1")
    c_chu.location = (-5.2, -9.6, 0.0)
    c_chu.rotation_euler = (0.0, 0.0, math.radians(-38.0))
    make_linked_duplicate(c_chu, dio_col, (8.2, -5.8, 0.0), 42.0, 0.92)
    make_linked_duplicate(c_chu, dio_col, (-8.8, 4.6, 0.0), -115.0, 1.05)

    c_deb = import_glb(C130_DIR / "c130_prop_wreck_debris.glb", dio_col, "D_Debris1")
    c_deb.location = (4.2, -13.8, 0.0)
    c_deb.rotation_euler = (0.0, 0.0, math.radians(28.0))
    make_linked_duplicate(c_deb, dio_col, (-4.8, -1.8, 0.0), -52.0, 0.94)
    make_linked_duplicate(c_deb, dio_col, (5.6, 8.2, 0.0), -18.0, 1.08)

    p_med = import_glb(PICKUP_DIR / "pickup_medkit_military.glb", dio_col, "D_PickMedkit")
    p_med.location = (-4.25, -10.45, 0.04)
    p_med.rotation_euler = (0.0, 0.0, math.radians(-22.0))
    p_amm = import_glb(PICKUP_DIR / "pickup_ammo_box_military.glb", dio_col, "D_PickAmmo1")
    p_amm.location = (3.75, -11.20, 0.0)
    p_amm.rotation_euler = (0.0, 0.0, math.radians(-18.0))
    make_linked_duplicate(p_amm, dio_col, (5.25, -11.35, 0.0), 28.0, 1.0)
    p_rev = import_glb(PICKUP_DIR / "pickup_revolver_military.glb", dio_col, "D_PickRevolver")
    p_rev.location = (9.8, -1.5, 0.0)
    p_rev.rotation_euler = (0.0, 0.0, math.radians(24.0))
    p_man = import_glb(PICKUP_DIR / "pickup_manifest_dossier.glb", dio_col, "D_PickManifest")
    p_man.location = (-9.4, 3.2, 0.0)
    p_man.rotation_euler = (0.0, 0.0, math.radians(-16.0))

    for d_o in (c_fus, c_eng, c_cok, c_wng, c_pal, c_chu, c_deb, p_med, p_amm, p_rev, p_man):
        set_shadow_recursive(d_o, True)

    # Enable all v3 jungle objects + populate perimeter & background forest
    for o in env_objs.values():
        set_hide_recursive(o, False)
        set_shadow_recursive(o, True)

    skid = env_objs["jungle_crash_skid_trail"]
    skid.location = (1.6, -2.5, 0.0)
    skid.rotation_euler = (0.0, 0.0, math.radians(-14.0))

    stump = env_objs["jungle_tree_snapped_stump"]
    stump.location = (-8.5, -13.2, 0.0)
    stump.rotation_euler = (0.0, 0.0, math.radians(24.0))
    make_linked_duplicate(stump, dio_col, (8.6, 8.8, 0.0), -110.0, 0.92)

    flog = env_objs["jungle_fallen_log"]
    flog.location = (-8.4, -8.5, 0.0)
    flog.rotation_euler = (0.0, 0.0, math.radians(-68.0))
    make_linked_duplicate(flog, dio_col, (7.6, -13.5, 0.0), 54.0, 0.95)
    make_linked_duplicate(flog, dio_col, (-5.2, 12.2, 0.0), 22.0, 1.0)

    rng_j = random.Random(7070)
    tree_a = env_objs["jungle_tree_tall_a"]
    tree_b = env_objs["jungle_tree_tall_b"]
    palm = env_objs["jungle_tree_palm_canopy"]
    tree_a.location = (-23.5, -8.0, 0.0)
    tree_b.location = (23.8, -6.5, 0.0)
    palm.location = (-21.0, 14.5, 0.0)

    tree_protos = [tree_a, tree_b, palm]
    tree_spots = [
        (-24.0, 4.0), (-23.0, 15.0), (-18.5, 20.5), (-11.5, 21.8), (11.5, 21.8), (18.5, 20.5), (23.5, 13.5), (24.5, 2.5),
        (-21.5, -16.5), (22.0, -15.5), (-29.0, -4.0), (-28.5, 10.0), (-26.0, 22.5), (-16.0, 27.5), (-7.0, 28.5),
        (7.5, 28.0), (16.5, 26.5), (26.5, 21.0), (29.5, 8.0), (29.0, -5.0),
        (-26.0, 30.0), (-19.5, 33.0), (-12.5, 31.5), (-5.5, 34.0), (0.8, 35.5), (6.5, 33.5), (13.0, 31.0), (20.5, 32.5), (27.0, 29.0),
        (-15.0, 39.0), (-7.5, 41.0), (0.5, 42.0), (8.5, 40.5), (16.5, 38.0), (-23.5, 37.5), (24.0, 37.0),
    ]
    for tx, ty in tree_spots:
        make_linked_duplicate(tree_protos[rng_j.randrange(len(tree_protos))], dio_col, (tx, ty, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.88, 1.18))

    bush_p = env_objs["jungle_broadleaf_bush"]
    fern_p = env_objs["jungle_fern_cluster"]
    rocka_p = env_objs["jungle_mossy_rock_a"]
    rockb_p = env_objs["jungle_mossy_rock_b"]
    bush_p.location = (-21.8, -4.2, 0.0)
    fern_p.location = (-7.5, -12.0, 0.0)
    rocka_p.location = (-10.5, 14.5, 0.0)
    rockb_p.location = (8.8, 13.5, 0.0)

    for bx, by in [(-22.0, 8.5), (-19.5, 16.5), (-14.5, 20.5), (-9.5, 21.5), (9.5, 21.5), (14.5, 20.2), (20.2, 15.5), (22.5, 5.5), (21.5, -10.5), (-20.8, -12.5)]:
        make_linked_duplicate(bush_p, dio_col, (bx, by, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.95, 1.30))
    for fx, fy in [(6.8, -11.5), (-6.2, -7.2), (-16.8, -7.2), (16.5, -8.5), (-12.0, 12.5), (11.5, 12.8), (-4.0, 19.5), (3.8, 19.5)]:
        make_linked_duplicate(fern_p, dio_col, (fx, fy, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))
    for rx, ry in [(-18.5, 10.5), (18.8, 10.2), (-5.8, 22.5), (6.2, 22.0), (-6.8, -4.5), (7.5, -10.0)]:
        make_linked_duplicate(rocka_p if rx < 0 else rockb_p, dio_col, (rx, ry, 0.0), rng_j.uniform(0, 360), rng_j.uniform(0.85, 1.15))

    gauge.hide_render = False
    gauge.location = (0.0, -17.6, 0.0)

    # Local horror accent lights (with shadows on EngFire & CockpitBcn!)
    lights_spec = [
        ("CabRedS", "POINT", (0.0, -18.5, 2.75), (1.0, 0.16, 0.12), 185.0, 0.35, False),
        ("CabRedN", "POINT", (0.0, -14.2, 2.85), (1.0, 0.16, 0.12), 155.0, 0.35, False),
        ("EngFire", "POINT", (0.2, -4.1, 1.45), (1.0, 0.46, 0.14), 520.0, 0.42, True),
        ("CockpitBcn", "POINT", (14.9, 0.35, 1.85), (1.0, 0.14, 0.14), 300.0, 0.30, True),
        ("WingCold", "POINT", (-14.2, 0.6, 2.0), (0.58, 0.76, 1.0), 140.0, 0.55, False),
        ("MedLight", "POINT", (-4.25, -10.45, 0.55), (1.0, 0.92, 0.80), 22.0, 0.15, False),
        ("AmmoLight", "POINT", (4.4, -11.25, 0.60), (1.0, 0.86, 0.42), 24.0, 0.15, False),
        ("RevLight", "POINT", (9.8, -1.5, 0.55), (1.0, 0.78, 0.48), 20.0, 0.15, False),
        ("ManLight", "POINT", (-9.4, 3.2, 0.55), (0.85, 0.92, 1.0), 18.0, 0.15, False),
    ]
    for lname, ltype, lloc, lcol, lerg, lrad, shd in lights_spec:
        ld = bpy.data.lights.new(lname, type=ltype)
        ld.color = lcol
        ld.energy = lerg
        ld.shadow_soft_size = lrad
        ld.use_shadow = shd
        lo = bpy.data.objects.new(lname, ld)
        lo.location = lloc
        link_to_collection(lo, dio_col)

    fl_d = bpy.data.lights.new("PlayerFlashlight", type="SPOT")
    fl_d.energy = 680.0
    fl_d.color = (1.0, 0.95, 0.86)
    fl_d.spot_size = math.radians(48.0)
    fl_d.spot_blend = 0.42
    fl_d.use_shadow = True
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

    draw_text_rgba(dio_arr, 22, 18, "AREA 0 NIGHT DIORAMA V3 - MOONLIGHT + BOUNDED FOG + ACTIVE SHADOWS + PBR", (245, 225, 175, 255), scale=2)
    draw_text_rgba(dio_arr, 22, 52, "SUN MOON 2.05 (#9EC7F5) | GROUND VOLUMETRIC MIST (76X76X16M) | ALL ASSETS CAST SHADOWS", (175, 218, 238, 255), scale=2)
    p3 = ENV_PREV_DIR / "area0_full_diorama_gamecam.png"
    save_numpy_image_png(dio_arr, p3, "sRGB", pack=False)
    print(f"[PREVIEW] Saved {p3}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
