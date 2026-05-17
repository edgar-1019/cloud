import os
import uuid
from pathlib import Path
from typing import Tuple

import numpy as np
from PIL import Image, ImageDraw

from services.gpx_parser import (
    extract_route_points,
    parse_gpx_text,
)

RENDERED_IMAGE_DIR = Path(
    os.getenv(
        "RENDERED_IMAGE_DIR",
        "uploads/rendered_routes",
    )
)


def normalize_points_for_image(
    points,
    image_size: int,
    padding: int,
):
    xs = np.array(
        [point.longitude for point in points],
        dtype=np.float64,
    )

    ys = np.array(
        [point.latitude for point in points],
        dtype=np.float64,
    )

    min_x, max_x = xs.min(), xs.max()
    min_y, max_y = ys.min(), ys.max()

    width = max_x - min_x
    height = max_y - min_y

    if width == 0:
        width = 1e-9

    if height == 0:
        height = 1e-9

    drawable_size = image_size - padding * 2

    scale = min(
        drawable_size / width,
        drawable_size / height,
    )

    route_width = width * scale
    route_height = height * scale

    offset_x = (
        image_size - route_width
    ) / 2

    offset_y = (
        image_size - route_height
    ) / 2

    normalized = []

    for x, y in zip(xs, ys):
        px = offset_x + (
            (x - min_x) * scale
        )

        py = offset_y + (
            (max_y - y) * scale
        )

        normalized.append(
            (float(px), float(py))
        )

    return normalized


def render_gpx_to_image(
    file_name: str,
    file_bytes: bytes,
    image_size: int = 512,
    padding: int = 32,
) -> Tuple[str, str, str]:
    gpx = parse_gpx_text(file_bytes)

    points, _ = extract_route_points(gpx)

    if not points:
        raise ValueError(
            "No route points found in GPX file"
        )

    RENDERED_IMAGE_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    image_file_name = f"{uuid.uuid4()}.png"

    image_path = (
        RENDERED_IMAGE_DIR / image_file_name
    )

    image = Image.new(
        "RGB",
        (image_size, image_size),
        "white",
    )

    draw = ImageDraw.Draw(image)

    normalized_points = normalize_points_for_image(
        points,
        image_size,
        padding,
    )

    if len(normalized_points) == 1:
        x, y = normalized_points[0]

        draw.ellipse(
            (
                x - 3,
                y - 3,
                x + 3,
                y + 3,
            ),
            fill="black",
        )

    else:
        draw.line(
            normalized_points,
            fill="black",
            width=5,
            joint="curve",
        )

    image.save(image_path)

    image_url = (
        f"/uploads/rendered_routes/"
        f"{image_file_name}"
    )

    return (
        image_file_name,
        str(image_path),
        image_url,
    )