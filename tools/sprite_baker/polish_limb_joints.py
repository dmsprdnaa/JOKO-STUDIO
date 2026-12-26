"""Clean interior cuff/knee dark seam outlines and upgrade Bicep/ElbowCap/KneeCap parts."""

import math
from pathlib import Path
from PIL import Image

PARTS_DIR = Path(__file__).resolve().parents[2] / "assets" / "sprites" / "player" / "parts"

OUTLINE_SKIN = (0x25, 0x1A, 0x18, 255)
SKIN_LIGHT = (0xF5, 0xC2, 0x8B, 255)
SKIN_MID = (0xEA, 0xB2, 0x7E, 255)
SKIN_SHADE = (0xDC, 0x8D, 0x66, 255)

PANTS_CHARCOAL = (0x3A, 0x3C, 0x40, 255)
PANTS_CHARCOAL_FAR = (0x2C, 0x2E, 0x31, 255)


def darken(rgba: tuple[int, int, int, int], factor: float) -> tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (int(round(r * factor)), int(round(g * factor)), int(round(b * factor)), a)


def is_dark(rgba: tuple[int, int, int, int], thresh: int = 58) -> bool:
    return rgba[3] > 128 and max(rgba[:3]) < thresh


def clean_upper_arm(path: Path, is_far: bool) -> list[float]:
    im = Image.open(path).convert("RGBA")
    w = im.width // 5
    h = im.height
    sleeve_fill = (0x38, 0x3A, 0x44, 255) if is_far else (0x4A, 0x4D, 0x57, 255)
    angs = []
    for c in range(5):
        x0 = c * w
        # Clear stray cuff/skin notch below y=12 (keep clean sleeve ending flat at y=12)
        for y in range(13, h):
            for dx in range(w):
                im.putpixel((x0 + dx, y), (0, 0, 0, 0))
        # On bottom row y=12 (and y=11 interior), replace interior dark horizontal cuff border with sleeve color
        for y in [11, 12]:
            solid_xs = [dx for dx in range(w) if im.getpixel((x0 + dx, y))[3] > 128]
            if len(solid_xs) >= 3:
                for dx in solid_xs[1:-1]:
                    px = im.getpixel((x0 + dx, y))
                    if is_dark(px, 60) or (px[0] > 140 and px[0] > px[2] + 20):
                        im.putpixel((x0 + dx, y), sleeve_fill)
        # Remeasure rest angle from pivot (w//2, 4) to cuff center y=9..12
        pts = [(dx, y) for y in range(9, 13) for dx in range(w) if im.getpixel((x0 + dx, y))[3] > 128]
        mx = sum(p[0] for p in pts) / len(pts)
        my = sum(p[1] for p in pts) / len(pts)
        angs.append(round(math.degrees(math.atan2(4.0 - my, mx - (w // 2))), 2))
    im.save(path)
    print(f"Cleaned {path.name} -> rest_deg={angs}")
    return angs


def clean_forearm_top(path: Path, is_far: bool) -> None:
    im = Image.open(path).convert("RGBA")
    w = im.width // 5
    fill = darken(SKIN_LIGHT, 0.78) if is_far else SKIN_LIGHT
    for c in range(5):
        x0 = c * w
        for y in range(0, 4):
            solid_xs = [dx for dx in range(w) if im.getpixel((x0 + dx, y))[3] > 128]
            if len(solid_xs) >= 3:
                for dx in solid_xs[1:-1]:
                    if is_dark(im.getpixel((x0 + dx, y)), 62):
                        im.putpixel((x0 + dx, y), fill)
    im.save(path)
    print(f"Cleaned {path.name}")


def clean_leg_seams() -> None:
    for fname, fill in [("thigh_sheet.png", PANTS_CHARCOAL), ("thigh_far_sheet.png", PANTS_CHARCOAL_FAR)]:
        p = PARTS_DIR / fname
        im = Image.open(p).convert("RGBA")
        w = im.width // 5
        for c in range(5):
            x0 = c * w
            for y in range(im.height - 5, im.height):
                solid_xs = [dx for dx in range(w) if im.getpixel((x0 + dx, y))[3] > 128]
                if len(solid_xs) >= 3:
                    for dx in solid_xs[1:-1]:
                        if is_dark(im.getpixel((x0 + dx, y)), 48):
                            im.putpixel((x0 + dx, y), fill)
        im.save(p)
        print(f"Cleaned {fname}")

    for fname, fill in [("shin_boot_sheet.png", PANTS_CHARCOAL), ("shin_boot_far_sheet.png", PANTS_CHARCOAL_FAR)]:
        p = PARTS_DIR / fname
        im = Image.open(p).convert("RGBA")
        w = im.width // 5
        for c in range(5):
            x0 = c * w
            for y in range(0, 5):
                solid_xs = [dx for dx in range(w) if im.getpixel((x0 + dx, y))[3] > 128]
                if len(solid_xs) >= 3:
                    for dx in solid_xs[1:-1]:
                        if is_dark(im.getpixel((x0 + dx, y)), 48):
                            im.putpixel((x0 + dx, y), fill)
        im.save(p)
        print(f"Cleaned {fname}")


def make_bicep(path: Path, is_far: bool) -> None:
    # Wide 8x16 solid skin bridge: 6 px skin + 1 px left/right dark outline ONLY (0 top/bottom border)
    w, h = 8, 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c_out = darken(OUTLINE_SKIN, 0.85) if is_far else OUTLINE_SKIN
    c_shd = darken(SKIN_SHADE, 0.78) if is_far else SKIN_SHADE
    c_mid = darken(SKIN_MID, 0.78) if is_far else SKIN_MID
    c_lit = darken(SKIN_LIGHT, 0.78) if is_far else SKIN_LIGHT
    for y in range(h):
        top_s = c_shd if y < 2 else c_mid
        row = [c_out, c_shd, top_s, c_lit, c_lit, top_s, c_shd, c_out]
        for x, col in enumerate(row):
            img.putpixel((x, y), col)
    img.save(path)
    print(f"Saved {path.name} ({img.size})")


def make_round_cap(path: Path, size: int, main_col: tuple[int, int, int, int], edge_col: tuple[int, int, int, int]) -> None:
    # Outline-free rounded cap so elbow/knee bends never show dark seam notches
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    center = (size - 1) * 0.5
    rad = size * 0.5 - 0.15
    for y in range(size):
        for x in range(size):
            d = math.hypot(x - center, y - center)
            if d <= rad:
                img.putpixel((x, y), edge_col if d > rad - 1.1 else main_col)
    img.save(path)
    print(f"Saved {path.name} ({img.size})")


if __name__ == "__main__":
    near_deg = clean_upper_arm(PARTS_DIR / "upper_arm_sheet.png", is_far=False)
    far_deg = clean_upper_arm(PARTS_DIR / "upper_arm_far_sheet.png", is_far=True)
    clean_forearm_top(PARTS_DIR / "forearm_sheet.png", is_far=False)
    clean_forearm_top(PARTS_DIR / "forearm_far_sheet.png", is_far=True)
    clean_leg_seams()

    make_bicep(PARTS_DIR / "bicep_bridge.png", is_far=False)
    make_bicep(PARTS_DIR / "bicep_bridge_far.png", is_far=True)

    make_round_cap(PARTS_DIR / "elbow_cap.png", 6, SKIN_LIGHT, SKIN_SHADE)
    make_round_cap(PARTS_DIR / "elbow_cap_far.png", 6, darken(SKIN_LIGHT, 0.78), darken(SKIN_SHADE, 0.78))

    make_round_cap(PARTS_DIR / "knee_cap.png", 8, PANTS_CHARCOAL, PANTS_CHARCOAL)
    make_round_cap(PARTS_DIR / "knee_cap_far.png", 8, PANTS_CHARCOAL_FAR, PANTS_CHARCOAL_FAR)

    print("COPY_TO_PLAYER_GD:")
    print(f"const UPPER_ARM_REST_SCREEN_DEG: Array[float] = {near_deg}")
    print(f"const UPPER_ARM_FAR_REST_SCREEN_DEG: Array[float] = {far_deg}")
