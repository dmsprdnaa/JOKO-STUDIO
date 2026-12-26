#!/usr/bin/env python3
"""
Apply `PRESET_C_CRASH_GRIT` (Anatomy Locked) from `preview_player16_restyle.py`
onto `res://assets/sprites/player/parts_16dir/`.

Safety & Idempotency:
  - Copies original `parts_16dir/` contents to `_backup_parts_16dir_original/`
    ONLY if the backup folder does not already contain files.
  - Creates `.gdignore` inside `_backup_parts_16dir_original/`.
  - ALWAYS reads raw sprites read-only from `_backup_parts_16dir_original/` and
    writes processed PNGs strictly to `parts_16dir/` (never modifies `.import`,
    `.tscn`, `.gd`, `.json`, or any non-`parts_16dir` file).
"""

import shutil
import sys
from pathlib import Path
import numpy as np
from PIL import Image

TOOLS_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(TOOLS_DIR))
import preview_player16_restyle as pr  # noqa: E402

ROOT = TOOLS_DIR.parents[1]
PLAYER_SPRITES_DIR = ROOT / "assets" / "sprites" / "player"
PARTS_16_DIR = PLAYER_SPRITES_DIR / "parts_16dir"
BACKUP_DIR = PLAYER_SPRITES_DIR / "_backup_parts_16dir_original"


def ensure_idempotent_backup() -> bool:
    """
    Ensure `_backup_parts_16dir_original/` exists with `.gdignore` and a clean
    snapshot of the original `parts_16dir/` files. Never overwrites existing backup files.
    Returns True if a fresh backup was created, False if existing backup was preserved.
    """
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    gdignore = BACKUP_DIR / ".gdignore"
    if not gdignore.exists():
        gdignore.write_text("", encoding="utf-8")

    existing_pngs = sorted(BACKUP_DIR.rglob("*.png"))
    if existing_pngs:
        print(
            f"[BACKUP] Existing backup preserved ({len(existing_pngs)} PNG files in "
            f"{BACKUP_DIR}); reading read-only from backup."
        )
        return False

    copied = 0
    for src in sorted(PARTS_16_DIR.rglob("*")):
        if src.is_dir():
            continue
        rel = src.relative_to(PARTS_16_DIR)
        dst = BACKUP_DIR / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src, dst)
        copied += 1

    print(f"[BACKUP] Created fresh original backup ({copied} files) at {BACKUP_DIR}")
    return True


def make_far_sheet(near_im: Image.Image, dark_ratio: float) -> Image.Image:
    """
    Generate matching darkened `*_far_9_sheet.png` using the exact same linear RGB
    darkening multiplier measured between backup far vs near sheets, preserving
    crisp binary alpha and dark ink tones.
    """
    arr = np.array(near_im.convert("RGBA")).copy()
    op = arr[:, :, 3] >= 128
    arr[~op] = (0, 0, 0, 0)
    arr[op, 3] = 255
    if np.any(op):
        rgb = arr[op, :3].astype(np.float32)
        dark = np.clip(np.floor(rgb * dark_ratio + 1e-4), 0, 255).astype(np.uint8)
        arr[op, :3] = dark
    return Image.fromarray(arr, mode="RGBA")


def measure_far_ratio(near_path: Path, far_path: Path, fallback: float = 0.74) -> float:
    if not (near_path.exists() and far_path.exists()):
        return fallback
    a = np.array(Image.open(near_path).convert("RGBA"))
    b = np.array(Image.open(far_path).convert("RGBA"))
    op = (a[:, :, 3] >= 128) & (b[:, :, 3] >= 128) & (a[:, :, 0] > 32)
    if not np.any(op):
        return fallback
    return float(np.mean(b[op, :3]) / max(1.0, float(np.mean(a[op, :3]))))


def apply_restyle() -> int:
    ensure_idempotent_backup()

    backup_pngs = sorted(BACKUP_DIR.rglob("*.png"))
    if not backup_pngs:
        print("[ERROR] No PNG files found in backup directory!", file=sys.stderr)
        return 1

    # 1. Load all 10 primary sheets strictly read-only from BACKUP_DIR and run Preset C (SPINEBRUTE_MATCH)
    styled_sheets: dict[str, Image.Image] = {}
    for part in pr.PART_NAMES:
        src_path = BACKUP_DIR / f"{part}_9_sheet.png"
        if not src_path.exists():
            print(f"[ERROR] Missing expected part sheet in backup: {src_path}", file=sys.stderr)
            return 1
        raw_im = Image.open(src_path).convert("RGBA")
        styled_sheets[part] = pr.restyle_player_sheet(raw_im, part, "SPINEBRUTE_MATCH")

    # 2. Exact 28-color comic quantization + ink lock matching preview_player16_restyle.py
    styled_sheets = pr.quantize_preset_sheets(styled_sheets, max_colors=28)

    # 3. Apply final Anatomy-Locked PRESET_C_CRASH_GRIT layers
    crash_sheets = pr.apply_crash_grit_to_sheets(styled_sheets)

    # Map every PNG file in BACKUP_DIR to its final processed image
    output_map: dict[Path, Image.Image] = {}
    for rel_png in backup_pngs:
        rel = rel_png.relative_to(BACKUP_DIR)
        name = rel_png.name

        if name == "thigh_9_sheet.png":
            output_map[rel] = crash_sheets["thigh_torn"]
        elif name == "thigh_far_9_sheet.png":
            ratio = measure_far_ratio(BACKUP_DIR / "thigh_9_sheet.png", rel_png, 0.747)
            output_map[rel] = make_far_sheet(crash_sheets["thigh_torn"], ratio)
        elif name.endswith("_far_9_sheet.png"):
            base_part = name[: -len("_far_9_sheet.png")]
            base_sheet = crash_sheets.get(f"{base_part}_clean", crash_sheets.get(base_part))
            if base_sheet is None:
                print(f"[ERROR] No base sheet mapped for {rel}", file=sys.stderr)
                return 1
            ratio = measure_far_ratio(BACKUP_DIR / f"{base_part}_9_sheet.png", rel_png, 0.74)
            output_map[rel] = make_far_sheet(base_sheet, ratio)
        elif name.endswith("_9_sheet.png"):
            base_part = name[: -len("_9_sheet.png")]
            if base_part not in crash_sheets:
                print(f"[ERROR] Unexpected sheet {rel} not in crash_sheets", file=sys.stderr)
                return 1
            output_map[rel] = crash_sheets[base_part]
        else:
            # Generic fallback for any auxiliary PNG in parts_16dir
            raw_im = Image.open(rel_png).convert("RGBA")
            output_map[rel] = pr.restyle_player_sheet(raw_im, rel_png.stem, "SPINEBRUTE_MATCH")

    # 4. Write all processed PNGs pixel-exact to PARTS_16_DIR and verify dimensions/alpha
    processed = 0
    failed = 0
    dim_mismatches = 0

    for rel, out_im in sorted(output_map.items()):
        src_path = BACKUP_DIR / rel
        dst_path = PARTS_16_DIR / rel
        try:
            with Image.open(src_path) as orig_im:
                orig_size = orig_im.size
            if out_im.size != orig_size:
                print(f"[FAIL] Dimension mismatch for {rel}: orig={orig_size}, out={out_im.size}", file=sys.stderr)
                dim_mismatches += 1
                failed += 1
                continue
            dst_path.parent.mkdir(parents=True, exist_ok=True)
            out_im.save(dst_path, format="PNG")
            # Re-open written file to verify integrity & exact WxH
            with Image.open(dst_path) as check_im:
                if check_im.size != orig_size or check_im.mode != "RGBA":
                    print(f"[FAIL] Verification mismatch on {dst_path}: {check_im.size} {check_im.mode}", file=sys.stderr)
                    failed += 1
                    continue
            processed += 1
            print(f"  [OK] {rel.as_posix():30s} {orig_size[0]}x{orig_size[1]} RGBA")
        except Exception as exc:
            print(f"[FAIL] {rel}: {exc}", file=sys.stderr)
            failed += 1

    print("\n=== APPLY SUMMARY ===")
    print(f"Backup dir       : {BACKUP_DIR} (.gdignore exists={ (BACKUP_DIR / '.gdignore').exists() })")
    print(f"Backup PNG count : {len(backup_pngs)}")
    print(f"Processed OK     : {processed}")
    print(f"Failed           : {failed}")
    print(f"Dim mismatches   : {dim_mismatches}")

    return 0 if (failed == 0 and dim_mismatches == 0 and processed == len(backup_pngs)) else 1


if __name__ == "__main__":
    raise SystemExit(apply_restyle())
