"""Export JPEG images, ADDW/DDAW YOLO Pose labels, and review overlays."""

import argparse
import math
import sys
from pathlib import Path

import mediapipe as mp
import numpy as np
from PIL import Image, ImageDraw, ImageFont

from prepare_ir_tone import DEFAULT_CONTRAST, DEFAULT_GAMMA, IMAGE_SUFFIXES, tone_table


# Slot names and order follow aeC_Gaze.cpp. Left/right below mean image side
# on a frontal, non-mirrored image. Hold this mapping fixed over head turns.
# KPT11–14 follow the central outer lip reference marks. KPT15–16 sit
# beside the mouth corners. Ear slots use the adjacent face outline.
ADDW_DDAW_TO_MESH = (
    159, 145, 33, 133, 468,       # 0–4: image-left eye
    386, 374, 362, 263, 473,      # 5–9: image-right eye
    4, 37, 267,                   # 10–12: nose, image-left/right upper outer lip
    84, 314, 146, 375,            # 13–16: central lower pair, lateral lower pair
    152,                         # 17: chin
    127, 132, 356, 361,           # 18–21: image-left upper/lower, image-right upper/lower
)
EYES = ((0, 1, 2, 3, 4), (5, 6, 7, 8, 9))
PUPILS = (4, 9)
DEFAULT_MODEL = Path(__file__).resolve().parent / "models" / "face_landmarker.task"


def image_point(landmark):
    x, y = float(landmark.x), float(landmark.y)
    if 0 <= x <= 1 and 0 <= y <= 1:
        return x, y
    return None


def pixel(point, size):
    return point[0] * size[0], point[1] * size[1]


def select_points(mesh, size):
    points = [image_point(mesh[index]) for index in ADDW_DDAW_TO_MESH]
    for upper, lower, corner_a, corner_b, pupil in EYES:
        indices = upper, lower, corner_a, corner_b
        if any(points[i] is None for i in indices):
            points[pupil] = None
            continue
        top, bottom, a, b = (pixel(points[i], size) for i in indices)
        width = math.dist(a, b)
        if width < 4:
            points[pupil] = None
            continue
        ux, uy = (b[0] - a[0]) / width, (b[1] - a[1]) / width
        opening = abs((bottom[1] - top[1]) * ux - (bottom[0] - top[0]) * uy)
        if opening < 0.10 * width:
            points[pupil] = None
    return points


def face_box(mesh):
    # Use the facial surface for a tight, approximate face box.
    valid = [point for landmark in mesh[:468] if (point := image_point(landmark))]
    if not valid:
        return None
    xs, ys = zip(*valid)
    left, right, top, bottom = min(xs), max(xs), min(ys), max(ys)
    if right <= left or bottom <= top:
        return None
    return (left + right) / 2, (top + bottom) / 2, right - left, bottom - top


def pose_row(box, points):
    kpts = [
        "0 0 0" if p is None else f"{p[0]:.8f} {p[1]:.8f} 2"
        for p in points
    ]
    return " ".join(["0", *(f"{value:.8f}" for value in box), *kpts])


def load_font(size):
    try:
        return ImageFont.truetype("DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def draw_points(draw, positions, font, bounds):
    used = []
    # Give pupil labels first choice of space in the eye region.
    order = sorted(positions, key=lambda i: (i not in PUPILS, i))
    for index in order:
        x, y = positions[index]
        color = "#ff59d5" if index in PUPILS else "#56f4ff"
        radius = 4 if index in PUPILS else 2.5
        draw.ellipse((x - radius, y - radius, x + radius, y + radius),
                     fill=color, outline="black")
        label = str(index)
        for dx, dy in ((7, -16), (7, 4), (-22, -16), (-22, 4),
                       (-8, -30), (-8, 14), (18, -8), (-31, -8)):
            pos = x + dx, y + dy
            bounds_text = draw.textbbox(pos, label, font=font, stroke_width=1)
            left, top, right, bottom = bounds_text
            if not (left >= 0 and top >= 0 and right < bounds[0] and bottom < bounds[1]):
                continue
            if any(left < r and right > l and top < b and bottom > t
                   for l, t, r, b in used):
                continue
            break
        else:
            pos = (min(max(x + 6, 1), bounds[0] - 22),
                   min(max(y + 3, 1), bounds[1] - 18))
            bounds_text = draw.textbbox(pos, label, font=font, stroke_width=1)
        used.append(bounds_text)
        draw.text(pos, label, fill=color, font=font, stroke_width=2, stroke_fill="black")


def eye_center(a, b, top, bottom):
    # Solve a + t * (b - a) = top + u * (bottom - top) in image pixels.
    hx, hy = b[0] - a[0], b[1] - a[1]
    vx, vy = bottom[0] - top[0], bottom[1] - top[1]
    det = hx * vy - hy * vx
    if abs(det) <= 1e-6 * math.hypot(hx, hy) * math.hypot(vx, vy):
        return None

    dx, dy = top[0] - a[0], top[1] - a[1]
    t = (dx * vy - dy * vx) / det
    u = (dx * hy - dy * hx) / det
    if not (0 <= t <= 1 and 0 <= u <= 1):
        return None
    return a[0] + t * hx, a[1] + t * hy


def eye_panel(image, points, group, width):
    panel = Image.new("RGB", (width, 164), "#18212b")
    draw = ImageDraw.Draw(panel)
    upper, lower, corner_a, corner_b, pupil = group
    draw.text((8, 5), f"KPT{pupil} | magenta: iris   green: eye-line intersection",
              fill="white", font=load_font(13))
    valid = {i: pixel(points[i], image.size) for i in group if points[i] is not None}
    if not all(i in valid for i in (upper, lower, corner_a, corner_b)):
        draw.text((8, 145), "Eye center unavailable: missing landmarks",
                  fill="white", font=load_font(12))
        return panel
    a, b = valid[corner_a], valid[corner_b]
    center = eye_center(a, b, valid[upper], valid[lower])
    crop_x, crop_y = center if center is not None else ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    eye_width = math.dist(a, b)
    span = max(eye_width, 8)
    crop_box = (math.floor(crop_x - 0.92 * span), math.floor(crop_y - 0.58 * span),
                math.ceil(crop_x + 0.92 * span), math.ceil(crop_y + 0.58 * span))
    crop = image.crop(crop_box)
    scale = min((width - 16) / crop.width, 116 / crop.height)
    size = max(1, round(crop.width * scale)), max(1, round(crop.height * scale))
    origin = (width - size[0]) // 2, 23
    panel.paste(crop.resize(size, Image.Resampling.BICUBIC), origin)

    def in_panel(x, y):
        return (origin[0] + (x - crop_box[0]) * size[0] / crop.width,
                origin[1] + (y - crop_box[1]) * size[1] / crop.height)

    if center is not None:
        cx, cy = in_panel(*center)
        draw.line((cx - 7, cy, cx + 7, cy), fill="#7dff78", width=2)
        draw.line((cx, cy - 7, cx, cy + 7), fill="#7dff78", width=2)
    draw_points(draw, {i: in_panel(*p) for i, p in valid.items()}, load_font(12), panel.size)
    if center is None:
        caption = "Eye center unavailable: no segment intersection"
    elif pupil in valid:
        px, py = valid[pupil]
        ux, uy = (b[0] - a[0]) / eye_width, (b[1] - a[1]) / eye_width
        dx, dy = px - center[0], py - center[1]
        along = (dx * ux + dy * uy) / eye_width
        across = (-dx * uy + dy * ux) / eye_width
        caption = f"Offset / eye width   X {along:+.3f}   Y {across:+.3f}"
    else:
        caption = "Pupil unavailable (v=0)"
    draw.text((8, 145), caption, fill="white", font=load_font(12))
    return panel


def overlay(image, faces):
    preview = image.copy()
    preview.thumbnail((1200, 850), Image.Resampling.LANCZOS)
    width = max(720, preview.width)
    output = Image.new("RGB", (width, preview.height + 24 + 164 * len(faces)), "#18212b")
    offset_x = (width - preview.width) // 2
    output.paste(preview, (offset_x, 0))
    draw = ImageDraw.Draw(output)
    font = load_font(13)
    for i, (box, points) in enumerate(faces):
        cx, cy, w, h = box
        x0, y0 = pixel((cx - w / 2, cy - h / 2), preview.size)
        x1, y1 = pixel((cx + w / 2, cy + h / 2), preview.size)
        draw.rectangle((x0 + offset_x, y0, x1 + offset_x, y1), outline="#f3d87b")
        positions = {}
        for index, point in enumerate(points):
            if point is not None:
                x, y = pixel(point, preview.size)
                positions[index] = x + offset_x, y
        draw_points(draw, positions, font, (width, preview.height))
        panel_y = preview.height + 24 + i * 164
        for j, eye in enumerate(EYES):
            output.paste(eye_panel(image, points, eye, width // 2), (j * (width // 2), panel_y))
    caption = "KPT 18-21: face outline near ears" if faces else "No face detected | review this image"
    draw.text((8, preview.height + 4), caption, font=font, fill="white")
    return output


def main():
    parser = argparse.ArgumentParser(
        description=__doc__,
        usage="%(prog)s --input INPUT --output OUTPUT [--ir] [options]",
    )
    parser.add_argument("legacy_input", type=Path, nargs="?", help=argparse.SUPPRESS)
    parser.add_argument("legacy_output", type=Path, nargs="?", help=argparse.SUPPRESS)
    parser.add_argument("--input", type=Path, help="single image or directory (recursive)")
    parser.add_argument("--output", type=Path, help="new or empty output directory")
    parser.add_argument("--ir", action="store_true",
                        help="apply simulated IR grayscale before JPEG export and detection")
    parser.add_argument("--model", type=Path, default=DEFAULT_MODEL)
    parser.add_argument("--max-faces", type=int, default=1)
    parser.add_argument("--limit", type=int, help="only process the first N paths")
    args = parser.parse_args()
    if args.legacy_input is not None or args.legacy_output is not None:
        if args.input is not None or args.output is not None:
            parser.error("use --input and --output together or use the legacy positional pair")
        args.input, args.output = args.legacy_input, args.legacy_output
    if args.input is None or args.output is None:
        parser.error("--input and --output are required")

    source, target = args.input.resolve(), args.output.resolve()
    if not source.exists() or not args.model.is_file():
        parser.error("input and Face Landmarker .task file must exist")
    if args.max_faces < 1 or (args.limit is not None and args.limit < 1):
        parser.error("--max-faces and --limit must be positive")
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        parser.error("output must be a new or empty directory")
    if source.is_dir() and (target == source or source in target.parents):
        parser.error("output must be outside the input image tree")

    root = source if source.is_dir() else source.parent
    candidates = source.rglob("*") if source.is_dir() else [source]
    paths = sorted(p for p in candidates if p.is_file() and p.suffix.lower() in IMAGE_SUFFIXES)
    paths = paths[:args.limit]
    if not paths:
        parser.error("no supported images found")
    relative_images = [p.relative_to(root).with_suffix(".jpg") for p in paths]
    if len({p.as_posix().casefold() for p in relative_images}) != len(paths):
        parser.error("input images sharing a relative filename stem would overwrite outputs")

    vision = mp.tasks.vision
    options = vision.FaceLandmarkerOptions(
        base_options=mp.tasks.BaseOptions(model_asset_path=str(args.model.resolve())),
        running_mode=vision.RunningMode.IMAGE,
        num_faces=args.max_faces,
    )
    ir_table = tone_table(DEFAULT_GAMMA, DEFAULT_CONTRAST) if args.ir else None
    misses = errors = labelled = exported = 0
    with vision.FaceLandmarker.create_from_options(options) as detector:
        for path, image_rel in zip(paths, relative_images):
            try:
                with Image.open(path) as original:
                    # Use stored pixel orientation so coordinates match the training image.
                    image = original.convert("RGB")
            except OSError as exc:
                errors += 1
                print(f"Cannot read {path}: {exc}", file=sys.stderr)
                continue

            if ir_table is not None:
                image = image.convert("L").point(ir_table)
            exported_image = target / "images" / image_rel
            exported_image.parent.mkdir(parents=True, exist_ok=True)
            image.save(exported_image, quality=95, subsampling=0)
            # Detect on the same JPEG pixels that will be used with the labels.
            with Image.open(exported_image) as jpeg:
                image = jpeg.convert("RGB")

            frame = mp.Image(image_format=mp.ImageFormat.SRGB, data=np.asarray(image))
            result = detector.detect(frame)
            faces = []
            for mesh in result.face_landmarks:
                box = face_box(mesh)
                if box is not None and len(mesh) >= 478:
                    faces.append((box, select_points(mesh, image.size)))
            preview = target / "overlays" / image_rel.with_suffix(".png")
            preview.parent.mkdir(parents=True, exist_ok=True)
            overlay(image, faces).save(preview)
            label = target / "labels" / image_rel.with_suffix(".txt")
            label.parent.mkdir(parents=True, exist_ok=True)
            label.write_text("".join(pose_row(*face) + "\n" for face in faces), encoding="utf-8")
            exported += 1
            if faces:
                labelled += 1
            else:
                misses += 1
                print(f"No face: {path}", file=sys.stderr)
    print(f"Images: {len(paths)} | exported: {exported} | with face: {labelled} "
          f"| no face: {misses} | unreadable: {errors}")
    return 0 if labelled and not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
