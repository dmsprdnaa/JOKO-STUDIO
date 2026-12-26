#!/usr/bin/env python3
"""
Blender 5.3.1 Headless Generator: Area 0 Military Pickups (Medkit & Ammo Box).
Outputs (strictly isolated inside tools/blender_assets/ and assets/models/area_0_pickups/):
  - pickup_medkit_military.glb (~0.46 x 0.34 x 0.18 m, ~700-1,800 tris)
  - pickup_ammo_box_military.glb (~0.42 x 0.24 x 0.28 m, ~700-1,800 tris)
  - area0_pickups.blend
  - textures/*.png (1024x1024 BaseColor, Roughness, Normal, packed inside GLBs)
  - preview/pickup_medkit_ammo_sheet.png (1920x1080 EEVEE audit sheet on #222428)
"""

import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
OUT_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_pickups"
TEX_DIR = OUT_DIR / "textures"
PREVIEW_DIR = OUT_DIR / "preview"


# ---------------------------------------------------------------------------
# Minimal 5x7 Pixel Bitmap Font (for stencils & preview headers without PIL)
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
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "=": ["00000", "11111", "00000", "11111", "00000", "00000", "00000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def stamp_bitmap_mask(mask: np.ndarray, x: int, y: int, text: str, scale: int = 6) -> None:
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
    pad_x, pad_y = 8, 5
    tw = len(text) * 6 * scale + pad_x * 2
    th = 7 * scale + pad_y * 2
    x0, y0 = max(0, x), max(0, y)
    x1, y1 = min(w, x + tw), min(h, y + th)
    buf[y0:y1, x0:x1, :3] = (buf[y0:y1, x0:x1, :3].astype(np.float32) * 0.24 + np.array([14, 16, 20]) * 0.76).astype(np.uint8)
    buf[y0:y1, x0:x0 + 2, :3] = (98, 112, 130)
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
# 1024x1024 PBR Texture Sets: Military Medkit & M2A1 Ammo Box
# ---------------------------------------------------------------------------
def build_medkit_textures() -> dict[str, bpy.types.Image]:
    """
    UV Quadrant layout (in numpy top-down pixels):
      - Hero Top Lid (Red Cross + border): u [0.02..0.48], v [0.52..0.98] -> x [20..491], y [20..491]
      - Front Face (Small Cross + label):  u [0.52..0.98], v [0.52..0.98] -> x [532..1003], y [20..491]
      - General Case Shell / Wear / Mud:   u [0.02..0.98], v [0.02..0.48] -> x [20..1003], y [532..1003]
    """
    res = 1024
    n_mac = fbm_noise_2d(res, 711, [(6, 0.50), (16, 0.34), (40, 0.16)])
    n_mic = fbm_noise_2d(res, 712, [(36, 0.45), (92, 0.35), (210, 0.20)])
    n_mud = fbm_noise_2d(res, 713, [(9, 0.48), (22, 0.34), (56, 0.18)])
    yy, xx = np.mgrid[0:res, 0:res]

    # Base muted greenish off-white (#c4c7bc -> RGB ~ 196, 199, 188)
    col = np.zeros((res, res, 3), dtype=np.float32)
    col[:, :, 0] = 190.0 + (n_mac - 0.5) * 20.0 + (n_mic - 0.5) * 14.0
    col[:, :, 1] = 194.0 + (n_mac - 0.5) * 20.0 + (n_mic - 0.5) * 14.0
    col[:, :, 2] = 182.0 + (n_mac - 0.5) * 18.0 + (n_mic - 0.5) * 12.0

    h_map = 0.54 + (n_mac - 0.5) * 0.12 + (n_mic - 0.5) * 0.08

    # Hero Top Lid Red Cross (#9e201b -> RGB ~ 158, 32, 27) centered at (256, 256)
    cx_t, cy_t = 256, 256
    arm_h, thick_h = 132, 44
    cross_top = (
        ((np.abs(xx - cx_t) <= thick_h) & (np.abs(yy - cy_t) <= arm_h))
        | ((np.abs(yy - cy_t) <= thick_h) & (np.abs(xx - cx_t) <= arm_h))
    )
    # Recessed border groove on top lid
    lid_groove = (
        ((xx >= 58) & (xx <= 454) & ((np.abs(yy - 58) <= 4) | (np.abs(yy - 454) <= 4)))
        | ((yy >= 58) & (yy <= 454) & ((np.abs(xx - 58) <= 4) | (np.abs(xx - 454) <= 4)))
    )

    # Front Face smaller Red Cross centered at (768, 256) + "FIRST AID" stencil
    cx_f, cy_f = 768, 240
    cross_front = (
        ((np.abs(xx - cx_f) <= 28) & (np.abs(yy - cy_f) <= 84))
        | ((np.abs(yy - cy_f) <= 28) & (np.abs(xx - cx_f) <= 84))
    )
    front_txt = np.zeros((res, res), dtype=np.float32)
    stamp_bitmap_mask(front_txt, 608, 368, "FIRST AID", scale=6)

    # Paint wear & scratches through cross and paint
    rng = np.random.default_rng(7701)
    scratches = np.zeros((res, res), dtype=np.float32)
    for _ in range(220):
        sx, sy = int(rng.integers(0, res)), int(rng.integers(0, res))
        slen = int(rng.integers(18, 95))
        dx_s, dy_s = float(rng.uniform(-1.0, 1.0)), float(rng.uniform(-0.8, 0.8))
        for k in range(slen):
            px, py = int(sx + dx_s * k) % res, int(sy + dy_s * k) % res
            scratches[py : min(res, py + 2), px] = 1.0
    bare_metal = np.clip(scratches * (0.55 + 0.45 * n_mic) + np.where((n_mic > 0.78) & (n_mac > 0.52), 0.85, 0.0), 0.0, 1.0)

    red_paint = np.clip((cross_top | cross_front).astype(np.float32) * (0.86 - bare_metal * 0.65 - np.where(n_mic > 0.72, 0.35, 0.0)), 0.0, 1.0)
    col = col * (1.0 - red_paint[:, :, None]) + np.array([158.0, 32.0, 27.0]) * red_paint[:, :, None]
    col = col * (1.0 - front_txt[:, :, None] * 0.78) + np.array([48.0, 50.0, 46.0]) * (front_txt[:, :, None] * 0.78)

    col[lid_groove] *= 0.68
    h_map[lid_groove] -= 0.35
    h_map[cross_top | cross_front] += 0.08

    # Chipped bare dark steel beneath scratched paint
    dark_chip_rgb = np.array([58.0, 62.0, 65.0], dtype=np.float32)
    col = col * (1.0 - bare_metal[:, :, None] * 0.78) + dark_chip_rgb * (bare_metal[:, :, None] * 0.78)
    h_map -= bare_metal * 0.22

    # Mud splatters (especially outer edge of lid & bottom shell quadrant)
    mud_edge = np.clip(((n_mud - 0.56) * 2.4), 0.0, 0.85)
    bottom_grime = np.where(yy > 740, np.clip(((yy - 740) / 280.0) * n_mud * 1.4, 0.0, 0.82), 0.0).astype(np.float32)
    mud_tot = np.clip(np.maximum(mud_edge * 0.65, bottom_grime), 0.0, 0.88)
    col = col * (1.0 - mud_tot[:, :, None]) + np.array([62.0, 51.0, 38.0]) * mud_tot[:, :, None]

    base_u8 = np.empty((res, res, 4), dtype=np.uint8)
    base_u8[:, :, :3] = np.clip(col, 24, 215).astype(np.uint8)
    base_u8[:, :, 3] = 255

    # Matte finish (roughness 0.70-0.90), slightly shinier along bare metal scratches
    rough = 0.78 + (n_mic - 0.5) * 0.14 + mud_tot * 0.12 - bare_metal * 0.32
    rough_u8 = np.clip(rough * 255.0, 105, 242).astype(np.uint8)
    rough_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)
    norm_rgba = height_to_normal_rgba(h_map, strength=4.2)

    return {
        "base": save_numpy_image_png(base_u8, TEX_DIR / "tex_medkit_basecolor.png", "sRGB"),
        "rough": save_numpy_image_png(rough_rgba, TEX_DIR / "tex_medkit_roughness.png", "Non-Color"),
        "norm": save_numpy_image_png(norm_rgba, TEX_DIR / "tex_medkit_normal.png", "Non-Color"),
    }


def build_ammo_textures() -> dict[str, bpy.types.Image]:
    """
    UV Quadrant layout (in numpy top-down pixels):
      - Side Stencil Panel (AMMO / .357 MAG): u [0.02..0.48], v [0.52..0.98] -> x [20..491], y [20..491]
      - Top Lid Stencil (.357 / Chevrons):    u [0.52..0.98], v [0.52..0.98] -> x [532..1003], y [20..491]
      - General Olive Steel / Rust / Mud:    u [0.02..0.98], v [0.02..0.48] -> x [20..1003], y [532..1003]
    """
    res = 1024
    n_mac = fbm_noise_2d(res, 811, [(7, 0.50), (18, 0.34), (44, 0.16)])
    n_mic = fbm_noise_2d(res, 812, [(38, 0.45), (96, 0.35), (220, 0.20)])
    n_rust = fbm_noise_2d(res, 813, [(11, 0.48), (28, 0.32), (68, 0.20)])
    yy, xx = np.mgrid[0:res, 0:res]

    # Olive Drab steel (#3f4833 -> RGB ~ 63, 72, 51)
    col = np.zeros((res, res, 3), dtype=np.float32)
    col[:, :, 0] = 61.0 + (n_mac - 0.5) * 16.0 + (n_mic - 0.5) * 10.0
    col[:, :, 1] = 71.0 + (n_mac - 0.5) * 16.0 + (n_mic - 0.5) * 10.0
    col[:, :, 2] = 50.0 + (n_mac - 0.5) * 12.0 + (n_mic - 0.5) * 8.0
    h_map = 0.52 + (n_mac - 0.5) * 0.12 + (n_mic - 0.5) * 0.09

    # Crisp Military Yellow Stencils (#c7a438 -> RGB ~ 199, 164, 56)
    stencil = np.zeros((res, res), dtype=np.float32)
    # Side panel (x: 20..491, y: 20..491)
    stamp_bitmap_mask(stencil, 78, 128, "AMMO", scale=12)
    stamp_bitmap_mask(stencil, 66, 250, ".357 MAG", scale=8)
    stamp_bitmap_mask(stencil, 112, 344, "M2A1-20", scale=7)
    # Top lid panel (x: 532..1003, y: 20..491)
    stamp_bitmap_mask(stencil, 610, 120, "AMMO", scale=11)
    stamp_bitmap_mask(stencil, 636, 240, ".357", scale=11)
    # Tactical yellow stripe frame bars on top lid & side
    stencil[72:88, 560:975] = 1.0
    stencil[372:388, 560:975] = 1.0
    stencil[72:84, 52:460] = 1.0

    # Scratches & bare steel + rust on edges
    rng = np.random.default_rng(8802)
    scratches = np.zeros((res, res), dtype=np.float32)
    for _ in range(260):
        sx, sy = int(rng.integers(0, res)), int(rng.integers(0, res))
        slen = int(rng.integers(16, 110))
        dx_s, dy_s = float(rng.uniform(-1.0, 1.0)), float(rng.uniform(-0.4, 0.4))
        for k in range(slen):
            px, py = int(sx + dx_s * k) % res, int(sy + dy_s * k) % res
            scratches[py : min(res, py + 2), px] = 1.0

    stencil *= np.clip(1.0 - scratches * 0.72 - np.where(n_mic > 0.76, 0.42, 0.0), 0.25, 1.0)
    col = col * (1.0 - stencil[:, :, None] * 0.90) + np.array([199.0, 164.0, 56.0]) * (stencil[:, :, None] * 0.90)

    # Edge wear / steel & thin rust
    rust_amt = np.clip((n_rust - 0.62) * 2.8, 0.0, 0.85)
    bare_steel = np.clip(scratches * 0.85 + np.where((n_mic > 0.80) & (n_mac > 0.50), 0.75, 0.0), 0.0, 1.0)
    col = col * (1.0 - rust_amt[:, :, None]) + np.array([86.0, 44.0, 26.0]) * rust_amt[:, :, None]
    col = col * (1.0 - bare_steel[:, :, None] * 0.75) + np.array([128.0, 134.0, 138.0]) * (bare_steel[:, :, None] * 0.75)
    h_map -= bare_steel * 0.18
    h_map += rust_amt * 0.14

    # Mud & soot toward bottom
    mud_bot = np.where((yy > 395) & (yy < 495), np.clip(((yy - 395) / 100.0) * n_mac * 1.15, 0.0, 0.80), 0.0).astype(np.float32)
    mud_low = np.where(yy > 780, np.clip(((yy - 780) / 240.0) * n_mac * 1.35, 0.0, 0.82), 0.0).astype(np.float32)
    mud_tot = np.clip(np.maximum(mud_bot, mud_low), 0.0, 0.85)
    col = col * (1.0 - mud_tot[:, :, None]) + np.array([34.0, 30.0, 24.0]) * mud_tot[:, :, None]

    base_u8 = np.empty((res, res, 4), dtype=np.uint8)
    base_u8[:, :, :3] = np.clip(col, 14, 215).astype(np.uint8)
    base_u8[:, :, 3] = 255

    rough = 0.74 + (n_mic - 0.5) * 0.14 + rust_amt * 0.12 + mud_tot * 0.14 - bare_steel * 0.34
    rough_u8 = np.clip(rough * 255.0, 92, 245).astype(np.uint8)
    rough_rgba = np.stack([rough_u8, rough_u8, rough_u8, np.full_like(rough_u8, 255)], axis=-1)
    norm_rgba = height_to_normal_rgba(h_map, strength=4.2)

    return {
        "base": save_numpy_image_png(base_u8, TEX_DIR / "tex_ammo_basecolor.png", "sRGB"),
        "rough": save_numpy_image_png(rough_rgba, TEX_DIR / "tex_ammo_roughness.png", "Non-Color"),
        "norm": save_numpy_image_png(norm_rgba, TEX_DIR / "tex_ammo_normal.png", "Non-Color"),
    }


def make_pbr_mat(name: str, tex_set: dict[str, bpy.types.Image], metallic: float = 0.25, norm_str: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    nt = ensure_node_tree(mat)
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Metallic"].default_value = metallic
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    ib = nt.nodes.new("ShaderNodeTexImage")
    ib.image = tex_set["base"]
    nt.links.new(tc.outputs["UV"], ib.inputs["Vector"])
    nt.links.new(ib.outputs["Color"], bsdf.inputs["Base Color"])

    ir = nt.nodes.new("ShaderNodeTexImage")
    ir.image = tex_set["rough"]
    nt.links.new(tc.outputs["UV"], ir.inputs["Vector"])
    nt.links.new(ir.outputs["Color"], bsdf.inputs["Roughness"])

    inm = nt.nodes.new("ShaderNodeTexImage")
    inm.image = tex_set["norm"]
    nt.links.new(tc.outputs["UV"], inm.inputs["Vector"])
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = norm_str
    nt.links.new(inm.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def make_flat_pbr_mat(name: str, rgba: tuple[float, float, float, float], rough: float = 0.85, metallic: float = 0.05) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
    return mat


# ---------------------------------------------------------------------------
# Explicit Planar Box UV Mapping Helpers
# ---------------------------------------------------------------------------
def add_beveled_box(
    bm: bmesh.types.BMesh,
    center: Vector,
    size: Vector,
    mat_idx: int,
    bevel_w: float = 0.010,
    rot: Matrix = Matrix.Identity(4),
    uv_rect_top: tuple[float, float, float, float] | None = None,
    uv_rect_front: tuple[float, float, float, float] | None = None,
    uv_rect_other: tuple[float, float, float, float] = (0.05, 0.05, 0.95, 0.45),
) -> list[bmesh.types.BMFace]:
    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    for v in bm_t.verts:
        v.co = Vector((v.co.x * size.x, v.co.y * size.y, v.co.z * size.z))
    if bevel_w > 0.0:
        bmesh.ops.bevel(bm_t, geom=bm_t.edges[:], offset=bevel_w, segments=2, affect="EDGES", clamp_overlap=True)
    bm_t.faces.ensure_lookup_table()
    bm_t.normal_update()

    uv_l = bm_t.loops.layers.uv.verify()
    hx = max(1e-4, size.x * 0.5)
    hy = max(1e-4, size.y * 0.5)
    hz = max(1e-4, size.z * 0.5)

    for f in bm_t.faces:
        f.material_index = mat_idx
        fn = f.normal
        # Pick quadrant cleanly based on face normal direction
        if uv_rect_top is not None and fn.z > 0.72:
            u0, v0, u1, v1 = uv_rect_top
            for loop in f.loops:
                tx = (loop.vert.co.x / hx) * 0.5 + 0.5
                ty = (loop.vert.co.y / hy) * 0.5 + 0.5
                loop[uv_l].uv = (u0 + tx * (u1 - u0), v0 + ty * (v1 - v0))
        elif uv_rect_front is not None and abs(fn.y) > 0.72:
            u0, v0, u1, v1 = uv_rect_front
            sign = 1.0 if fn.y < 0.0 else -1.0
            for loop in f.loops:
                tx = ((loop.vert.co.x * sign) / hx) * 0.5 + 0.5
                tz = (loop.vert.co.z / hz) * 0.5 + 0.5
                loop[uv_l].uv = (u0 + tx * (u1 - u0), v0 + tz * (v1 - v0))
        else:
            u0, v0, u1, v1 = uv_rect_other
            for loop in f.loops:
                if abs(fn.z) >= max(abs(fn.x), abs(fn.y)):
                    tx = (loop.vert.co.x / hx) * 0.5 + 0.5
                    ty = (loop.vert.co.y / hy) * 0.5 + 0.5
                elif abs(fn.x) >= abs(fn.y):
                    tx = (loop.vert.co.y / hy) * 0.5 + 0.5
                    ty = (loop.vert.co.z / hz) * 0.5 + 0.5
                else:
                    tx = (loop.vert.co.x / hx) * 0.5 + 0.5
                    ty = (loop.vert.co.z / hz) * 0.5 + 0.5
                loop[uv_l].uv = (u0 + tx * (u1 - u0), v0 + ty * (v1 - v0))

    xf = Matrix.Translation(center) @ rot
    bmesh.ops.transform(bm_t, matrix=xf, verts=bm_t.verts)

    tm = bpy.data.meshes.new("_tmp_box")
    bm_t.to_mesh(tm)
    bm_t.free()
    before_count = len(bm.faces)
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)
    bm.faces.ensure_lookup_table()
    return bm.faces[before_count:]


def add_cylinder(
    bm: bmesh.types.BMesh,
    xf: Matrix,
    radius1: float,
    radius2: float,
    depth: float,
    segs: int,
    mat_idx: int,
) -> None:
    res = bmesh.ops.create_cone(
        bm,
        cap_ends=True,
        cap_tris=False,
        segments=segs,
        radius1=radius1,
        radius2=radius2,
        depth=depth,
        matrix=xf,
    )
    uv_l = bm.loops.layers.uv.verify()
    for v in res["verts"]:
        for f in v.link_faces:
            f.material_index = mat_idx
            for loop in f.loops:
                loop[uv_l].uv = (0.25, 0.25)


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


# ---------------------------------------------------------------------------
# ASSET 1: pickup_medkit_military.glb (~0.46 x 0.34 x 0.18 m, ~700-1800 tris)
# ---------------------------------------------------------------------------
def build_pickup_medkit(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # Lower trauma shell (0.45 x 0.33 x 0.11 m) seated cleanly on Z = 0
    add_beveled_box(
        bm,
        center=Vector((0.0, 0.0, 0.056)),
        size=Vector((0.45, 0.33, 0.112)),
        mat_idx=0,
        bevel_w=0.011,
        uv_rect_top=None,
        uv_rect_front=(0.54, 0.54, 0.96, 0.96),
        uv_rect_other=(0.05, 0.05, 0.95, 0.45),
    )

    # Hinged upper lid (0.46 x 0.34 x 0.068 m) sitting atop lower shell -> Z = 0.180 m!
    add_beveled_box(
        bm,
        center=Vector((0.0, 0.0, 0.146)),
        size=Vector((0.46, 0.34, 0.068)),
        mat_idx=0,
        bevel_w=0.012,
        uv_rect_top=(0.03, 0.53, 0.47, 0.97),
        uv_rect_front=(0.05, 0.05, 0.95, 0.45),
        uv_rect_other=(0.05, 0.05, 0.95, 0.45),
    )

    # 4 corner dark-steel / polymer bumper pads
    for sx in (-0.215, 0.215):
        for sy in (-0.155, 0.155):
            add_beveled_box(
                bm,
                center=Vector((sx, sy, 0.090)),
                size=Vector((0.038, 0.038, 0.172)),
                mat_idx=1,
                bevel_w=0.004,
            )

    # 2 front metal latch clips (-Y side facing player/camera)
    for lx in (-0.125, 0.125):
        add_beveled_box(bm, Vector((lx, -0.174, 0.105)), Vector((0.044, 0.018, 0.052)), 1, bevel_w=0.003)
        add_beveled_box(bm, Vector((lx, -0.182, 0.092)), Vector((0.036, 0.010, 0.024)), 2, bevel_w=0.002)

    # 2 rear steel hinge knuckles (+Y side)
    for hx in (-0.135, 0.135):
        add_cylinder(
            bm,
            Matrix.Translation((hx, 0.172, 0.112)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
            radius1=0.012,
            radius2=0.012,
            depth=0.055,
            segs=10,
            mat_idx=1,
        )

    # Front carry handle brackets + tubular steel grip (-Y side)
    for bx in (-0.072, 0.072):
        add_beveled_box(bm, Vector((bx, -0.180, 0.058)), Vector((0.020, 0.026, 0.020)), 1, bevel_w=0.002)
    add_cylinder(
        bm,
        Matrix.Translation((0.0, -0.194, 0.056)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
        radius1=0.011,
        radius2=0.011,
        depth=0.165,
        segs=10,
        mat_idx=1,
    )

    # Small weathered gauze/bandage strip peeking slightly out from right-front lid seam (organic silhouette!)
    add_beveled_box(
        bm,
        center=Vector((0.09, -0.178, 0.112)),
        size=Vector((0.082, 0.052, 0.010)),
        mat_idx=3,
        bevel_w=0.002,
        rot=Matrix.Rotation(math.radians(14.0), 4, "Z") @ Matrix.Rotation(math.radians(12.0), 4, "X"),
    )

    # Slim tactical medical strap + buckle around left half of case
    add_beveled_box(bm, Vector((-0.10, 0.0, 0.092)), Vector((0.042, 0.354, 0.184)), 4, bevel_w=0.003)

    mesh = bpy.data.meshes.new("PickupMedkitMilitary")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("pickup_medkit_military", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["medkit_case"])   # 0
    obj.data.materials.append(mats["dark_steel"])    # 1
    obj.data.materials.append(mats["chrome_latch"])  # 2
    obj.data.materials.append(mats["gauze"])         # 3
    obj.data.materials.append(mats["strap"])         # 4
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# ASSET 2: pickup_ammo_box_military.glb (~0.42 x 0.24 x 0.28 m, ~700-1800 tris)
# ---------------------------------------------------------------------------
def build_pickup_ammo_box(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    bm.loops.layers.uv.verify()

    # Main M2A1 steel ammo can body (~0.31 x 0.16 x 0.18 m), centered slightly left (-0.045, 0.0)
    cx = -0.045
    add_beveled_box(
        bm,
        center=Vector((cx, 0.0, 0.090)),
        size=Vector((0.31, 0.16, 0.180)),
        mat_idx=0,
        bevel_w=0.008,
        uv_rect_top=None,
        uv_rect_front=(0.03, 0.53, 0.47, 0.97),
        uv_rect_other=(0.05, 0.05, 0.95, 0.45),
    )

    # Bottom welded steel skid foot rim
    add_beveled_box(
        bm,
        center=Vector((cx, 0.0, 0.012)),
        size=Vector((0.322, 0.170, 0.024)),
        mat_idx=0,
        bevel_w=0.003,
        uv_rect_other=(0.05, 0.05, 0.95, 0.45),
    )

    # Side stamped vertical stiffening ribs
    for rx in (-0.11, -0.04, 0.03):
        add_beveled_box(bm, Vector((rx, -0.082, 0.094)), Vector((0.016, 0.008, 0.115)), 0, bevel_w=0.002)
        add_beveled_box(bm, Vector((rx, 0.082, 0.094)), Vector((0.016, 0.008, 0.115)), 0, bevel_w=0.002)

    # Row of 5 brass .357 cartridge tips peeking inside the slightly cracked lid gap!
    for bi in range(5):
        bx = cx - 0.095 + bi * 0.045
        add_cylinder(
            bm,
            Matrix.Translation((bx, -0.025, 0.178)) @ Matrix.Rotation(math.radians(8.0), 4, "X"),
            radius1=0.009,
            radius2=0.008,
            depth=0.036,
            segs=8,
            mat_idx=2,
        )
        add_cylinder(
            bm,
            Matrix.Translation((bx, -0.025, 0.199)) @ Matrix.Rotation(math.radians(8.0), 4, "X"),
            radius1=0.0075,
            radius2=0.003,
            depth=0.014,
            segs=8,
            mat_idx=3,
        )

    # Cracked open hinged steel lid (~11 deg open on -X / left hinge so brass glints out!)
    lid_pivot = Vector((cx - 0.155, 0.0, 0.182))
    lid_rot = Matrix.Rotation(math.radians(-11.0), 4, "Y")
    lid_local_center = Vector((0.158, 0.0, 0.020))
    lid_world_center = lid_pivot + (lid_rot @ lid_local_center)
    add_beveled_box(
        bm,
        center=lid_world_center,
        size=Vector((0.324, 0.172, 0.042)),
        mat_idx=0,
        bevel_w=0.008,
        rot=lid_rot,
        uv_rect_top=(0.53, 0.53, 0.97, 0.97),
        uv_rect_front=(0.05, 0.05, 0.95, 0.45),
        uv_rect_other=(0.05, 0.05, 0.95, 0.45),
    )

    # Folding steel top carry handle atop lid (reaches total height ~0.275 m!)
    for hx in (-0.068, 0.068):
        p_b = lid_pivot + (lid_rot @ Vector((0.158 + hx, 0.0, 0.048)))
        add_beveled_box(bm, p_b, Vector((0.014, 0.020, 0.022)), 1, bevel_w=0.002, rot=lid_rot)
    p_grip = lid_pivot + (lid_rot @ Vector((0.158, 0.0, 0.060)))
    add_cylinder(
        bm,
        Matrix.Translation(p_grip) @ lid_rot @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
        radius1=0.009,
        radius2=0.009,
        depth=0.148,
        segs=8,
        mat_idx=1,
    )

    # Front steel draw clasp hanging open on right end (+X)
    add_beveled_box(
        bm,
        center=Vector((cx + 0.165, 0.0, 0.135)),
        size=Vector((0.020, 0.058, 0.072)),
        mat_idx=1,
        bevel_w=0.003,
        rot=Matrix.Rotation(math.radians(14.0), 4, "Y"),
    )

    # Companion cardboard .357 ammo box + 3 loose brass shells lying beside the steel can!
    # Expands total grounded footprint nicely to ~0.43 m x 0.24 m x 0.28 m
    add_beveled_box(
        bm,
        center=Vector((0.148, -0.045, 0.028)),
        size=Vector((0.115, 0.082, 0.056)),
        mat_idx=4,
        bevel_w=0.004,
        rot=Matrix.Rotation(math.radians(-18.0), 4, "Z"),
    )
    shell_specs = [
        (Vector((0.142, 0.055, 0.010)), math.radians(32.0)),
        (Vector((0.175, 0.075, 0.010)), math.radians(-24.0)),
        (Vector((0.115, -0.105, 0.010)), math.radians(68.0)),
    ]
    for sloc, srot in shell_specs:
        sm = Matrix.Translation(sloc) @ Matrix.Rotation(srot, 4, "Z") @ Matrix.Rotation(math.radians(90.0), 4, "Y")
        add_cylinder(bm, sm, radius1=0.0095, radius2=0.009, depth=0.040, segs=8, mat_idx=2)
        add_cylinder(bm, sm @ Matrix.Translation((0.0, 0.0, 0.026)), radius1=0.0082, radius2=0.003, depth=0.015, segs=8, mat_idx=3)

    mesh = bpy.data.meshes.new("PickupAmmoBoxMilitary")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("pickup_ammo_box_military", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["ammo_olive"])   # 0
    obj.data.materials.append(mats["dark_steel"])   # 1
    obj.data.materials.append(mats["brass"])        # 2
    obj.data.materials.append(mats["copper_tip"])   # 3
    obj.data.materials.append(mats["cardboard"])    # 4
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Scale Gauge, GLB Export & EEVEE Preview Render (#222428)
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


def render_preview_sheet(
    medkit: bpy.types.Object,
    ammo: bpy.types.Object,
    stats: dict[str, tuple[int, tuple[float, float, float]]],
    eevee_id: str,
) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = eevee_id
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    # #222428 linear equivalent (~0.016, 0.017, 0.020)
    w = bpy.data.worlds.new("StudioWorld")
    scene.world = w
    bg = ensure_node_tree(w).nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.016, 0.017, 0.020, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    st_col = make_collection("StudioRig")
    key_d = bpy.data.lights.new("KeySun", type="SUN")
    key_d.energy = 3.2
    key_d.color = (1.0, 0.96, 0.90)
    key_o = bpy.data.objects.new("KeySun", key_d)
    key_o.rotation_euler = (math.radians(42.0), math.radians(-18.0), math.radians(32.0))
    link_to_collection(key_o, st_col)

    rim_d = bpy.data.lights.new("Rim", type="AREA")
    rim_d.energy = 140.0
    rim_d.size = 2.6
    rim_d.color = (0.72, 0.85, 1.0)
    rim_o = bpy.data.objects.new("Rim", rim_d)
    rim_o.location = (1.5, 2.0, 1.8)
    point_cam(rim_o, Vector((0.0, 0.0, 0.1)))
    link_to_collection(rim_o, st_col)

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 90.0
    fill_d.size = 3.2
    fill_d.color = (0.90, 0.92, 0.98)
    fill_o = bpy.data.objects.new("Fill", fill_d)
    fill_o.location = (-1.6, -2.0, 1.5)
    point_cam(fill_o, Vector((0.0, 0.0, 0.1)))
    link_to_collection(fill_o, st_col)

    # Subtle matte studio disc (#222428 slightly contrasted floor)
    bm_p = bmesh.new()
    bmesh.ops.create_cone(bm_p, cap_ends=True, cap_tris=False, segments=36, radius1=4.0, radius2=4.0, depth=0.04, matrix=Matrix.Translation((0.0, 0.0, -0.021)))
    m_p = bpy.data.meshes.new("PadM")
    bm_p.to_mesh(m_p)
    bm_p.free()
    pad_o = bpy.data.objects.new("StudioPad", m_p)
    pad_o.data.materials.append(make_flat_pbr_mat("Mat_Pad", (0.021, 0.022, 0.026, 1.0), rough=0.92))
    link_to_collection(pad_o, st_col)

    gauge = build_player_gauge(st_col)
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 42.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    link_to_collection(cam_o, st_col)
    scene.camera = cam_o

    tmp_f = PREVIEW_DIR / "_tmp_pick.png"
    sheet = np.zeros((1080, 1920, 4), dtype=np.uint8)

    # Panel 1 (1280x1080): Side-by-Side 3/4 Top-Down Close-up (Medkit Left, Ammo Box Right)
    medkit.location = (-0.28, 0.0, 0.0)
    medkit.rotation_euler = (0.0, 0.0, math.radians(-14.0))
    ammo.location = (0.28, 0.0, 0.0)
    ammo.rotation_euler = (0.0, 0.0, math.radians(18.0))
    gauge.hide_render = True

    scene.render.resolution_x = 1280
    scene.render.resolution_y = 1080
    cam_o.location = (0.0, -1.24, 0.80)
    point_cam(cam_o, Vector((0.0, 0.0, 0.09)))
    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    sheet[:, 0:1280] = load_png_topdown(tmp_f)

    # Panel 2 (640x1080): 1.75m Player16 Reference Gauge Scale Check
    gauge.hide_render = False
    gauge.location = (-0.36, -0.15, 0.0)
    medkit.location = (0.12, 0.0, 0.0)
    medkit.rotation_euler = (0.0, 0.0, math.radians(-12.0))
    ammo.location = (0.52, 0.0, 0.0)
    ammo.rotation_euler = (0.0, 0.0, math.radians(16.0))

    scene.render.resolution_x = 640
    scene.render.resolution_y = 1080
    cam_o.location = (0.10, -3.55, 1.75)
    point_cam(cam_o, Vector((0.08, 0.0, 0.85)))
    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    sheet[:, 1280:1920] = load_png_topdown(tmp_f)

    if tmp_f.exists():
        tmp_f.unlink()

    sheet[:, 1279:1281] = (72, 78, 88, 255)
    m_tr, m_dim = stats["pickup_medkit_military"]
    a_tr, a_dim = stats["pickup_ammo_box_military"]
    draw_text_rgba(sheet, 20, 18, f"MILITARY MEDKIT | {m_tr} TRIS | {m_dim[0]:.2f} X {m_dim[1]:.2f} X {m_dim[2]:.2f}M", (245, 225, 175, 255), scale=2)
    draw_text_rgba(sheet, 20, 54, f"MILITARY AMMO BOX (M2A1) | {a_tr} TRIS | {a_dim[0]:.2f} X {a_dim[1]:.2f} X {a_dim[2]:.2f}M", (175, 218, 238, 255), scale=2)
    draw_text_rgba(sheet, 1296, 18, "SCALE VS PLAYER16 (1.75M)", (225, 232, 240, 255), scale=2)

    out_png = PREVIEW_DIR / "pickup_medkit_ammo_sheet.png"
    save_numpy_image_png(sheet, out_png, "sRGB")
    print(f"[PREVIEW] Saved {out_png}")

    # Restore clean layout in .blend
    medkit.location = (-0.5, 0.0, 0.0)
    medkit.rotation_euler = (0.0, 0.0, 0.0)
    ammo.location = (0.5, 0.0, 0.0)
    ammo.rotation_euler = (0.0, 0.0, 0.0)
    gauge.location = (-1.4, 0.0, 0.0)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for gd in (SCRIPT_DIR / ".gdignore", PREVIEW_DIR / ".gdignore"):
        if not gd.exists():
            gd.write_text("", encoding="utf-8")

    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER] Version: {bpy.app.version_string} | EEVEE Engine: {eevee_id}")

    med_tex = build_medkit_textures()
    ammo_tex = build_ammo_textures()

    mats = {
        "medkit_case": make_pbr_mat("Mat_MedkitCase", med_tex, metallic=0.14, norm_str=1.0),
        "ammo_olive": make_pbr_mat("Mat_AmmoOlive", ammo_tex, metallic=0.35, norm_str=1.05),
        "dark_steel": make_flat_pbr_mat("Mat_DarkSteel", (0.055, 0.060, 0.065, 1.0), rough=0.45, metallic=0.72),
        "chrome_latch": make_flat_pbr_mat("Mat_ChromeLatch", (0.34, 0.36, 0.38, 1.0), rough=0.34, metallic=0.85),
        "gauze": make_flat_pbr_mat("Mat_MedicalGauze", (0.68, 0.65, 0.58, 1.0), rough=0.92, metallic=0.0),
        "strap": make_flat_pbr_mat("Mat_MedicalStrap", (0.085, 0.092, 0.072, 1.0), rough=0.88, metallic=0.02),
        "brass": make_flat_pbr_mat("Mat_BrassShell", (0.58, 0.41, 0.14, 1.0), rough=0.28, metallic=0.90),
        "copper_tip": make_flat_pbr_mat("Mat_CopperBullet", (0.48, 0.24, 0.12, 1.0), rough=0.32, metallic=0.86),
        "cardboard": make_flat_pbr_mat("Mat_AmmoCardboard", (0.22, 0.19, 0.12, 1.0), rough=0.92, metallic=0.0),
    }

    p_col = make_collection("Area0_MilitaryPickups")
    medkit = build_pickup_medkit(mats, p_col)
    ammo = build_pickup_ammo_box(mats, p_col)

    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== PICKUP GLB EXPORT SUMMARY ===")
    for name, obj in [("pickup_medkit_military", medkit), ("pickup_ammo_box_military", ammo)]:
        tr = count_tris(obj)
        dx, dy, dz = get_dims(obj)
        stats[name] = (tr, (dx, dy, dz))
        glb_path = OUT_DIR / f"{name}.glb"
        export_glb(obj, glb_path)
        print(f"  [GLB] {glb_path.name:28s} | {tr:5d} tris | Dim(X,Y,Z)=({dx:.2f}m x {dy:.2f}m x {dz:.2f}m)")

    render_preview_sheet(medkit, ammo, stats, eevee_id)

    blend_path = OUT_DIR / "area0_pickups.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[BLEND] Saved {blend_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
