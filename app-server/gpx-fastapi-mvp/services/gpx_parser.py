from pathlib import Path
from typing import List, Optional, Tuple

import gpxpy


def estimate_difficulty(
    distance_km: float,
    elevation_gain_m: float,
) -> str:
    if distance_km <= 5 and elevation_gain_m <= 100:
        return "easy"

    if distance_km <= 10 and elevation_gain_m <= 300:
        return "normal"

    return "hard"


def decode_gpx_bytes(file_bytes: bytes) -> str:
    if not file_bytes:
        raise ValueError("Empty GPX file")

    try:
        return file_bytes.decode("utf-8")

    except UnicodeDecodeError:
        try:
            return file_bytes.decode("utf-8-sig")

        except UnicodeDecodeError as exc:
            raise ValueError(
                "Invalid GPX encoding"
            ) from exc


def parse_gpx_text(file_bytes: bytes):
    text = decode_gpx_bytes(file_bytes)

    try:
        return gpxpy.parse(text)

    except Exception as exc:
        raise ValueError(
            "Failed to parse GPX file"
        ) from exc


def extract_route_points(
    gpx
) -> Tuple[List, Optional[str]]:
    points = []
    route_name = None

    for track in gpx.tracks:
        if not route_name and track.name:
            route_name = track.name

        for segment in track.segments:
            points.extend(segment.points)

    if not points:
        for route in gpx.routes:
            if not route_name and route.name:
                route_name = route.name

            points.extend(route.points)

    if not route_name and gpx.name:
        route_name = gpx.name

    return points, route_name


def parse_gpx_metadata(
    file_name: str,
    file_bytes: bytes,
) -> dict:
    gpx = parse_gpx_text(file_bytes)

    points, route_name = extract_route_points(gpx)

    if not points:
        raise ValueError(
            "No route points found in GPX file"
        )

    start_point = points[0]
    end_point = points[-1]

    distance_m = 0.0
    elevation_gain_m = 0.0

    for current, nxt in zip(points, points[1:]):
        segment_distance = (
            current.distance_3d(nxt)
            or current.distance_2d(nxt)
            or 0.0
        )

        distance_m += segment_distance

        if (
            current.elevation is not None
            and nxt.elevation is not None
        ):
            elevation_diff = (
                nxt.elevation - current.elevation
            )

            if elevation_diff > 0:
                elevation_gain_m += elevation_diff

    timed_points = [
        point.time
        for point in points
        if point.time is not None
    ]

    duration_minutes = None

    if timed_points:
        start_time = min(timed_points)
        end_time = max(timed_points)

        duration_minutes = round(
            (
                end_time - start_time
            ).total_seconds() / 60,
            2,
        )

    distance_km = round(distance_m / 1000, 2)

    elevation_gain_m = round(
        elevation_gain_m,
        2,
    )

    return {
        "file_name": file_name,
        "route_name": route_name
        or Path(file_name).name,
        "distance_km": distance_km,
        "start_lat": round(
            start_point.latitude,
            6,
        ),
        "start_lon": round(
            start_point.longitude,
            6,
        ),
        "end_lat": round(
            end_point.latitude,
            6,
        ),
        "end_lon": round(
            end_point.longitude,
            6,
        ),
        "elevation_gain_m": elevation_gain_m,
        "duration_minutes": duration_minutes,
        "estimated_difficulty": estimate_difficulty(
            distance_km,
            elevation_gain_m,
        ),
    }


def extract_coordinates_from_gpx_bytes(
    file_bytes: bytes,
) -> List[dict]:
    gpx = parse_gpx_text(file_bytes)
    points, _ = extract_route_points(gpx)

    return [
        {
            "lat": round(point.latitude, 6),
            "lng": round(point.longitude, 6),
        }
        for point in points
    ]


def extract_coordinates_from_gpx_file(
    file_path: str,
) -> List[dict]:
    path = Path(file_path)

    if not path.exists():
        return []

    return extract_coordinates_from_gpx_bytes(
        path.read_bytes()
    )
