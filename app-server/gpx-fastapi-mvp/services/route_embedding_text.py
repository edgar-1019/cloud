from typing import Dict


def _format_tags(route: Dict) -> str:
    tags = route.get("tags") or []

    if isinstance(tags, str):
        return tags

    return ", ".join(str(tag) for tag in tags if tag)


def build_route_embedding_text(route: Dict) -> str:
    """Build compact search text instead of embedding the raw GPX XML."""
    fields = [
        ("제목", route.get("title") or route.get("route_name")),
        ("지역", route.get("area")),
        ("거리", f"{route.get('distance_km')}km"),
        ("코스 형태", route.get("shape")),
        ("코스 타입", route.get("course_type")),
        ("난이도", route.get("estimated_difficulty")),
        ("상승 고도", f"{route.get('elevation_gain_m')}m"),
        ("설명", route.get("description")),
        ("태그", _format_tags(route)),
    ]

    return "\n".join(
        f"{label}: {value}"
        for label, value in fields
        if value not in (None, "")
    )
