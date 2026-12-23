"""Create geometry-preserving, simulated IR-tone images for model evaluation."""

import argparse
import math
from pathlib import Path

from PIL import Image


IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tif", ".tiff"}
DEFAULT_GAMMA = 0.9
DEFAULT_CONTRAST = 1.10


def tone_table(gamma, contrast):
    table = []
    for value in range(256):
        level = (value / 255) ** gamma
        adjusted = (level - 0.5) * contrast + 0.5
        table.append(round(255 * min(1.0, max(0.0, adjusted))))
    return table


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, help="source image directory (recursive)")
    parser.add_argument("output", type=Path, help="new or empty output directory")
    parser.add_argument("--gamma", type=float, default=DEFAULT_GAMMA, help="less than 1 lifts midtones")
    parser.add_argument("--contrast", type=float, default=DEFAULT_CONTRAST, help="gain around midgray")
    args = parser.parse_args()
    source, target = args.input.resolve(), args.output.resolve()
    if not source.is_dir():
        parser.error("input must be a directory")
    if target == source or source in target.parents:
        parser.error("output must be outside the input tree")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        parser.error("output must be a new or empty directory")
    if any(not math.isfinite(v) or v <= 0 for v in (args.gamma, args.contrast)):
        parser.error("gamma and contrast must be finite and positive")

    images = sorted(p for p in source.rglob("*") if p.is_file()
                    and p.suffix.lower() in IMAGE_SUFFIXES)
    destinations = [p.relative_to(source).with_suffix(".png") for p in images]
    if not images:
        parser.error("no supported images found")
    if len({p.as_posix().casefold() for p in destinations}) != len(images):
        parser.error("input images sharing a relative filename stem would collide")

    table = tone_table(args.gamma, args.contrast)
    for src, relative in zip(images, destinations):
        dst = target / relative
        dst.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src) as image:
            # Preserve the stored pixel axes used by prelabel_kpt22.py.
            gray = image.convert("RGB").convert("L").point(table)
            gray.save(dst)
    print(f"Converted {len(images)} images to simulated IR tone: {target}")


if __name__ == "__main__":
    main()
