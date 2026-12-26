#!/usr/bin/env python3
"""
Blender 5.3.1 Headless Generator: C-130 Hercules Heavy Military Transport Wreck (Area 0 Overhaul v3).
Builds 4 massive hero assets + 3 military crash-scatter props, 2048/1024 PBR textures packed inside GLBs,
master `.blend`, and 3 EEVEE 1920x1080 audit preview PNGs.

Strict Isolation:
  - Writes ONLY inside `tools/blender_assets/` and `res://assets/models/area_0_c130_wreck/`.
  - Zero edits to Godot scenes, scripts, or `area_0_wreck/`.
"""

import math
from pathlib import Path
import bmesh
import bpy
from mathutils import Matrix, Vector
import numpy as np


SCRIPT_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SCRIPT_DIR.parents[1]
OUT_DIR = PROJECT_ROOT / "assets" / "models" / "area_0_c130_wreck"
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
    "(": ["00010", "00100", "01000", "01000", "01000", "00100", "00010"],
    ")": ["01000", "00100", "00010", "00010", "00010", "00100", "01000"],
    "/": ["00001", "00010", "00100", "00100", "01000", "10000", "00000"],
    "|": ["00100", "00100", "00100", "00100", "00100", "00100", "00100"],
    "=": ["00000", "11111", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000", "00000", "00000", "00000", "00000", "00000", "00000"],
}


def stamp_bitmap_mask(mask: np.ndarray, x: int, y: int, text: str, scale: int = 8) -> None:
    """Stamp crisp stencil text onto a 2D [0..1] float mask."""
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
    buf[y0:y1, x0:x0 + 2, :3] = (92, 104, 122)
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
# Blender 5.x Helpers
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


def height_to_normal_rgba(height_map: np.ndarray, strength: float = 4.6) -> np.ndarray:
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
# PBR Textures: 2048x2048 (C-130 Ext, C-130 Int) & 1024x1024 (Props)
# ---------------------------------------------------------------------------
def build_c130_textures() -> dict[str, dict[str, bpy.types.Image]]:
    TEX_DIR.mkdir(parents=True, exist_ok=True)
    res_h = 2048
    n_mac = fbm_noise_2d(res_h, 501, [(6, 0.48), (14, 0.34), (34, 0.18)])
    n_mic = fbm_noise_2d(res_h, 502, [(42, 0.45), (104, 0.35), (240, 0.20)])
    n_soot = fbm_noise_2d(res_h, 503, [(5, 0.46), (13, 0.34), (30, 0.20)])
    n_rust = fbm_noise_2d(res_h, 504, [(10, 0.46), (26, 0.34), (64, 0.20)])
    yy, xx = np.mgrid[0:res_h, 0:res_h]

    # Shared crisp panel seams, rivets, & longitudinal crash gouges
    mx = xx % 256
    my = yy % 512
    seam_groove = (mx <= 3) | (my <= 3)
    seam_chip = (((mx >= 4) & (mx <= 7)) | ((my >= 4) & (my <= 7))) & (n_mic > 0.40)
    rx_d = np.minimum(mx % 32, 32 - (mx % 32))
    ry_d = np.minimum(my % 32, 32 - (my % 32))
    rivet_dots = (
        (((np.abs(mx - 18) <= 2) | (np.abs(mx - 238) <= 2)) & (ry_d <= 2))
        | (((np.abs(my - 18) <= 2) | (np.abs(my - 494) <= 2)) & (rx_d <= 2))
    ) & (~seam_groove)

    rng = np.random.default_rng(1300)
    bare_metal = np.where((n_mic > 0.77) & (n_mac > 0.54), 0.90, 0.0).astype(np.float32)
    for _ in range(360):
        sx, sy = int(rng.integers(0, res_h)), int(rng.integers(0, res_h))
        slen = int(rng.integers(36, 210))
        dx_s, dy_s = float(rng.uniform(-1.0, 1.0)), float(rng.uniform(-0.20, 0.20))
        th = 2 if rng.random() < 0.45 else 1
        for k in range(slen):
            px, py = int(sx + dx_s * k) % res_h, int(sy + dy_s * k) % res_h
            bare_metal[py : min(res_h, py + th), px] = 1.0

    # --- 1) C-130 Exterior: Air Force Light Ghost Grey (#788086 .. #8c9398) + Stencils + Hazard Stripes ---
    ext_col = np.zeros((res_h, res_h, 3), dtype=np.float32)
    ext_col[:, :, 0] = 118.0 + n_mac * 22.0 + (n_mic - 0.5) * 14.0
    ext_col[:, :, 1] = 126.0 + n_mac * 22.0 + (n_mic - 0.5) * 14.0
    ext_col[:, :, 2] = 132.0 + n_mac * 22.0 + (n_mic - 0.5) * 14.0

    # Stencils & stripes placed in non-overlapping horizontal UV bands:
    # - Red rescue identity stripe around Y [0.16 .. 0.22]
    # - Stencil text TAC-04 / RESCUE / DANGER PROP around Y [0.28 .. 0.40]
    # - Yellow/black diagonal hazard band around Y [0.76 .. 0.88]
    red_band = (yy >= int(res_h * 0.16)) & (yy <= int(res_h * 0.22))
    band_wear = ((n_rust < 0.62) & (n_mic > 0.24)).astype(np.float32)
    ext_col[red_band] = ext_col[red_band] * (1.0 - 0.78 * band_wear[red_band, None]) + np.array([124.0, 44.0, 38.0]) * (0.78 * band_wear[red_band, None])

    stencil_mask = np.zeros((res_h, res_h), dtype=np.float32)
    stamp_bitmap_mask(stencil_mask, 90, int(res_h * 0.28), "TAC-04  RESCUE", scale=9)
    stamp_bitmap_mask(stencil_mask, 1120, int(res_h * 0.28), "USAF 64-05", scale=9)
    stamp_bitmap_mask(stencil_mask, 160, int(res_h * 0.60), "DANGER PROP", scale=8)
    stamp_bitmap_mask(stencil_mask, 1150, int(res_h * 0.60), "NO STEP", scale=8)
    stencil_mask *= np.clip(1.0 - bare_metal * 0.8, 0.25, 1.0)
    ext_col = ext_col * (1.0 - stencil_mask[:, :, None] * 0.82) + np.array([34.0, 37.0, 40.0]) * (stencil_mask[:, :, None] * 0.82)

    haz_band = (yy >= int(res_h * 0.78)) & (yy <= int(res_h * 0.88))
    diag = ((xx + yy) // 44) % 2 == 0
    haz_yellow = haz_band & diag
    haz_black = haz_band & (~diag)
    ext_col[haz_yellow] = np.array([164.0, 124.0, 32.0], dtype=np.float32)
    ext_col[haz_black] = np.array([22.0, 24.0, 24.0], dtype=np.float32)

    near_seam = ((mx <= 28) | (mx >= 228) | (my <= 28) | (my >= 484)).astype(np.float32)
    rust_amt = np.clip((n_rust * (0.62 + 0.55 * near_seam) - 0.58) * 3.2, 0.0, 0.90)
    soot_amt = np.clip((n_soot - 0.54) * 2.7, 0.0, 0.94)
    mud_amt = np.clip(((yy.astype(np.float32) / res_h - 0.88) * 3.0) * n_mac, 0.0, 0.72)

    metal_rgb = np.array([148.0, 154.0, 158.0], dtype=np.float32)
    rust_rgb = np.array([74.0, 43.0, 28.0], dtype=np.float32)
    soot_rgb = np.array([16.0, 18.0, 17.0], dtype=np.float32)
    mud_rgb = np.array([46.0, 38.0, 30.0], dtype=np.float32)

    ext_col[seam_chip] = metal_rgb * 0.94
    ext_col = ext_col * (1.0 - bare_metal[:, :, None] * 0.85) + metal_rgb * (bare_metal[:, :, None] * 0.85)
    ext_col = ext_col * (1.0 - rust_amt[:, :, None]) + rust_rgb * rust_amt[:, :, None]
    ext_col[seam_groove] = np.array([26.0, 28.0, 29.0], dtype=np.float32)
    ext_col[rivet_dots] = np.array([76.0, 80.0, 84.0], dtype=np.float32)
    ext_col = ext_col * (1.0 - mud_amt[:, :, None]) + mud_rgb * mud_amt[:, :, None]
    ext_col = ext_col * (1.0 - soot_amt[:, :, None]) + soot_rgb * soot_amt[:, :, None]

    ext_base_rgba = np.empty((res_h, res_h, 4), dtype=np.uint8)
    ext_base_rgba[:, :, :3] = np.clip(ext_col, 14, 210).astype(np.uint8)
    ext_base_rgba[:, :, 3] = 255

    bare_comb = np.maximum(bare_metal, seam_chip.astype(np.float32))
    rough_ext = 0.74 + (n_mic - 0.5) * 0.12 + rust_amt * 0.10
    rough_ext = rough_ext * (1.0 - bare_comb * 0.88) + 0.36 * (bare_comb * 0.88)
    rough_ext = rough_ext * (1.0 - np.maximum(soot_amt, mud_amt)) + 0.94 * np.maximum(soot_amt, mud_amt)
    rough_ext_u8 = np.clip(rough_ext * 255.0, 82, 250).astype(np.uint8)
    ext_rough_rgba = np.stack([rough_ext_u8, rough_ext_u8, rough_ext_u8, np.full_like(rough_ext_u8, 255)], axis=-1)

    h_ext = 0.52 + (n_mac - 0.5) * 0.14 + (n_mic - 0.5) * 0.09
    h_ext[seam_groove] -= 0.44
    h_ext[rivet_dots] += 0.24
    h_ext -= bare_metal * 0.18
    ext_norm_rgba = height_to_normal_rgba(h_ext, strength=4.6)

    # --- 2) C-130 Interior Zinc Chromate (#646a3c) + Scorched Floor/Ribs (2048x2048) ---
    int_col = np.zeros((res_h, res_h, 3), dtype=np.float32)
    int_col[:, :, 0] = 94.0 + n_mac * 22.0 + (n_mic - 0.5) * 14.0
    int_col[:, :, 1] = 102.0 + n_mac * 22.0 + (n_mic - 0.5) * 14.0
    int_col[:, :, 2] = 58.0 + n_mac * 14.0 + (n_mic - 0.5) * 10.0

    corrug = np.sin((xx.astype(np.float32) / res_h) * 2.0 * math.pi * 40.0) * 0.5 + 0.5
    int_col *= (0.86 + 0.20 * corrug[:, :, None])
    int_col = int_col * (1.0 - bare_metal[:, :, None] * 0.72) + metal_rgb * (bare_metal[:, :, None] * 0.72)
    int_col = int_col * (1.0 - rust_amt[:, :, None] * 0.85) + rust_rgb * (rust_amt[:, :, None] * 0.85)
    int_col[seam_groove] *= 0.45
    int_col = int_col * (1.0 - soot_amt[:, :, None] * 0.88) + soot_rgb * (soot_amt[:, :, None] * 0.88)

    int_base_rgba = np.empty((res_h, res_h, 4), dtype=np.uint8)
    int_base_rgba[:, :, :3] = np.clip(int_col, 14, 185).astype(np.uint8)
    int_base_rgba[:, :, 3] = 255

    rough_int = 0.78 + (n_mic - 0.5) * 0.12 + soot_amt * 0.14 - bare_metal * 0.34
    rough_int_u8 = np.clip(rough_int * 255.0, 90, 248).astype(np.uint8)
    int_rough_rgba = np.stack([rough_int_u8, rough_int_u8, rough_int_u8, np.full_like(rough_int_u8, 255)], axis=-1)
    h_int = 0.5 + corrug * 0.16 + (n_mic - 0.5) * 0.14 - bare_metal * 0.16
    h_int[seam_groove] -= 0.32
    int_norm_rgba = height_to_normal_rgba(h_int, strength=4.4)

    # --- 3) Military Scatter Props (1024x1024): Olive Drab / Wood / Weathered Canvas ---
    rp = 1024
    pn_m = fbm_noise_2d(rp, 601, [(8, 0.52), (20, 0.32), (48, 0.16)])
    pn_f = fbm_noise_2d(rp, 602, [(32, 0.45), (84, 0.35), (180, 0.20)])
    p_yy, p_xx = np.mgrid[0:rp, 0:rp]
    p_col = np.zeros((rp, rp, 3), dtype=np.float32)
    # Olive drab military equipment tone (#4f563c .. #626a4a)
    p_col[:, :, 0] = 78.0 + pn_m * 22.0 + (pn_f - 0.5) * 14.0
    p_col[:, :, 1] = 86.0 + pn_m * 22.0 + (pn_f - 0.5) * 14.0
    p_col[:, :, 2] = 60.0 + pn_m * 18.0 + (pn_f - 0.5) * 10.0
    p_plank = ((p_yy % 128) <= 3) | ((p_xx % 256) <= 3)
    p_col[p_plank] *= 0.42
    p_soot = np.clip((pn_m - 0.58) * 2.2, 0.0, 0.85)
    p_col = p_col * (1.0 - p_soot[:, :, None]) + np.array([22.0, 22.0, 20.0]) * p_soot[:, :, None]

    prop_base = np.empty((rp, rp, 4), dtype=np.uint8)
    prop_base[:, :, :3] = np.clip(p_col, 16, 175).astype(np.uint8)
    prop_base[:, :, 3] = 255
    p_rough_u8 = np.clip((0.84 + (pn_f - 0.5) * 0.14 + p_soot * 0.10) * 255.0, 140, 250).astype(np.uint8)
    prop_rough = np.stack([p_rough_u8, p_rough_u8, p_rough_u8, np.full_like(p_rough_u8, 255)], axis=-1)
    p_h = 0.5 + (pn_f - 0.5) * 0.18
    p_h[p_plank] -= 0.35
    prop_norm = height_to_normal_rgba(p_h, strength=4.0)

    return {
        "ext": {
            "base": save_numpy_image_png(ext_base_rgba, TEX_DIR / "tex_c130_ext_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(ext_rough_rgba, TEX_DIR / "tex_c130_ext_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(ext_norm_rgba, TEX_DIR / "tex_c130_ext_normal.png", "Non-Color"),
        },
        "int": {
            "base": save_numpy_image_png(int_base_rgba, TEX_DIR / "tex_c130_int_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(int_rough_rgba, TEX_DIR / "tex_c130_int_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(int_norm_rgba, TEX_DIR / "tex_c130_int_normal.png", "Non-Color"),
        },
        "prop": {
            "base": save_numpy_image_png(prop_base, TEX_DIR / "tex_c130_prop_basecolor.png", "sRGB"),
            "rough": save_numpy_image_png(prop_rough, TEX_DIR / "tex_c130_prop_roughness.png", "Non-Color"),
            "norm": save_numpy_image_png(prop_norm, TEX_DIR / "tex_c130_prop_normal.png", "Non-Color"),
        },
    }


def make_pbr_mat(name: str, tex_set: dict[str, bpy.types.Image], tint: tuple[float, float, float, float], metallic: float = 0.24, uv_scale: float = 1.6, norm_str: float = 1.0) -> bpy.types.Material:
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

    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.blend_type = "MULTIPLY"
    next(s for s in mx.inputs if s.name == "Factor" and s.type == "VALUE").default_value = 1.0
    next(s for s in mx.inputs if s.name == "B" and s.type == "RGBA").default_value = tint
    nt.links.new(ib.outputs["Color"], next(s for s in mx.inputs if s.name == "A" and s.type == "RGBA"))
    nt.links.new(next(s for s in mx.outputs if s.name == "Result" and s.type == "RGBA"), bsdf.inputs["Base Color"])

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


def make_flat_pbr_mat(name: str, rgba: tuple[float, float, float, float], rough: float = 0.90, metallic: float = 0.05, alpha: float = 1.0) -> bpy.types.Material:
    mat = bpy.data.materials.new(name=name)
    bsdf = ensure_node_tree(mat).nodes.get("Principled BSDF")
    if bsdf:
        bsdf.inputs["Base Color"].default_value = rgba
        bsdf.inputs["Roughness"].default_value = rough
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Alpha"].default_value = alpha
    if alpha < 0.99 and hasattr(mat, "blend_method"):
        mat.blend_method = "BLEND"
    return mat


# ---------------------------------------------------------------------------
# Procedural Geometry Helpers
# ---------------------------------------------------------------------------
def value_noise_3d(p: Vector, freq: float, seed_off: float = 0.0) -> float:
    x = p.x * freq + seed_off
    y = p.y * freq + seed_off * 1.37
    z = p.z * freq + seed_off * 2.11
    return (math.sin(x * 1.7 + math.cos(y * 1.3)) + math.cos(y * 1.9 + math.sin(z * 1.5)) + math.sin(z * 2.1 + math.cos(x * 1.1))) / 3.0


def add_box(bm: bmesh.types.BMesh, mat: Matrix, sx: float, sy: float, sz: float, mat_idx: int, cuts: int = 0) -> None:
    bm_t = bmesh.new()
    bmesh.ops.create_cube(bm_t, size=1.0)
    if cuts > 0:
        bmesh.ops.subdivide_edges(bm_t, edges=bm_t.edges[:], cuts=cuts, use_grid_fill=True)
    for v in bm_t.verts:
        v.co = mat @ Vector((v.co.x * sx, v.co.y * sy, v.co.z * sz))
    for f in bm_t.faces:
        f.material_index = mat_idx
    tm = bpy.data.meshes.new("_tb")
    bm_t.to_mesh(tm)
    bm_t.free()
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)


def add_tube(bm: bmesh.types.BMesh, pts: list[Vector], radius: float, segs: int, mat_idx: int) -> None:
    rings = []
    for i, p in enumerate(pts):
        tan = (pts[1] - pts[0]).normalized() if i == 0 else ((pts[-1] - pts[-2]).normalized() if i == len(pts) - 1 else (pts[i + 1] - pts[i - 1]).normalized())
        up = Vector((0.0, 0.0, 1.0)) if abs(tan.z) < 0.92 else Vector((1.0, 0.0, 0.0))
        binorm = tan.cross(up).normalized()
        norm = binorm.cross(tan).normalized()
        ring = [bm.verts.new(p + (binorm * math.cos(s / float(segs) * 2.0 * math.pi) + norm * math.sin(s / float(segs) * 2.0 * math.pi)) * radius) for s in range(segs)]
        rings.append(ring)
    for i in range(len(rings) - 1):
        for s in range(segs):
            sn = (s + 1) % segs
            f = bm.faces.new((rings[i][s], rings[i][sn], rings[i + 1][sn], rings[i + 1][s]))
            f.material_index = mat_idx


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


# ---------------------------------------------------------------------------
# HERO 1: c130_fuselage_cargo.glb (~5.4m W x 11.4m L x 3.6m H, Low South Ramp)
# ---------------------------------------------------------------------------
def build_c130_fuselage_cargo(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    ny = 32
    n_arc = 38
    y_min, y_max = -5.7, 5.7  # 11.4 m length

    outer_grid, inner_grid = [], []
    for iy in range(ny + 1):
        ty = iy / float(ny)
        y_base = y_min + ty * (y_max - y_min)
        row_o, row_i = [], []

        # Low South camera-safe entry / broken rear ramp (ty < 0.24 -> wall height < 0.85 m)
        # Towering C-130 upper walls & arched cargo ceiling ribs reach ~3.55 m!
        south_fade = min(1.0, max(0.0, (ty - 0.08) / 0.22))
        north_tear = 1.0 - max(0.0, (ty - 0.86) / 0.16) * 0.22

        for ia in range(n_arc + 1):
            ta = ia / float(n_arc)
            s = (ta - 0.5) * 2.0
            abs_s = abs(s)

            if abs_s <= 0.52:
                # Wide flat C-130 cargo floor (~3.65m walkable clear width!)
                x = (s / 0.52) * 1.88
                z = 0.05
                nx_in, nz_in = 0.0, 1.0
            else:
                wt = (abs_s - 0.52) / 0.48
                sign_x = 1.0 if s > 0 else -1.0
                # Steep towering C-130 barrel sides + inward curved top shoulder ribs (~3.55m peak!)
                max_ang = math.radians(22.0 + 106.0 * south_fade * north_tear)
                rim_jag = 0.12 * math.sin(ty * 25.0 + sign_x * 1.6) + 0.08 * value_noise_3d(Vector((sign_x, ty * 5.0, 0.0)), 3.2, 4.0)
                ang = wt * (max_ang + rim_jag * wt)
                bulge_x = math.sin(min(ang, 1.48)) * 0.88 - max(0.0, ang - 1.48) * 1.05
                x = sign_x * (1.88 + bulge_x)
                # Arch rises majestically up to ~3.55 m!
                rise_z = (math.sin(min(ang, 1.57)) * 1.85 + max(0.0, ang - 1.1) * 1.55)
                z = 0.05 + rise_z * (0.28 + 0.72 * wt)
                nx_in, nz_in = -sign_x * 0.88, -0.35 if ang > 1.7 else 0.35

            y = y_base
            if iy == 0:
                # Broken low rear ramp skirt facing South (+Z Godot)
                y += 0.24 * math.sin(ta * 19.0)
            elif iy == ny:
                y -= 0.48 * math.cos(ta * 21.0) + 0.24 * value_noise_3d(Vector((x, y_base, z)), 2.5, 2.0)

            if abs_s > 0.54:
                dent = 0.09 * value_noise_3d(Vector((x, y, z)), 1.4, 7.0) + 0.05 * value_noise_3d(Vector((x, y, z)), 3.8, 11.0)
                x += (-1.0 if s > 0 else 1.0) * dent
                z = max(0.05, z + dent * 0.3)

            p_out = Vector((x, y, max(0.0, z)))
            thick = 0.14
            p_in = p_out + Vector((nx_in * thick, 0.0, nz_in * thick))
            if abs_s <= 0.52:
                p_out.z = 0.0
                p_in.z = 0.06
            row_o.append(bm.verts.new(p_out))
            row_i.append(bm.verts.new(p_in))
        outer_grid.append(row_o)
        inner_grid.append(row_i)

    bm.verts.ensure_lookup_table()
    for iy in range(ny):
        for ia in range(n_arc):
            s = ((ia + 0.5) / n_arc - 0.5) * 2.0
            # Punched circular/octagonal C-130 porthole windows on side walls
            is_porthole = (0.68 <= abs(s) <= 0.76) and (iy in (10, 15, 20, 25))
            if is_porthole:
                continue
            f_o = bm.faces.new((outer_grid[iy][ia], outer_grid[iy][ia + 1], outer_grid[iy + 1][ia + 1], outer_grid[iy + 1][ia]))
            f_o.material_index = 0
            f_i = bm.faces.new((inner_grid[iy][ia], inner_grid[iy + 1][ia], inner_grid[iy + 1][ia + 1], inner_grid[iy][ia + 1]))
            f_i.material_index = 2 if abs(s) <= 0.54 else 1

    # Stitch rim & front/back edges
    for iy in range(ny):
        for ia in (0, n_arc):
            f = bm.faces.new((outer_grid[iy][ia], outer_grid[iy + 1][ia], inner_grid[iy + 1][ia], inner_grid[iy][ia])) if ia == 0 else bm.faces.new((outer_grid[iy][ia], inner_grid[iy][ia], inner_grid[iy + 1][ia], outer_grid[iy + 1][ia]))
            f.material_index = 1
    for ia in range(n_arc):
        for iy in (0, ny):
            f = bm.faces.new((outer_grid[iy][ia], inner_grid[iy][ia], inner_grid[iy][ia + 1], outer_grid[iy][ia + 1])) if iy == 0 else bm.faces.new((outer_grid[iy][ia], outer_grid[iy][ia + 1], inner_grid[iy][ia + 1], inner_grid[iy][ia]))
            f.material_index = 1

    # Low fallen rear cargo ramp slab extending South (-Y Blender = +Z Godot), height < 0.35m!
    add_box(bm, Matrix.Translation((0.0, -6.15, 0.04)) @ Matrix.Rotation(math.radians(-4.0), 4, "X"), 3.45, 1.45, 0.10, 2, cuts=1)

    # 8 Heavy C-130 Zinc Chromate Interior Ribs climbing up to ~3.4m + upper arch at North!
    for iy_rib in (5, 9, 13, 17, 21, 25, 28, 30):
        y_r = y_min + (iy_rib / float(ny)) * (y_max - y_min)
        sf = min(1.0, max(0.0, (iy_rib / float(ny) - 0.08) / 0.22))
        for side in (-1.0, 1.0):
            segs_r = 8
            prev_ring = None
            for k in range(segs_r + 1):
                tk = k / float(segs_r)
                h_max = 0.65 + 2.75 * sf
                ang = tk * 1.95
                rx = side * (1.76 + math.sin(min(ang, 1.48)) * 0.78 - max(0.0, ang - 1.48) * 0.85)
                rz = 0.06 + (tk ** 1.05) * h_max
                w_r, d_r = 0.09, 0.14
                ring = [
                    bm.verts.new((rx - side * d_r, y_r - w_r, rz)),
                    bm.verts.new((rx, y_r - w_r, rz)),
                    bm.verts.new((rx, y_r + w_r, rz)),
                    bm.verts.new((rx - side * d_r, y_r + w_r, rz)),
                ]
                if prev_ring is not None:
                    for q in range(4):
                        qn = (q + 1) % 4
                        f = bm.faces.new((prev_ring[q], prev_ring[qn], ring[qn], ring[q]))
                        f.material_index = 1
                prev_ring = ring

    # 6 Longitudinal Zinc Chromate Stringers along inner walls + 3 tie-down cargo rails on floor
    for side in (-1.0, 1.0):
        for sx, sz in [(2.42, 0.95), (2.48, 1.75), (2.15, 2.55)]:
            add_box(bm, Matrix.Translation((side * sx, 0.8, sz)), 0.09, 8.2, 0.09, 1)
    for tx in (-1.32, 0.0, 1.32):
        add_box(bm, Matrix.Translation((tx, -0.3, 0.065)), 0.10, 9.8, 0.025, 2)

    # Row of Paratrooper Jump Seats (faded maroon canvas #702824 + steel frame) tucked along side walls!
    seat_positions = [
        (-1.82, -2.4, 0.08, -0.05), (-1.82, -1.0, -0.12, 0.08), (-1.82, 0.6, 0.05, 0.0), (-1.82, 2.2, 0.18, -0.14), (-1.82, 3.6, -0.06, 0.04),
        (1.82, -2.0, -0.09, 0.05), (1.82, -0.5, 0.14, -0.10), (1.82, 1.1, -0.04, 0.02), (1.82, 2.6, 0.22, -0.16), (1.82, 3.9, 0.05, 0.06),
    ]
    for sx, sy, rz_r, rx_t in seat_positions:
        side = -1.0 if sx < 0 else 1.0
        sm = Matrix.Translation((sx, sy, 0.48)) @ Matrix.Rotation(rz_r, 4, "Z") @ Matrix.Rotation(rx_t, 4, "X")
        # Maroon canvas bench + high backrest
        add_box(bm, sm @ Matrix.Translation((-side * 0.16, 0.0, 0.0)), 0.36, 0.85, 0.06, 3)
        add_box(bm, sm @ Matrix.Translation((side * 0.04, 0.0, 0.42)), 0.06, 0.82, 0.78, 3)
        # Tubular frame stanchions
        for dy_f in (-0.36, 0.36):
            add_box(bm, sm @ Matrix.Translation((-side * 0.30, dy_f, -0.22)), 0.045, 0.045, 0.44, 2)
            add_box(bm, sm @ Matrix.Translation((side * 0.08, dy_f, 0.38)), 0.045, 0.045, 1.10, 2)

    # Hanging interior cables & 3 overhead emergency light housings on ribs
    cables = [
        [Vector((-2.15, -2.5, 2.15)), Vector((-1.95, -0.8, 1.35)), Vector((-2.10, 1.0, 0.95)), Vector((-2.18, 2.6, 1.95))],
        [Vector((2.12, -1.5, 2.25)), Vector((1.92, 0.2, 1.48)), Vector((2.08, 2.1, 1.12))],
        [Vector((-1.75, 2.4, 3.05)), Vector((-1.42, 3.8, 2.15)), Vector((-1.55, 5.2, 1.55))],
    ]
    for cp in cables:
        add_tube(bm, cp, radius=0.042, segs=7, mat_idx=2)

    for ly in (-0.4, 2.1, 4.3):
        add_box(bm, Matrix.Translation((-1.85, ly, 2.72)) @ Matrix.Rotation(math.radians(-32.0), 4, "Y"), 0.16, 0.42, 0.10, 2)
        add_box(bm, Matrix.Translation((1.85, ly, 2.72)) @ Matrix.Rotation(math.radians(32.0), 4, "Y"), 0.16, 0.42, 0.10, 2)

    mesh = bpy.data.meshes.new("C130FuselageCargo")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("c130_fuselage_cargo", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["c130_ext"])
    obj.data.materials.append(mats["c130_int"])
    obj.data.materials.append(mats["c130_dark_steel"])
    obj.data.materials.append(mats["c130_seat_red"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# HERO 2: c130_cockpit_nose.glb (Zona 0B — Blunt Radome, Greenhouse Glass, Impact Berm)
# ---------------------------------------------------------------------------
def build_c130_cockpit_nose(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx_len = 32
    n_ring = 36
    rings_o, rings_i = [], []

    for ix in range(nx_len + 1):
        tx = ix / float(nx_len)  # 0 = jagged torn rear, 1 = blunt C-130 radome tip
        x = -3.4 + tx * 7.2

        # Iconic C-130 cross section: tall box-barrel rear (~4.5m W, ~3.4m H) stepping down at windshield brow to blunt nose radome!
        if tx < 0.42:
            ry = 2.25
            rz = 1.72
            cz = 1.65
        elif tx < 0.68:
            # Cockpit windshield & stepped brow slope
            bt = (tx - 0.42) / 0.26
            ry = 2.25 * (1.0 - 0.22 * bt)
            rz = 1.72 * (1.0 - 0.28 * bt)
            cz = 1.65 - 0.38 * bt
        else:
            # Blunt rounded C-130 radome nosecone plunging slightly into ground berm
            nt = (tx - 0.68) / 0.32
            ry = 1.75 * math.sqrt(max(0.04, 1.0 - (nt ** 1.7) * 0.92))
            rz = 1.24 * math.sqrt(max(0.04, 1.0 - (nt ** 1.7) * 0.92))
            cz = 1.27 - 0.35 * nt

        row_o, row_i = [], []
        for ir in range(n_ring):
            ang = (ir / float(n_ring)) * 2.0 * math.pi
            vy = math.cos(ang) * ry
            vz = cz + math.sin(ang) * rz

            # C-130 flat-bottomed underbelly crushed slightly at impact
            if vz < 0.16:
                vz = 0.08 + (vz - 0.16) * 0.15

            # Deep radome crush + denting
            x_bash = 0.0
            if tx > 0.78:
                cr = (tx - 0.78) / 0.22
                x_bash = -0.34 * cr * max(0.0, math.cos(ang - 0.4))
                vz -= 0.22 * cr
            dent = 0.14 * value_noise_3d(Vector((x, vy, vz)), 1.6, 19.0) + 0.06 * value_noise_3d(Vector((x, vy, vz)), 4.2, 23.0)
            px = x + x_bash
            if ix == 0:
                px += 0.58 * math.sin(ang * 6.0) + 0.28 * math.cos(ang * 11.0)
            elif ix == 1:
                px += 0.24 * math.sin(ang * 6.0)

            p_o = Vector((px, vy * (1.0 + dent * 0.35), max(0.05, vz + dent * 0.45)))
            radial = Vector((0.0, -math.cos(ang), -math.sin(ang))).normalized()
            p_i = p_o + radial * 0.12
            p_i.z = max(0.08, p_in_z := p_i.z)
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        rings_o.append(row_o)
        rings_i.append(row_i)

    bm.verts.ensure_lookup_table()

    for ix in range(nx_len):
        for ir in range(n_ring):
            ir_n = (ir + 1) % n_ring
            ang = ((ir + 0.5) / float(n_ring)) * 2.0 * math.pi
            # C-130 Multi-Pane Greenhouse Windshield (ix 13..19) + Upper Eyebrow Windows (ix 11..12)
            in_front = (0.08 * math.pi <= ang <= 0.92 * math.pi)
            mullion = any(abs(ang - m * math.pi) < 0.052 for m in (0.20, 0.35, 0.50, 0.65, 0.80))
            is_windshield = (13 <= ix <= 19) and in_front and (not mullion)
            is_eyebrow = (10 <= ix <= 11) and (0.24 * math.pi <= ang <= 0.76 * math.pi) and (abs(ang - 0.50 * math.pi) > 0.08)
            is_breach = (4 <= ix <= 9) and (1.58 * math.pi <= ang <= 1.88 * math.pi)
            if is_windshield or is_eyebrow or is_breach:
                continue
            f_o = bm.faces.new((rings_o[ix][ir], rings_o[ix][ir_n], rings_o[ix + 1][ir_n], rings_o[ix + 1][ir]))
            f_o.material_index = 4 if ix >= 25 else 0  # Mat_RadomeBlack on blunt nose radome!
            f_i = bm.faces.new((rings_i[ix][ir], rings_i[ix + 1][ir], rings_i[ix + 1][ir_n], rings_i[ix][ir_n]))
            f_i.material_index = 1

    for ir in range(n_ring):
        ir_n = (ir + 1) % n_ring
        f = bm.faces.new((rings_o[0][ir], rings_i[0][ir], rings_i[0][ir_n], rings_o[0][ir_n]))
        f.material_index = 1
    rad_tip = bm.verts.new((3.62, -0.10, 0.76))
    for ir in range(n_ring):
        ir_n = (ir + 1) % n_ring
        f = bm.faces.new((rings_o[nx_len][ir], rings_o[nx_len][ir_n], rad_tip))
        f.material_index = 4

    # Protruding rear torn stringers, curved ribs & dangling pipes at rear fracture (-X)
    for ang_s in (0.3, 0.85, 1.4, 2.0, 2.6, 3.4, 5.5):
        sy = math.cos(ang_s) * 2.08
        sz = max(0.32, 1.60 + math.sin(ang_s) * 1.50)
        add_box(bm, Matrix.Translation((-3.68, sy, sz)) @ Matrix.Rotation(math.radians(9.0 * math.sin(ang_s)), 4, "Z"), 1.05, 0.10, 0.10, 1)

    for cp in [
        [Vector((-3.2, -1.1, 2.0)), Vector((-3.85, -1.25, 1.2)), Vector((-4.25, -1.05, 0.45))],
        [Vector((-3.1, 1.05, 1.9)), Vector((-3.75, 1.22, 1.1)), Vector((-4.15, 0.92, 0.42))],
        [Vector((-3.2, 0.05, 2.65)), Vector((-3.85, 0.20, 1.85)), Vector((-4.05, 0.14, 1.05))],
    ]:
        add_tube(bm, cp, radius=0.045, segs=7, mat_idx=2)

    # Interior C-130 Flight Deck: wide overhead & main glare-shield instrument console + 2 yokes + 2 pilot seats
    cm = Matrix.Translation((0.55, 0.0, 1.38)) @ Matrix.Rotation(math.radians(12.0), 4, "Y")
    add_box(bm, cm, 0.85, 2.65, 0.72, 2)
    add_box(bm, cm @ Matrix.Translation((0.12, 0.0, 0.42)), 0.52, 2.40, 0.16, 4)
    for py, rz_s in [(-0.75, 0.20), (0.75, -0.15)]:
        sm = Matrix.Translation((-0.72, py, 1.06)) @ Matrix.Rotation(rz_s, 4, "Z") @ Matrix.Rotation(0.14, 4, "Y")
        add_box(bm, sm, 0.65, 0.60, 0.20, 3)
        add_box(bm, sm @ Matrix.Translation((-0.26, 0.0, 0.48)), 0.18, 0.58, 0.92, 3)
        ym = Matrix.Translation((-0.02, py, 1.35)) @ Matrix.Rotation(math.radians(-20.0), 4, "Y")
        add_box(bm, ym, 0.08, 0.08, 0.55, 2)
        add_box(bm, ym @ Matrix.Translation((0.0, 0.0, 0.28)), 0.07, 0.36, 0.07, 2)

    # Jagged triangular glass shards clinging to greenhouse windshield frames
    for sx, sy, sz, sw, sh in [
        (0.62, -1.25, 2.38, 0.44, 0.34),
        (0.85, 1.28, 2.32, 0.40, 0.32),
        (1.02, -0.26, 2.48, 0.36, 0.28),
        (0.92, 0.42, 2.44, 0.34, 0.26),
    ]:
        v1 = bm.verts.new((sx, sy, sz))
        v2 = bm.verts.new((sx + sw, sy + sh * 0.6, sz - sh * 0.45))
        v3 = bm.verts.new((sx + sw * 0.25, sy - sh * 0.3, sz - sh * 0.92))
        f = bm.faces.new((v1, v2, v3))
        f.material_index = 5

    # Churned earth / impact mud berm around buried nosecone bottom (`Mat_ImpactDirt`)
    bm_berm = bmesh.new()
    bmesh.ops.create_uvsphere(bm_berm, u_segments=24, v_segments=12, radius=1.0)
    for v in bm_berm.verts:
        # Flatten bottom Z <= 0, form uneven plowed dirt mound wrapping front-bottom of cockpit
        v.co.x = v.co.x * 3.15 + 0.95
        v.co.y = v.co.y * 2.45
        v.co.z = max(0.0, v.co.z * 0.58 + 0.08 * value_noise_3d(v.co, 2.2, 60.0))
    for f in bm_berm.faces:
        f.material_index = 6
    tm_b = bpy.data.meshes.new("_tb_berm")
    bm_berm.to_mesh(tm_b)
    bm_berm.free()
    bm.from_mesh(tm_b)
    bpy.data.meshes.remove(tm_b)

    mesh = bpy.data.meshes.new("C130CockpitNose")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("c130_cockpit_nose", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(-4.0), math.radians(7.0), math.radians(-12.0))
    obj.data.materials.append(mats["c130_ext"])
    obj.data.materials.append(mats["c130_int"])
    obj.data.materials.append(mats["c130_dark_steel"])
    obj.data.materials.append(mats["c130_seat_red"])
    obj.data.materials.append(mats["c130_radome"])
    obj.data.materials.append(mats["c130_glass"])
    obj.data.materials.append(mats["c130_dirt"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# HERO 3: c130_wing_high_broken.glb (Zona 0C — 10m Tapered Wing + Nacelle + Fowler Flaps)
# ---------------------------------------------------------------------------
def build_c130_wing_broken(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx_span = 44
    n_prof = 38
    span = 9.4  # ~10.4m total with protruding root spars & bent tip
    rings = []
    for ix in range(nx_span + 1):
        tx = ix / float(nx_span)
        x = -span * 0.5 + tx * span
        chord = 4.25 * (1.0 - 0.44 * tx)
        thick = 0.72 * (1.0 - 0.46 * tx)
        row = []
        for ip in range(n_prof):
            ang = (ip / float(n_prof)) * 2.0 * math.pi
            yc = 0.5 * math.cos(ang) * chord + tx * 0.65
            zc = 0.5 * math.sin(ang) * thick * (0.76 + 0.24 * math.cos(ang))
            if math.sin(ang) > 0:
                zc += 0.08 * thick
            xj = x
            if ix == 0:
                xj += 0.45 * math.sin(ang * 5.0) + 0.20 * value_noise_3d(Vector((x, yc, zc)), 2.0, 5.0)
            elif ix == nx_span:
                xj -= 0.36 * math.cos(ang * 4.0) + 0.16 * value_noise_3d(Vector((x, yc, zc)), 2.0, 9.0)
            dent = 0.06 * value_noise_3d(Vector((xj, yc, zc)), 1.6, 31.0)
            row.append(bm.verts.new((xj, yc, zc + dent)))
        rings.append(row)

    bm.verts.ensure_lookup_table()
    for ix in range(nx_span):
        for ip in range(n_prof):
            ip_n = (ip + 1) % n_prof
            ang = ((ip + 0.5) / float(n_prof)) * 2.0 * math.pi
            if (12 <= ix <= 18) and (0.22 * math.pi <= ang <= 0.68 * math.pi):
                continue
            f = bm.faces.new((rings[ix][ip], rings[ix][ip_n], rings[ix + 1][ip_n], rings[ix + 1][ip]))
            f.material_index = 0 if (2 <= ix <= nx_span - 3) else 2

    # 4 heavy zinc-chromate root main spars + hydraulic hoses jutting out of root fracture (-X)
    for sy in (-0.92, -0.25, 0.42, 1.05):
        sm = Matrix.Translation((-span * 0.5 - 0.55, sy, 0.0)) @ Matrix.Rotation(math.radians(7.0 if sy > 0 else -8.0), 4, "Z")
        add_box(bm, sm, 1.65, 0.20, 0.44, 1, cuts=1)
        add_box(bm, sm, 1.68, 0.32, 0.07, 1, cuts=1)
    for wp in [
        [Vector((-span * 0.5 + 0.4, -0.5, 0.05)), Vector((-span * 0.5 - 0.7, -0.62, -0.08)), Vector((-span * 0.5 - 1.35, -0.40, -0.22))],
        [Vector((-span * 0.5 + 0.3, 0.25, 0.08)), Vector((-span * 0.5 - 0.65, 0.42, 0.14)), Vector((-span * 0.5 - 1.25, 0.68, -0.10))],
    ]:
        add_tube(bm, wp, radius=0.052, segs=8, mat_idx=2)

    # Internal zinc-chromate wing ribs + longitudinal stringers inside inspection bay
    for rx, ry, cl in [(-span * 0.5 + 0.22, 0.0, 3.65), (-1.95, 0.14, 3.20), (-1.40, 0.20, 3.05), (-0.85, 0.26, 2.90), (-0.30, 0.32, 2.75), (span * 0.5 - 0.25, 0.62, 2.25)]:
        add_box(bm, Matrix.Translation((rx, ry, 0.0)), 0.13, cl, 0.46, 1)
    for sy_str in (-0.35, 0.10, 0.55):
        add_box(bm, Matrix.Translation((-1.25, sy_str, 0.14)), 2.25, 0.07, 0.09, 1)

    # 1 Torn Hollow Engine Nacelle projecting forward off wing leading edge (-Y)!
    n_seg, n_len = 26, 12
    nac_r = []
    for ix_n in range(n_len + 1):
        tn = ix_n / float(n_len)
        ny = -0.35 - tn * 2.55
        rad_n = 0.68 * (1.0 - 0.22 * tn)
        ring = []
        for ir in range(n_seg):
            a = (ir / float(n_seg)) * 2.0 * math.pi
            vx = 0.45 + math.cos(a) * rad_n
            vz = -0.05 + math.sin(a) * rad_n * 0.92
            ring.append(bm.verts.new((vx, ny + (0.18 * math.sin(a * 4.0) if ix_n == n_len else 0.0), vz)))
        nac_r.append(ring)
    for ix_n in range(n_len):
        for ir in range(n_seg):
            ir_n = (ir + 1) % n_seg
            if ix_n >= 8 and (ir % 3 == 0):
                continue  # ragged ripped nacelle front rim
            f = bm.faces.new((nac_r[ix_n][ir], nac_r[ix_n][ir_n], nac_r[ix_n + 1][ir_n], nac_r[ix_n + 1][ir]))
            f.material_index = 2 if ix_n >= 8 else 0
    # Exposed firewall & compressor rings inside hollow torn nacelle
    for bi in range(10):
        ba = (bi / 10.0) * 2.0 * math.pi
        add_box(bm, Matrix.Translation((0.45 + math.cos(ba) * 0.34, -2.05, -0.05 + math.sin(ba) * 0.32)) @ Matrix.Rotation(ba, 4, "Y"), 0.08, 0.72, 0.14, 2)

    # Hanging bent Fowler flaps + track fairings along trailing edge (+Y)
    for fx, fw, r_x in [(-1.35, 3.05, 20.0), (1.95, 2.75, -14.0)]:
        fm = Matrix.Translation((fx, 2.10, -0.08)) @ Matrix.Rotation(math.radians(r_x), 4, "X") @ Matrix.Rotation(math.radians(-6.0), 4, "Z")
        add_box(bm, fm, fw, 0.85, 0.18, 0, cuts=2)
        for hx in (-fw * 0.34, 0.0, fw * 0.34):
            add_box(bm, fm @ Matrix.Translation((hx, -0.45, 0.0)), 0.15, 0.42, 0.24, 1)

    mesh = bpy.data.meshes.new("C130WingHighBroken")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("c130_wing_high_broken", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(-6.0), math.radians(5.0), math.radians(10.0))
    obj.data.materials.append(mats["c130_ext"])
    obj.data.materials.append(mats["c130_int"])
    obj.data.materials.append(mats["c130_dark_steel"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# HERO 4: c130_turboprop_engine_debris.glb (Area Tengah — Giant 4-Blade Props & Scorched Bay)
# ---------------------------------------------------------------------------
def build_c130_engine_debris(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()

    nx, n_ring = 26, 34
    rings_o, rings_i = [], []
    for ix in range(nx + 1):
        tx = ix / float(nx)
        x = -1.65 + tx * 3.30  # ~3.4-3.6m casing length
        ry = 0.72 - 0.16 * (tx ** 1.6)
        rz = 0.66 - 0.14 * (tx ** 1.6)
        row_o, row_i = [], []
        for ir in range(n_ring):
            ang = (ir / float(n_ring)) * 2.0 * math.pi
            vy = math.cos(ang) * ry
            vz = 0.64 + math.sin(ang) * rz
            if vz < 0.12:
                vz = 0.05 + (vz - 0.12) * 0.2
            dent = 0.11 * value_noise_3d(Vector((x, vy, vz)), 2.2, 43.0)
            p_o = Vector((x, vy * (1.0 + dent), max(0.02, vz + dent * 0.65)))
            radial = Vector((0.0, -math.cos(ang), -math.sin(ang))).normalized()
            p_i = p_o + radial * 0.09
            row_o.append(bm.verts.new(p_o))
            row_i.append(bm.verts.new(p_i))
        rings_o.append(row_o)
        rings_i.append(row_i)

    bm.verts.ensure_lookup_table()
    for ix in range(nx):
        for ir in range(n_ring):
            ir_n = (ir + 1) % n_ring
            ang = ((ir + 0.5) / float(n_ring)) * 2.0 * math.pi
            if (4 <= ix <= 20) and (-0.18 * math.pi <= ang <= 0.72 * math.pi):
                continue
            f_o = bm.faces.new((rings_o[ix][ir], rings_o[ix][ir_n], rings_o[ix + 1][ir_n], rings_o[ix + 1][ir]))
            f_o.material_index = 2 if ix >= 15 else 0
            f_i = bm.faces.new((rings_i[ix][ir], rings_i[ix + 1][ir], rings_i[ix + 1][ir_n], rings_i[ix][ir_n]))
            f_i.material_index = 1

    # Exposed Allison T56 turboprop block, firewall ring, 16 turbine blades & bent exhaust tailpipes
    rcore = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=22, radius1=0.42, radius2=0.34, depth=2.35,
        matrix=Matrix.Translation((-0.05, 0.0, 0.62)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
    )
    for v in rcore["verts"]:
        for f in v.link_faces:
            f.material_index = 2

    for ci in range(16):
        ca = (ci / 16.0) * 2.0 * math.pi + 0.15
        add_box(bm, Matrix.Translation((0.15, math.cos(ca) * 0.40, 0.62 + math.sin(ca) * 0.40)) @ Matrix.Rotation(ca, 4, "X"), 0.85, 0.16, 0.11, 1)
    for fi in range(12):
        fa = (fi / 12.0) * 2.0 * math.pi
        add_box(bm, Matrix.Translation((1.02, math.cos(fa) * 0.36, 0.62 + math.sin(fa) * 0.36)) @ Matrix.Rotation(fa, 4, "X"), 0.12, 0.14, 0.24, 2)

    for ex in [
        [Vector((-0.35, 0.36, 0.86)), Vector((-1.15, 0.64, 0.78)), Vector((-1.85, 0.76, 0.38))],
        [Vector((-0.10, 0.42, 0.52)), Vector((-0.95, 0.72, 0.36)), Vector((-1.75, 0.62, 0.14))],
    ]:
        add_tube(bm, ex, radius=0.085, segs=9, mat_idx=2)

    # Massive Spinner Hub (+X)
    rhub = bmesh.ops.create_cone(
        bm, cap_ends=True, cap_tris=False, segments=22, radius1=0.34, radius2=0.07, depth=0.72,
        matrix=Matrix.Translation((1.88, 0.0, 0.62)) @ Matrix.Rotation(math.radians(90.0), 4, "Y"),
    )
    for v in rhub["verts"]:
        for f in v.link_faces:
            f.material_index = 2

    # GIANT 4-BLADED C-130 PROPELLER (2.6-2.8m total span, ~1.75-1.95m dramatic height!)
    blade_specs = [
        (math.radians(24.0), 1.38, math.radians(44.0), math.radians(22.0)),    # Blade 1: dramatic bent curve backward & high (~1.85m!)
        (math.radians(114.0), 0.88, math.radians(-26.0), math.radians(-22.0)), # Blade 2: jagged snapped mid-blade
        (math.radians(208.0), 1.28, math.radians(32.0), math.radians(-24.0)),  # Blade 3: driven sideways/ground
        (math.radians(298.0), 1.32, math.radians(-38.0), math.radians(25.0)),  # Blade 4: dug obliquely into mud
    ]
    for b_ang, b_len, bend_y, twist_x in blade_specs:
        bm_b = bmesh.new()
        bmesh.ops.create_cube(bm_b, size=1.0)
        bmesh.ops.subdivide_edges(bm_b, edges=bm_b.edges[:], cuts=4, use_grid_fill=True)
        for v in bm_b.verts:
            t_b = v.co.z + 0.5
            v.co.x *= 0.085
            v.co.y *= (0.31 - 0.07 * t_b)
            v.co.z = t_b * b_len
            tw = twist_x * t_b
            ny = v.co.y * math.cos(tw) - v.co.x * math.sin(tw)
            nx_v = v.co.y * math.sin(tw) + v.co.x * math.cos(tw)
            v.co.x = nx_v - (t_b ** 1.7) * math.sin(bend_y) * 0.52
            v.co.y = ny
        bmesh.ops.transform(bm_b, matrix=Matrix.Translation((1.72, 0.0, 0.62)) @ Matrix.Rotation(b_ang, 4, "X"), verts=bm_b.verts)
        for v in bm_b.verts:
            if v.co.z < 0.04:
                v.co.z = 0.04
        for f in bm_b.faces:
            f.material_index = 3  # Matte prop blade w/ yellow hazard stripe capability
        tm = bpy.data.meshes.new("_tb_p")
        bm_b.to_mesh(tm)
        bm_b.free()
        bm.from_mesh(tm)
        bpy.data.meshes.remove(tm)

    # 5 Irregular curled sheet-metal shards + low scorched dirt mound at base
    shards = [
        [(0.45, 0.92), (1.35, 0.85), (1.58, 1.38), (0.85, 1.65), (0.25, 1.32)],
        [(-0.35, -0.95), (0.58, -1.05), (0.76, -1.55), (-0.18, -1.68), (-0.65, -1.25)],
        [(-1.45, -0.68), (-0.65, -0.88), (-0.75, -1.38), (-1.65, -1.18)],
        [(-1.15, 0.95), (-0.35, 1.12), (-0.48, 1.58), (-1.35, 1.42)],
        [(1.25, -0.65), (1.92, -0.58), (2.05, -1.02), (1.42, -1.18)],
    ]
    for si, pts in enumerate(shards):
        bv, tv = [], []
        for pi, (px, py) in enumerate(pts):
            cz = 0.04 + (0.11 if pi % 2 == 1 else 0.02)
            bv.append(bm.verts.new((px, py, max(0.01, cz - 0.03))))
            tv.append(bm.verts.new((px, py, cz + 0.02)))
        bm.faces.new(tv).material_index = 0 if si % 2 == 0 else 2
        bm.faces.new(list(reversed(bv))).material_index = 1
        for pi in range(len(pts)):
            pn = (pi + 1) % len(pts)
            bm.faces.new((bv[pi], bv[pn], tv[pn], tv[pi])).material_index = 1

    # Low scorched impact dirt mound
    bm_m = bmesh.new()
    bmesh.ops.create_uvsphere(bm_m, u_segments=20, v_segments=10, radius=1.0)
    for v in bm_m.verts:
        v.co.x *= 2.15
        v.co.y *= 1.55
        v.co.z = max(0.0, v.co.z * 0.28 + 0.04 * value_noise_3d(v.co, 2.5, 70.0))
    for f in bm_m.faces:
        f.material_index = 4
    tm_m = bpy.data.meshes.new("_tm_d")
    bm_m.to_mesh(tm_m)
    bm_m.free()
    bm.from_mesh(tm_m)
    bpy.data.meshes.remove(tm_m)

    mesh = bpy.data.meshes.new("C130TurbopropEngineDebris")
    bm.to_mesh(mesh)
    bm.free()

    obj = bpy.data.objects.new("c130_turboprop_engine_debris", mesh)
    link_to_collection(obj, col)
    obj.rotation_euler = (math.radians(4.0), math.radians(-3.0), math.radians(14.0))
    obj.data.materials.append(mats["c130_ext"])
    obj.data.materials.append(mats["c130_int"])
    obj.data.materials.append(mats["c130_dark_steel"])
    obj.data.materials.append(mats["c130_prop_blade"])
    obj.data.materials.append(mats["c130_dirt"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# SCATTER PROPS (3 separate GLBs, ~800-2,500 tris each)
# ---------------------------------------------------------------------------
def build_prop_cargo_pallet(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    # Tilted 463L military aluminium cargo pallet (~2.4 x 2.0 x 1.2m) with corner tie-down rings & rails
    pm = Matrix.Rotation(math.radians(7.0), 4, "X") @ Matrix.Rotation(math.radians(-6.0), 4, "Y")
    add_box(bm, pm @ Matrix.Translation((0.0, 0.0, 0.14)), 2.35, 1.95, 0.14, 1, cuts=2)
    for rx in (-1.12, 1.12):
        add_box(bm, pm @ Matrix.Translation((rx, 0.0, 0.20)), 0.10, 1.95, 0.08, 1, cuts=1)
    for ry in (-0.92, 0.92):
        add_box(bm, pm @ Matrix.Translation((0.0, ry, 0.20)), 2.35, 0.10, 0.08, 1, cuts=1)

    # 5 stacked & spilled olive/wood military supply crates with corner cleats & reinforcement battens
    crates = [
        ((-0.45, -0.35, 0.56), (0.85, 0.72, 0.68), 0.12, 0.0, 0),
        ((0.48, -0.30, 0.52), (0.78, 0.78, 0.60), -0.18, 0.05, 1),
        ((-0.35, 0.48, 0.48), (0.95, 0.64, 0.52), 0.08, -0.04, 0),
        ((0.35, 0.45, 0.46), (0.72, 0.62, 0.48), 0.35, 0.15, 1),
        ((-0.10, -0.10, 1.02), (0.68, 0.58, 0.44), 0.42, 0.25, 0),  # top crate tilted
    ]
    for loc, sz, rz, ry, mi in crates:
        cm = pm @ Matrix.Translation(loc) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y")
        add_box(bm, cm, sz[0], sz[1], sz[2], mi, cuts=2)
        # Exterior wooden/steel framing ribs + top latches on crates
        add_box(bm, cm @ Matrix.Translation((0.0, 0.0, sz[2] * 0.50)), sz[0] * 1.03, sz[1] * 1.03, 0.05, 1)
        add_box(bm, cm @ Matrix.Translation((0.0, 0.0, -sz[2] * 0.46)), sz[0] * 1.03, sz[1] * 1.03, 0.05, 1)
    # Torn cargo netting straps draped over crates
    for sx in (-0.65, -0.22, 0.22, 0.65):
        add_tube(bm, [pm @ Vector((sx, -0.95, 0.18)), pm @ Vector((sx * 0.9, -0.35, 0.96)), pm @ Vector((sx * 1.05, 0.35, 0.90)), pm @ Vector((sx, 0.95, 0.16))], 0.025, 7, 2)

    mesh = bpy.data.meshes.new("C130PropCargoPallet")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("c130_prop_cargo_pallet", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["c130_prop_olive"])
    obj.data.materials.append(mats["c130_dark_steel"])
    obj.data.materials.append(mats["c130_seat_red"])
    finalize_mesh_obj(obj)
    return obj


def build_prop_parachute_pack(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    # Military parachute pack + rucksack + pockets/buckles + crumpled fabric billows + webbing (~2.2 x 1.6 x 0.5m)
    p1_m = Matrix.Translation((-0.65, -0.20, 0.18)) @ Matrix.Rotation(math.radians(18.0), 4, "Z")
    add_box(bm, p1_m, 0.58, 0.44, 0.34, 0, cuts=2)
    add_box(bm, p1_m @ Matrix.Translation((0.0, 0.24, 0.02)), 0.38, 0.08, 0.24, 2, cuts=1)
    add_box(bm, Matrix.Translation((-0.15, 0.35, 0.14)) @ Matrix.Rotation(math.radians(-35.0), 4, "Z"), 0.48, 0.38, 0.26, 2, cuts=2)
    # Crumpled olive parachute canopy mound on ground (richer fabric folds)
    bm_c = bmesh.new()
    bmesh.ops.create_grid(bm_c, x_segments=26, y_segments=22, size=1.0)
    for v in bm_c.verts:
        nx, ny = v.co.x, v.co.y
        r = math.sqrt(nx * nx + ny * ny)
        v.co.x = nx * 0.95 + 0.38
        v.co.y = ny * 0.72 + 0.05
        v.co.z = max(0.02, (1.0 - min(1.0, r * 0.85)) * (0.28 + 0.15 * math.sin(nx * 9.0) * math.cos(ny * 7.5)))
    for f in bm_c.faces:
        f.material_index = 0
    tm = bpy.data.meshes.new("_tp_can")
    bm_c.to_mesh(tm)
    bm_c.free()
    bm.from_mesh(tm)
    bpy.data.meshes.remove(tm)
    # Splayed webbing cords
    for wy in (-0.52, -0.25, 0.02, 0.28, 0.55):
        add_tube(bm, [Vector((-0.55, -0.15, 0.16)), Vector((0.05, wy * 0.7, 0.07)), Vector((0.88, wy, 0.03))], 0.018, 6, 1)

    mesh = bpy.data.meshes.new("C130PropParachutePack")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("c130_prop_parachute_pack", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["c130_prop_olive"])
    obj.data.materials.append(mats["c130_dark_steel"])
    obj.data.materials.append(mats["c130_seat_red"])
    finalize_mesh_obj(obj)
    return obj


def build_prop_wreck_debris(mats: dict[str, bpy.types.Material], col: bpy.types.Collection) -> bpy.types.Object:
    bm = bmesh.new()
    # Solidified double-sided curved hull skin panel with circular porthole rim + zinc I-beam + crate shards
    nx_g, ny_g = 20, 16
    grid_t, grid_b = [], []
    for iy in range(ny_g + 1):
        rt, rb = [], []
        for ix in range(nx_g + 1):
            px = -1.05 + (ix / float(nx_g)) * 2.10
            py = -0.68 + (iy / float(ny_g)) * 1.36
            pz = 0.07 + 0.19 * (1.0 - (px / 1.1) ** 2) + 0.05 * math.sin(px * 4.0 + py * 3.0)
            rt.append(bm.verts.new((px, py, max(0.04, pz))))
            rb.append(bm.verts.new((px, py, max(0.01, pz - 0.035))))
        grid_t.append(rt)
        grid_b.append(rb)
    for iy in range(ny_g):
        for ix in range(nx_g):
            if (7 <= ix <= 11) and (5 <= iy <= 9):
                continue
            bm.faces.new((grid_t[iy][ix], grid_t[iy][ix + 1], grid_t[iy + 1][ix + 1], grid_t[iy + 1][ix])).material_index = 0
            bm.faces.new((grid_b[iy][ix], grid_b[iy + 1][ix], grid_b[iy + 1][ix + 1], grid_b[iy][ix + 1])).material_index = 1
    # Raised zinc-chromate porthole collar ring + riveted ribs
    for ip in range(12):
        ang = (ip / 12.0) * 2.0 * math.pi
        px = -0.05 + math.cos(ang) * 0.28
        py = -0.02 + math.sin(ang) * 0.26
        add_box(bm, Matrix.Translation((px, py, 0.24)) @ Matrix.Rotation(ang, 4, "Z"), 0.06, 0.14, 0.07, 1)
    # Bent zinc structural I-beam resting across panel (top + bottom flanges)
    ibm = Matrix.Translation((0.25, 0.15, 0.34)) @ Matrix.Rotation(math.radians(24.0), 4, "Z") @ Matrix.Rotation(math.radians(14.0), 4, "Y")
    add_box(bm, ibm, 2.35, 0.10, 0.24, 1, cuts=2)
    add_box(bm, ibm @ Matrix.Translation((0.0, 0.0, 0.11)), 2.35, 0.22, 0.04, 1, cuts=1)
    add_box(bm, ibm @ Matrix.Translation((0.0, 0.0, -0.11)), 2.35, 0.22, 0.04, 1, cuts=1)
    # Splintered crate planks
    for pl_loc, pl_rot in [((-0.75, 0.55, 0.08), 0.55), ((0.85, -0.52, 0.09), -0.42), ((0.15, -0.68, 0.07), 0.12)]:
        add_box(bm, Matrix.Translation(pl_loc) @ Matrix.Rotation(pl_rot, 4, "Z"), 0.85, 0.22, 0.06, 2, cuts=1)

    mesh = bpy.data.meshes.new("C130PropWreckDebris")
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new("c130_prop_wreck_debris", mesh)
    link_to_collection(obj, col)
    obj.data.materials.append(mats["c130_ext"])
    obj.data.materials.append(mats["c130_int"])
    obj.data.materials.append(mats["c130_prop_olive"])
    finalize_mesh_obj(obj)
    return obj


# ---------------------------------------------------------------------------
# Player 1.75m Reference Gauge & GLB Export & Previews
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


def render_all_previews(
    heroes: dict[str, bpy.types.Object],
    scatters: dict[str, bpy.types.Object],
    stats: dict[str, tuple[int, tuple[float, float, float]]],
    eevee_id: str,
) -> None:
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    scene = bpy.context.scene
    scene.render.engine = eevee_id
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.view_transform = "Standard"

    st_world = bpy.data.worlds.new("StudioWorld")
    scene.world = st_world
    bg = ensure_node_tree(st_world).nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.042, 0.046, 0.056, 1.0)
        bg.inputs["Strength"].default_value = 1.0

    st_col = make_collection("StudioRig")
    key_d = bpy.data.lights.new("KeySun", type="SUN")
    key_d.energy = 2.9
    key_d.color = (1.0, 0.96, 0.91)
    key_o = bpy.data.objects.new("KeySun", key_d)
    key_o.rotation_euler = (math.radians(46.0), math.radians(-20.0), math.radians(35.0))
    link_to_collection(key_o, st_col)

    rim_d = bpy.data.lights.new("Rim", type="AREA")
    rim_d.energy = 580.0
    rim_d.size = 8.0
    rim_d.color = (0.72, 0.85, 1.0)
    rim_o = bpy.data.objects.new("Rim", rim_d)
    rim_o.location = (8.0, 10.0, 7.5)
    point_cam(rim_o, Vector((0.0, 0.0, 1.2)))
    link_to_collection(rim_o, st_col)

    fill_d = bpy.data.lights.new("Fill", type="AREA")
    fill_d.energy = 260.0
    fill_d.size = 9.0
    fill_d.color = (0.88, 0.91, 0.96)
    fill_o = bpy.data.objects.new("Fill", fill_d)
    fill_o.location = (-8.0, -9.0, 5.5)
    point_cam(fill_o, Vector((0.0, 0.0, 1.2)))
    link_to_collection(fill_o, st_col)

    bm_pad = bmesh.new()
    bmesh.ops.create_cone(bm_pad, cap_ends=True, cap_tris=False, segments=36, radius1=8.0, radius2=8.0, depth=0.06, matrix=Matrix.Translation((0.0, 0.0, -0.032)))
    m_pad = bpy.data.meshes.new("PadM")
    bm_pad.to_mesh(m_pad)
    bm_pad.free()
    pad_o = bpy.data.objects.new("StudioPad", m_pad)
    pad_o.data.materials.append(make_flat_pbr_mat("Mat_Pad", (0.065, 0.072, 0.082, 1.0), rough=0.94))
    link_to_collection(pad_o, st_col)

    gauge = build_player_gauge(st_col)
    cam_d = bpy.data.cameras.new("Cam")
    cam_d.lens = 34.0
    cam_o = bpy.data.objects.new("Cam", cam_d)
    link_to_collection(cam_o, st_col)
    scene.camera = cam_o

    all_objs = {**heroes, **scatters}
    for o in all_objs.values():
        o.hide_render = True
        o.location = (0.0, 0.0, 0.0)

    # ------------------------------------------------------------------
    # 1. c130_hero_asset_sheet.png (2x2 Grid, 1920x1080)
    # ------------------------------------------------------------------
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    hero_views = [
        ("c130_fuselage_cargo", "C-130 FUSELAGE CARGO (0A)", Vector((-7.6, -10.4, 6.2)), Vector((0.0, 0.0, 1.45)), Vector((-3.8, -2.5, 0.0))),
        ("c130_cockpit_nose", "C-130 COCKPIT NOSE (0B)", Vector((5.8, -7.8, 4.4)), Vector((0.0, 0.0, 1.45)), Vector((-4.2, -1.6, 0.0))),
        ("c130_wing_high_broken", "C-130 WING + NACELLE (0C)", Vector((6.2, -9.8, 4.6)), Vector((-0.2, 0.0, 0.95)), Vector((-4.8, -2.1, 0.0))),
        ("c130_turboprop_engine_debris", "C-130 TURBOPROP ENGINE (MID)", Vector((3.4, -4.9, 2.55)), Vector((0.25, 0.0, 0.85)), Vector((-2.4, -1.0, 0.0))),
    ]
    sheet1 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    tmp_f = PREVIEW_DIR / "_tmp.png"
    for idx, (k, title, cloc, ltgt, gloc) in enumerate(hero_views):
        o = heroes[k]
        o.hide_render = False
        gauge.location = gloc
        cam_o.location = cloc
        point_cam(cam_o, ltgt)
        scene.render.filepath = str(tmp_f)
        bpy.ops.render.render(write_still=True)
        tile = load_png_topdown(tmp_f)
        gx, gy = (idx % 2) * 960, (idx // 2) * 540
        sheet1[gy : gy + 540, gx : gx + 960] = tile
        tr, (dx, dy, dz) = stats[k]
        draw_text_rgba(sheet1, gx + 16, gy + 14, f"{title} | {tr} TRIS", (245, 225, 170, 255), scale=2)
        draw_text_rgba(sheet1, gx + 16, gy + 48, f"DIM: {dx:.2f}M X {dy:.2f}M X {dz:.2f}M | GAUGE=1.75M", (175, 215, 235, 255), scale=2)
        o.hide_render = True
    sheet1[:, 959:961] = (64, 70, 80, 255)
    sheet1[539:541, :] = (64, 70, 80, 255)
    p1 = PREVIEW_DIR / "c130_hero_asset_sheet.png"
    save_numpy_image_png(sheet1, p1, "sRGB")
    print(f"[PREVIEW] Saved {p1}")

    # ------------------------------------------------------------------
    # 2. c130_scatter_props_sheet.png (1x3 Grid, 1920x1080)
    # ------------------------------------------------------------------
    scene.render.resolution_x = 640
    scene.render.resolution_y = 1080
    scatter_views = [
        ("c130_prop_cargo_pallet", "PROP: CARGO PALLET", Vector((2.6, -4.5, 2.4)), Vector((-0.25, 0.0, 0.60)), Vector((-1.40, -0.50, 0.0))),
        ("c130_prop_parachute_pack", "PROP: PARACHUTE PACK", Vector((2.3, -4.2, 2.3)), Vector((-0.25, 0.0, 0.50)), Vector((-1.25, -0.45, 0.0))),
        ("c130_prop_wreck_debris", "PROP: WRECK DEBRIS", Vector((2.5, -4.5, 2.4)), Vector((-0.25, 0.0, 0.55)), Vector((-1.35, -0.50, 0.0))),
    ]
    sheet2 = np.zeros((1080, 1920, 4), dtype=np.uint8)
    for idx, (k, title, cloc, ltgt, gloc) in enumerate(scatter_views):
        o = scatters[k]
        o.hide_render = False
        gauge.location = gloc
        cam_o.location = cloc
        point_cam(cam_o, ltgt)
        scene.render.filepath = str(tmp_f)
        bpy.ops.render.render(write_still=True)
        tile = load_png_topdown(tmp_f)
        gx = idx * 640
        sheet2[:, gx : gx + 640] = tile
        tr, (dx, dy, dz) = stats[k]
        draw_text_rgba(sheet2, gx + 14, 20, f"{title} | {tr} TRIS", (245, 225, 170, 255), scale=2)
        draw_text_rgba(sheet2, gx + 14, 56, f"DIM: {dx:.2f} X {dy:.2f} X {dz:.2f}M", (175, 215, 235, 255), scale=2)
        o.hide_render = True
    sheet2[:, 639:641] = (64, 70, 80, 255)
    sheet2[:, 1279:1281] = (64, 70, 80, 255)
    p2 = PREVIEW_DIR / "c130_scatter_props_sheet.png"
    save_numpy_image_png(sheet2, p2, "sRGB")
    print(f"[PREVIEW] Saved {p2}")

    # ------------------------------------------------------------------
    # 3. c130_gamecam_horror_preview.png (1920x1080 Night Mode Horror Framing)
    # ------------------------------------------------------------------
    for o in st_col.objects:
        if o not in (cam_o, gauge):
            o.hide_render = True

    nw = bpy.data.worlds.new("NightWorld")
    scene.world = nw
    nbg = ensure_node_tree(nw).nodes.get("Background")
    if nbg:
        nbg.inputs["Color"].default_value = (0.015, 0.024, 0.050, 1.0)
        nbg.inputs["Strength"].default_value = 0.85

    ncol = make_collection("NightHorrorRig")
    moon_d = bpy.data.lights.new("Moon", type="SUN")
    moon_d.energy = 0.58
    moon_d.color = (0.34, 0.46, 0.80)
    moon_o = bpy.data.objects.new("Moon", moon_d)
    moon_o.rotation_euler = (math.radians(40.0), math.radians(-12.0), math.radians(32.0))
    link_to_collection(moon_o, ncol)

    bm_g = bmesh.new()
    bmesh.ops.create_cube(bm_g, size=1.0, matrix=Matrix.Translation((0.0, 2.0, -0.25)) @ Matrix.Diagonal((70.0, 70.0, 0.5, 1.0)))
    m_g = bpy.data.meshes.new("NGM")
    bm_g.to_mesh(m_g)
    bm_g.free()
    g_o = bpy.data.objects.new("NightGround", m_g)
    g_o.data.materials.append(make_flat_pbr_mat("Mat_NG", (0.042, 0.048, 0.056, 1.0), rough=0.94))
    link_to_collection(g_o, ncol)

    # Arrange towering C-130 crash site in realistic South -> North view!
    heroes["c130_fuselage_cargo"].hide_render = False
    heroes["c130_fuselage_cargo"].location = (0.0, -6.5, 0.0)
    heroes["c130_turboprop_engine_debris"].hide_render = False
    heroes["c130_turboprop_engine_debris"].location = (-0.4, 4.2, 0.0)
    heroes["c130_turboprop_engine_debris"].rotation_euler = (0.0, 0.0, math.radians(-28.0))
    heroes["c130_cockpit_nose"].hide_render = False
    heroes["c130_cockpit_nose"].location = (9.5, 5.5, 0.0)
    heroes["c130_cockpit_nose"].rotation_euler = (0.0, 0.0, math.radians(-18.0))
    heroes["c130_wing_high_broken"].hide_render = False
    heroes["c130_wing_high_broken"].location = (-10.2, 4.8, 0.0)
    heroes["c130_wing_high_broken"].rotation_euler = (0.0, 0.0, math.radians(162.0))

    scatters["c130_prop_cargo_pallet"].hide_render = False
    scatters["c130_prop_cargo_pallet"].location = (4.8, 1.2, 0.0)
    scatters["c130_prop_cargo_pallet"].rotation_euler = (0.0, 0.0, math.radians(24.0))
    scatters["c130_prop_parachute_pack"].hide_render = False
    scatters["c130_prop_parachute_pack"].location = (-4.6, 0.4, 0.0)
    scatters["c130_prop_wreck_debris"].hide_render = False
    scatters["c130_prop_wreck_debris"].location = (2.8, -1.6, 0.0)

    gauge.hide_render = False
    gauge.location = (0.0, -6.8, 0.0)

    # Lights:
    # 1) Red Cabin Emergency Light inside towering C-130 Cargo Fuselage
    cab_d = bpy.data.lights.new("CabinRedLight", type="POINT")
    cab_d.energy = 140.0
    cab_d.color = (1.0, 0.16, 0.14)
    cab_d.shadow_soft_size = 0.35
    cab_o = bpy.data.objects.new("CabinRedLight", cab_d)
    cab_o.location = (0.0, -5.0, 2.55)
    link_to_collection(cab_o, ncol)

    # 2) Warm Orange Campfire / Debris Fire at Center Turboprop Engine
    fire_d = bpy.data.lights.new("EngineFire", type="POINT")
    fire_d.energy = 320.0
    fire_d.color = (1.0, 0.44, 0.14)
    fire_d.shadow_soft_size = 0.45
    fire_o = bpy.data.objects.new("EngineFire", fire_d)
    fire_o.location = (0.2, 3.2, 1.35)
    link_to_collection(fire_o, ncol)

    # 3) Red Beacon inside C-130 Greenhouse Cockpit
    ck_d = bpy.data.lights.new("CockpitBeacon", type="POINT")
    ck_d.energy = 240.0
    ck_d.color = (1.0, 0.12, 0.12)
    ck_d.shadow_soft_size = 0.30
    ck_o = bpy.data.objects.new("CockpitBeacon", ck_d)
    ck_o.location = (9.6, 4.6, 1.95)
    link_to_collection(ck_o, ncol)

    # 4) Cold Blue Light near High Wing (West)
    wg_d = bpy.data.lights.new("WingColdLight", type="POINT")
    wg_d.energy = 130.0
    wg_d.color = (0.58, 0.76, 1.0)
    wg_d.shadow_soft_size = 0.55
    wg_o = bpy.data.objects.new("WingColdLight", wg_d)
    wg_o.location = (-8.5, 2.2, 2.15)
    link_to_collection(wg_o, ncol)

    # 5) Player Flashlight Cone forward from Cargo Bay toward Turboprop & Cockpit
    fl_d = bpy.data.lights.new("PlayerFlashlight", type="SPOT")
    fl_d.energy = 520.0
    fl_d.color = (1.0, 0.95, 0.86)
    fl_d.spot_size = math.radians(46.0)
    fl_d.spot_blend = 0.40
    fl_o = bpy.data.objects.new("PlayerFlashlight", fl_d)
    fl_o.location = (0.25, -6.4, 1.10)
    point_cam(fl_o, Vector((1.8, 3.8, 0.85)))
    link_to_collection(fl_o, ncol)

    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    cam_d.lens = 32.0
    cam_o.location = (0.0, -19.2, 7.6)
    point_cam(cam_o, Vector((0.0, 2.2, 1.1)))

    scene.render.filepath = str(tmp_f)
    bpy.ops.render.render(write_still=True)
    gc_arr = load_png_topdown(tmp_f)
    if tmp_f.exists():
        tmp_f.unlink()

    draw_text_rgba(gc_arr, 24, 20, "C-130 HERCULES CRASH SITE - NIGHT HORROR GAME-CAM PREVIEW", (245, 225, 170, 255), scale=2)
    draw_text_rgba(gc_arr, 24, 56, "CARGO BAY (ZINC+MAROON) / 4-BLADE TURBOPROP / GREENHOUSE COCKPIT & WING | GAUGE=1.75M", (175, 215, 235, 255), scale=2)
    p3 = PREVIEW_DIR / "c130_gamecam_horror_preview.png"
    save_numpy_image_png(gc_arr, p3, "sRGB")
    print(f"[PREVIEW] Saved {p3}")

    # Restore clean layout in .blend
    for o in all_objs.values():
        o.hide_render = False
        o.rotation_euler = (0.0, 0.0, 0.0)
    heroes["c130_fuselage_cargo"].location = (0.0, 0.0, 0.0)
    heroes["c130_turboprop_engine_debris"].location = (0.0, 9.5, 0.0)
    heroes["c130_cockpit_nose"].location = (12.0, 7.5, 0.0)
    heroes["c130_wing_high_broken"].location = (-12.5, 7.5, 0.0)
    scatters["c130_prop_cargo_pallet"].location = (6.0, -3.5, 0.0)
    scatters["c130_prop_parachute_pack"].location = (-6.0, -3.5, 0.0)
    scatters["c130_prop_wreck_debris"].location = (0.0, -9.0, 0.0)


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    PREVIEW_DIR.mkdir(parents=True, exist_ok=True)
    for gd in (SCRIPT_DIR / ".gdignore", PREVIEW_DIR / ".gdignore"):
        if not gd.exists():
            gd.write_text("", encoding="utf-8")

    clear_scene()
    eevee_id = get_eevee_engine_id()
    print(f"[BLENDER] Version: {bpy.app.version_string} | EEVEE Engine: {eevee_id}")

    tex = build_c130_textures()
    mats = {
        "c130_ext": make_pbr_mat("Mat_C130_ExtGhostGrey", tex["ext"], (0.94, 0.96, 0.97, 1.0), metallic=0.22, uv_scale=1.6, norm_str=1.05),
        "c130_int": make_pbr_mat("Mat_C130_IntZincChromate", tex["int"], (0.92, 0.94, 0.85, 1.0), metallic=0.28, uv_scale=1.8, norm_str=1.0),
        "c130_dark_steel": make_pbr_mat("Mat_C130_DarkSteel", tex["int"], (0.42, 0.44, 0.46, 1.0), metallic=0.40, uv_scale=2.0, norm_str=1.0),
        "c130_prop_blade": make_pbr_mat("Mat_C130_PropBlade", tex["ext"], (0.28, 0.29, 0.30, 1.0), metallic=0.35, uv_scale=1.2, norm_str=0.8),
        "c130_seat_red": make_flat_pbr_mat("Mat_C130_JumpSeatRed", (0.22, 0.045, 0.040, 1.0), rough=0.92, metallic=0.02),
        "c130_radome": make_flat_pbr_mat("Mat_C130_RadomeBlack", (0.026, 0.028, 0.032, 1.0), rough=0.86, metallic=0.05),
        "c130_glass": make_flat_pbr_mat("Mat_C130_ShatteredGlass", (0.14, 0.19, 0.21, 1.0), rough=0.14, metallic=0.08, alpha=0.60),
        "c130_dirt": make_flat_pbr_mat("Mat_C130_ImpactDirt", (0.045, 0.036, 0.026, 1.0), rough=0.96, metallic=0.0),
        "c130_prop_olive": make_pbr_mat("Mat_C130_PropOlive", tex["prop"], (0.94, 0.96, 0.90, 1.0), metallic=0.08, uv_scale=1.6, norm_str=0.95),
    }

    h_col = make_collection("C130_HeroWreck")
    s_col = make_collection("C130_ScatterProps")

    heroes = {
        "c130_fuselage_cargo": build_c130_fuselage_cargo(mats, h_col),
        "c130_cockpit_nose": build_c130_cockpit_nose(mats, h_col),
        "c130_wing_high_broken": build_c130_wing_broken(mats, h_col),
        "c130_turboprop_engine_debris": build_c130_engine_debris(mats, h_col),
    }
    scatters = {
        "c130_prop_cargo_pallet": build_prop_cargo_pallet(mats, s_col),
        "c130_prop_parachute_pack": build_prop_parachute_pack(mats, s_col),
        "c130_prop_wreck_debris": build_prop_wreck_debris(mats, s_col),
    }

    stats: dict[str, tuple[int, tuple[float, float, float]]] = {}
    print("\n=== C-130 GLB EXPORT SUMMARY ===")
    for name, obj in {**heroes, **scatters}.items():
        tr = count_tris(obj)
        dx, dy, dz = get_dims(obj)
        stats[name] = (tr, (dx, dy, dz))
        glb_path = OUT_DIR / f"{name}.glb"
        export_glb(obj, glb_path)
        print(f"  [GLB] {glb_path.name:34s} | {tr:5d} tris | Dim(X,Y,Z)=({dx:.2f}m x {dy:.2f}m x {dz:.2f}m)")

    render_all_previews(heroes, scatters, stats, eevee_id)

    blend_path = OUT_DIR / "area_0_c130_wreck.blend"
    bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
    print(f"[BLEND] Saved {blend_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
