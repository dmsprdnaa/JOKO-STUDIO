"""Generate crisp pixel-art Bicep Bridge sprites and Pixel Star Muzzle Flash for Player rig."""

from pathlib import Path
from PIL import Image

OUT_DIR = Path(__file__).resolve().parents[2] / "assets" / "sprites" / "player" / "parts"

# Skin palette matched directly from forearm_sheet.png top pixels
OUTLINE = (0x25, 0x1A, 0x18, 255)
SKIN_LIGHT = (0xF5, 0xC2, 0x8B, 255)
SKIN_MID = (0xEA, 0xB2, 0x7E, 255)
SKIN_SHADE = (0xDC, 0x8D, 0x66, 255)


def darken(rgba: tuple[int, int, int, int], factor: float = 0.78) -> tuple[int, int, int, int]:
    r, g, b, a = rgba
    return (int(round(r * factor)), int(round(g * factor)), int(round(b * factor)), a)


def make_bicep(path: Path, is_far: bool) -> None:
    # 7x16 strip: x=0 and x=6 are transparent margin? No, width=6 (x=0..5) -> 4 skin cols + 2 outline cols!
    # At scale.x=0.92: 6 * 0.92 = 5.52 px wide (matches Forearm top 6.5*0.84 = 5.46 px and tucks cleanly into 7 px sleeve!)
    # CRITICAL: Zero top/bottom horizontal outline pixels so it merges seamlessly into Sleeve (top) and Forearm (bottom).
    w, h = 6, 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    c_out = darken(OUTLINE, 0.85) if is_far else OUTLINE
    c_shd = darken(SKIN_SHADE, 0.76) if is_far else SKIN_SHADE
    c_mid = darken(SKIN_MID, 0.76) if is_far else SKIN_MID
    c_lit = darken(SKIN_LIGHT, 0.76) if is_far else SKIN_LIGHT

    for y in range(h):
        # Slight organic shading top-to-bottom under the sleeve shadow
        top_shade = c_shd if y < 2 else c_lit
        mid_tone = c_mid if y < 2 else c_lit
        row_colors = [c_out, c_shd, mid_tone, top_shade, c_shd, c_out]
        for x, col in enumerate(row_colors):
            img.putpixel((x, y), col)

    img.save(path)
    print(f"Saved {path.name} ({img.size})")


def make_muzzle_flash_star(path: Path) -> None:
    # Crisp 16x16 pixel-art 4/5-spike star muzzle flash (white hot center -> bright yellow -> orange-red spikes)
    w, h = 16, 16
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))

    CORE = (255, 255, 250, 255)
    GOLD = (255, 224, 96, 255)
    ORANGE = (255, 132, 34, 255)
    EMBER = (228, 72, 18, 255)

    # 16x16 pixel template (asymmetric 5-spike tactical muzzle star, sharper & ~45% smaller footprint)
    grid = [
        ".......O........",
        "......OGO.......",
        "..E...OGO...E...",
        "...O..GYG..O....",
        "....OGCYCGO.....",
        ".....GYCYG......",
        ".EOOGYCCCYGOO...",
        "OGGYCCCCCCCYGGOE",
        ".EOOGYCCCYGOO...",
        ".....GYCYG......",
        "....OGCYCGO.....",
        "...O..GYG..O....",
        "..E...OGO.......",
        "......OGO.......",
        ".......E........",
        "................",
    ]
    cmap = {".": (0, 0, 0, 0), "C": CORE, "Y": GOLD, "G": GOLD, "O": ORANGE, "E": EMBER}
    for y, line in enumerate(grid):
        for x, ch in enumerate(line):
            col = cmap[ch]
            if col[3] > 0:
                img.putpixel((x, y), col)

    img.save(path)
    print(f"Saved {path.name} ({img.size})")


if __name__ == "__main__":
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    make_bicep(OUT_DIR / "bicep_bridge.png", is_far=False)
    make_bicep(OUT_DIR / "bicep_bridge_far.png", is_far=True)
    make_muzzle_flash_star(OUT_DIR / "muzzle_flash_star.png")
