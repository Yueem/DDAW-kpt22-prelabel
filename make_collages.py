"""Arrange existing landmark overlays into lossless 2x2 PNG collages."""

import argparse
import csv
from pathlib import Path, PurePosixPath

from PIL import Image, ImageDraw, ImageFont


DIRECTIONS = {
    "min_screen_x": "Left target",
    "max_screen_x": "Right target",
    "min_screen_y": "Upper target",
    "max_screen_y": "Lower target",
}


def subject_name_is_valid(name):
    return bool(name and name.isascii() and name.replace("-", "").replace("_", "").isalnum())


def manifest_groups(source, manifest):
    subjects = {}
    seen = set()
    with manifest.open(encoding="utf-8-sig", newline="") as file:
        rows = csv.DictReader(file)
        if not {"image", "subject", "selection"}.issubset(rows.fieldnames or ()):
            raise ValueError("manifest requires image, subject and selection columns")
        for row in rows:
            subject, direction = row["subject"], row["selection"]
            if not subject_name_is_valid(subject):
                raise ValueError(f"invalid subject name: {subject!r}")
            if not row["image"]:
                raise ValueError(f"missing image for {subject}/{direction}")
            rel = PurePosixPath(row["image"]).with_suffix(".png")
            if rel.is_absolute() or ".." in rel.parts or "\\" in str(rel) or ":" in str(rel):
                raise ValueError(f"expected a relative image path: {rel}")
            path = (source / Path(*rel.parts)).resolve()
            if source not in path.parents or not path.is_file():
                raise ValueError(f"overlay not found inside input: {rel}")
            group = subjects.setdefault(subject, {})
            if direction not in DIRECTIONS or direction in group or path in seen:
                raise ValueError(f"invalid or duplicate selection: {subject}/{direction}")
            group[direction] = (path, f"{DIRECTIONS[direction]}  |  {rel.with_suffix('')}")
            seen.add(path)
    if len({subject.casefold() for subject in subjects}) != len(subjects):
        raise ValueError("subject names must be distinct without regard to case")
    groups = []
    for subject, group in sorted(subjects.items()):
        if group.keys() != DIRECTIONS.keys():
            raise ValueError(f"{subject} must have one overlay for each of the four directions")
        groups.append((f"{subject}_ir_overlay_2x2.png", [group[key] for key in DIRECTIONS]))
    return groups


def numbered_groups(source):
    tiles = [(p, p.relative_to(source).with_suffix("").as_posix())
             for p in sorted(source.rglob("*.png")) if p.is_file()]
    return [(f"overlay_2x2_{index // 4 + 1:03d}.png", tiles[index:index + 4])
            for index in range(0, len(tiles), 4)]


def save_collage(target, tiles):
    images = []
    for path, caption in tiles:
        with Image.open(path) as image:
            images.append((image.convert("RGB"), caption))

    margin, gap, heading = 18, 14, 40
    width = max(image.width for image, _ in images)
    height = max(image.height for image, _ in images)
    sheet = Image.new("RGB", (2 * width + gap + 2 * margin,
                             2 * (height + heading) + gap + 2 * margin), "#111820")
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("DejaVuSans.ttf", 21)
    except OSError:
        font = ImageFont.load_default(size=21)
    for index, (image, caption) in enumerate(images):
        x = margin + (index % 2) * (width + gap)
        y = margin + (index // 2) * (height + heading + gap)
        draw.rectangle((x, y, x + width - 1, y + heading - 1), fill="#253245")
        draw.text((x + 12, y + heading // 2), caption, fill="#f6f8fb", font=font, anchor="lm")
        sheet.paste(image, (x + (width - image.width) // 2, y + heading))
    with target.open("xb") as file:
        sheet.save(file, format="PNG")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", required=True, type=Path, help="directory of PNG overlays")
    parser.add_argument("--output", required=True, type=Path, help="new or empty directory")
    parser.add_argument("--manifest", type=Path,
                        help="optional CSV with image, subject and selection columns")
    args = parser.parse_args()
    source, target = args.input.resolve(), args.output.resolve()
    if not source.is_dir():
        parser.error("input must be a directory")
    if target == source or source in target.parents:
        parser.error("output must be outside the input tree")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        parser.error("output must be a new or empty directory")
    try:
        groups = manifest_groups(source, args.manifest) if args.manifest else numbered_groups(source)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    if not groups:
        parser.error("no PNG overlays found")
    target.mkdir(parents=True, exist_ok=True)
    for filename, tiles in groups:
        save_collage(target / filename, tiles)
    count = sum(len(tiles) for _, tiles in groups)
    print(f"Wrote {len(groups)} collages from {count} overlays: {target}")


if __name__ == "__main__":
    main()
