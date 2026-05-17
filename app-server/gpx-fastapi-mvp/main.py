import io
import json
import logging
import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional, Tuple
from urllib.parse import unquote

from dotenv import load_dotenv

import httpx

from fastapi import (
    BackgroundTasks,
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
)

from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import db

from services.gpx_parser import (
    extract_coordinates_from_gpx_bytes,
    extract_coordinates_from_gpx_file,
    parse_gpx_metadata,
)

from services.route_renderer import (
    render_gpx_to_image,
)

load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(
    title="GPX Upload API",
    description=(
        "Upload GPX files, extract route metadata, "
        "store routes, and request embedding from the RAG server."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)

UPLOAD_DIR = Path(
    os.getenv(
        "UPLOAD_DIR",
        "uploads/gpx",
    )
)

RAG_SERVER_BASE_URL = os.getenv(
    "RAG_SERVER_BASE_URL",
    "http://127.0.0.1:8002",
)

RAG_REQUEST_TIMEOUT_SECONDS = float(
    os.getenv(
        "RAG_REQUEST_TIMEOUT_SECONDS",
        "3",
    )
)

LLM_SERVER_BASE_URL = os.getenv(
    "LLM_SERVER_BASE_URL",
    "http://127.0.0.1:11434",
)

LLM_MODEL = os.getenv(
    "LLM_MODEL",
    "qwen2.5:3b",
)

LLM_REQUEST_TIMEOUT_SECONDS = float(
    os.getenv(
        "LLM_REQUEST_TIMEOUT_SECONDS",
        "30",
    )
)

app.mount(
    "/uploads",
    StaticFiles(directory="uploads"),
    name="uploads",
)


class RecommendRoutesRequest(BaseModel):
    message: str = Field(..., min_length=1)
    top_k: int = Field(default=5, ge=1, le=20)


def parse_tags(
    tags: Optional[str],
) -> List[str]:
    if not tags:
        return []

    return [
        tag.strip()
        for tag in tags.split(",")
        if tag.strip()
    ]


def store_gpx_file(
    file_name: str,
    file_bytes: io.BytesIO,
) -> Tuple[str, str]:
    UPLOAD_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    stored_file_name = f"{uuid.uuid4()}.gpx"

    stored_path = (
        UPLOAD_DIR / stored_file_name
    )

    with stored_path.open("wb") as buffer:
        shutil.copyfileobj(
            file_bytes,
            buffer,
        )

    return (
        stored_file_name,
        str(stored_path),
    )


def build_route_payload(
    file_name: str,
    metadata: dict,
    stored_file_name: str,
    gpx_file_path: str,
    rendered_image_file_name: str,
    rendered_image_path: str,
    rendered_image_url: str,
    title: Optional[str],
    area: Optional[str],
    shape: Optional[str],
    course_type: Optional[str],
    tags: Optional[str],
    description: Optional[str],
    source_url: Optional[str],
) -> dict:
    return {
        "file_name": file_name,
        "stored_file_name": stored_file_name,
        "gpx_file_path": gpx_file_path,

        "rendered_image_file_name":
            rendered_image_file_name,

        "rendered_image_path":
            rendered_image_path,

        "rendered_image_url":
            rendered_image_url,

        "route_name":
            metadata["route_name"],

        "title": title,
        "area": area,
        "shape": shape,
        "course_type": course_type,

        "tags":
            parse_tags(tags),

        "description":
            description,

        "source_url":
            source_url,

        "distance_km":
            metadata["distance_km"],

        "start_lat":
            metadata["start_lat"],

        "start_lon":
            metadata["start_lon"],

        "end_lat":
            metadata["end_lat"],

        "end_lon":
            metadata["end_lon"],

        "elevation_gain_m":
            metadata["elevation_gain_m"],

        "duration_minutes":
            metadata["duration_minutes"],

        "estimated_difficulty":
            metadata["estimated_difficulty"],

        "embedding_status": "pending",
        "embedding_text": None,
        "clip_image_embedding": None,
    }


def with_route_coordinates(
    route: dict,
) -> dict:
    payload = dict(route)

    if isinstance(payload.get("coordinates"), list):
        return payload

    gpx_file_path = payload.get("gpx_file_path")

    if not gpx_file_path:
        payload["coordinates"] = []
        return payload

    try:
        payload["coordinates"] = extract_coordinates_from_gpx_file(
            gpx_file_path
        )

    except Exception:
        logger.exception(
            "Failed to extract route coordinates",
            extra={"route_id": payload.get("id")},
        )
        payload["coordinates"] = []

    return payload


def with_routes_coordinates(
    routes: list,
) -> list:
    return [
        with_route_coordinates(route)
        if isinstance(route, dict)
        else route
        for route in routes
    ]


async def request_route_embedding(
    route_id: int,
) -> None:
    url = (
        f"{RAG_SERVER_BASE_URL.rstrip('/')}"
        "/embed-route"
    )

    try:
        async with httpx.AsyncClient(
            timeout=RAG_REQUEST_TIMEOUT_SECONDS
        ) as client:
            response = await client.post(
                url,
                json={"route_id": route_id},
            )
            response.raise_for_status()

    except Exception:
        logger.exception(
            "Failed to request route embedding from RAG server",
            extra={"route_id": route_id, "rag_url": url},
        )

        try:
            db.update_embedding_status(
                route_id,
                "failed",
            )
        except Exception:
            logger.exception(
                "Failed to update embedding status after RAG call failure",
                extra={"route_id": route_id},
            )


def generate_llm_text(
    prompt: str,
) -> str:
    url = (
        f"{LLM_SERVER_BASE_URL.rstrip('/')}"
        "/api/generate"
    )

    with httpx.Client(
        timeout=LLM_REQUEST_TIMEOUT_SECONDS
    ) as client:
        response = client.post(
            url,
            json={
                "model": LLM_MODEL,
                "prompt": prompt,
                "stream": False,
            },
        )
        response.raise_for_status()
        data = response.json()

    return str(data.get("response", "")).strip()


def build_search_query(
    message: str,
) -> str:
    normalized_message = " ".join(
        message.split()
    )

    if len(normalized_message) <= 20:
        if any(
            token in normalized_message
            for token in ("코스", "러닝", "런")
        ):
            return normalized_message

        return f"{normalized_message} 러닝 코스"

    prompt = f"""
너는 ArtRun 경로 검색어 정리기다.
사용자의 요청을 ArtRun 경로 검색용 짧은 한국어 검색어로 바꿔라.

규칙:
- 반드시 JSON만 반환해라. 마크다운, 설명, 코드블록은 쓰지 마라.
- JSON 형식은 {{"query":"...","top_k":5}} 만 사용해라.
- query에는 사용자가 말한 핵심 조건만 넣어라.
- 사용자가 말하지 않은 장소, 거리, 난이도, 모양은 추가하지 마라.
- "조인", "추천", "검색", "코스 추천" 같은 불필요한 단어는 제거해라.
- 말이 섞이거나 어색한 조합을 만들지 마라.
- 러닝 경로 검색에 필요한 경우에만 "러닝 코스"를 자연스럽게 붙여라.
- top_k는 항상 5로 둬라.

예시:
입력: 별 모양으로 달릴 수 있는 코스
출력: {{"query":"별 모양 러닝 코스","top_k":5}}

입력: 하트 모양 5km 코스 추천해줘
출력: {{"query":"하트 모양 5km 러닝 코스","top_k":5}}

입력: 서울에서 초보자가 뛰기 좋은 짧은 코스
출력: {{"query":"서울 초보자 짧은 러닝 코스","top_k":5}}

사용자 요청:
{message}
""".strip()

    try:
        query = generate_llm_text(prompt)
    except Exception:
        logger.exception(
            "Failed to generate search query with LLM"
        )
        return message

    query = query.strip().strip("\"'`")

    try:
        parsed = json.loads(query)
        if isinstance(parsed, dict):
            query = str(parsed.get("query", "")).strip()
    except json.JSONDecodeError:
        pass

    return query or message


def search_routes_from_rag(
    query: str,
    top_k: int,
) -> dict:
    try:
        with httpx.Client(
            timeout=RAG_REQUEST_TIMEOUT_SECONDS
        ) as client:
            response = client.get(
                f"{RAG_SERVER_BASE_URL.rstrip('/')}"
                "/search-routes",
                params={
                    "query": query,
                    "top_k": top_k,
                },
            )
            response.raise_for_status()
            return response.json()

    except Exception as exc:
        logger.exception(
            "Failed to search routes from RAG server"
        )
        raise HTTPException(
            status_code=502,
            detail="Failed to search routes from RAG server",
        ) from exc


def build_fallback_recommendation_answer(
    search_query: str,
    results: list,
) -> str:
    if not results:
        return (
            "조건에 맞는 등록 코스를 찾지 못했습니다. "
            "지역, 거리, 모양 조건을 다르게 입력해보세요."
        )

    return (
        f'"{search_query}" 조건에 가까운 코스 '
        f"{len(results)}개를 찾았어요. "
        "아래 코스의 거리, 난이도, 설명을 비교해 선택해보세요."
    )


def is_meaningful_text(value: object) -> bool:
    text = str(value or "").strip()

    if not text:
        return False

    return any(
        char.isalnum()
        and char not in "ㄱㄴㄷㄹㅁㅂㅅㅇㅈㅊㅋㅌㅍㅎㅏㅑㅓㅕㅗㅛㅜㅠㅡㅣ"
        for char in text
    )


def route_display_name(
    route: dict,
) -> str:
    for key in ("route_name", "title", "file_name"):
        value = route.get(key)
        if is_meaningful_text(value):
            return str(value).strip()

    return "등록된 코스"


def build_recommendation_answer(
    message: str,
    search_query: str,
    results: list,
) -> str:
    if not results:
        return build_fallback_recommendation_answer(
            search_query,
            results,
        )

    top_route = results[0]
    title = route_display_name(top_route)

    details = []
    area = top_route.get("area")
    distance_km = top_route.get("distance_km")
    difficulty = top_route.get("estimated_difficulty")

    if is_meaningful_text(area):
        details.append(f"위치 {area}")

    if distance_km is not None:
        try:
            details.append(f"거리 {float(distance_km):.2f}km")
        except (TypeError, ValueError):
            pass

    if is_meaningful_text(difficulty):
        details.append(f"난이도 {difficulty}")

    detail_text = (
        f" ({', '.join(details)})"
        if details
        else ""
    )

    return (
        f'"{message}" 요청과 가까운 등록 코스 '
        f"{len(results)}개를 찾았어요. "
        f"가장 유사한 코스는 {title}{detail_text}입니다."
    )


@app.get("/")
def read_root():
    return {
        "message":
            "GPX Upload API",

        "swagger_url":
            "/docs",

        "openapi_url":
            "/openapi.json",
    }


@app.get(
    "/swagger",
    include_in_schema=False,
)
def redirect_to_swagger():
    return RedirectResponse(
        url="/docs"
    )


@app.get("/routes")
def get_routes():
    try:
        return with_routes_coordinates(
            db.list_routes()
        )

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch routes",
        ) from exc


@app.get("/routes/{route_id}")
def get_route(route_id: int):
    try:
        route = db.get_route(route_id)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch route",
        ) from exc

    if not route:
        raise HTTPException(
            status_code=404,
            detail="Route not found",
        )

    return with_route_coordinates(route)


@app.get("/routes/{route_id}/download")
def download_route_gpx(route_id: int):
    try:
        route = db.get_route(route_id)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch route",
        ) from exc

    if not route:
        raise HTTPException(
            status_code=404,
            detail="Route not found",
        )

    file_path = Path(
        route["gpx_file_path"]
    )

    if not file_path.exists():
        raise HTTPException(
            status_code=404,
            detail="Stored GPX file not found",
        )

    return FileResponse(
        path=file_path,
        filename=route["file_name"],
        media_type="application/gpx+xml",
    )


@app.get("/routes/{route_id}/image")
def get_route_image(route_id: int):
    try:
        route = db.get_route(route_id)

    except RuntimeError as exc:
        raise HTTPException(
            status_code=500,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch route",
        ) from exc

    if not route:
        raise HTTPException(
            status_code=404,
            detail="Route not found",
        )

    image_path = route.get(
        "rendered_image_path"
    )

    if (
        not image_path
        or not Path(image_path).exists()
    ):
        raise HTTPException(
            status_code=404,
            detail="Rendered image not found",
        )

    return FileResponse(
        path=image_path,
        media_type="image/png",
    )


@app.post("/upload-gpx")
async def upload_gpx(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(...),

    title: Optional[str] = Form(default=None),

    area: Optional[str] = Form(default=None),

    shape: Optional[str] = Form(default=None),

    course_type: Optional[str] = Form(default=None),

    tags: Optional[str] = Form(default=None),

    description: Optional[str] = Form(default=None),

    source_url: Optional[str] = Form(default=None),
):
    decoded_file_name = unquote(file.filename or "")

    if (
        not decoded_file_name
        or not decoded_file_name.lower().endswith(".gpx")
    ):
        raise HTTPException(
            status_code=400,
            detail="Only .gpx files are allowed",
        )

    file_bytes = await file.read()

    if not file_bytes:
        raise HTTPException(
            status_code=400,
            detail="Empty GPX file",
        )

    try:
        metadata = parse_gpx_metadata(
            decoded_file_name,
            file_bytes,
        )
        coordinates = extract_coordinates_from_gpx_bytes(
            file_bytes
        )

        (
            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,
        ) = render_gpx_to_image(
            decoded_file_name,
            file_bytes,
        )

    except ValueError as exc:
        logger.exception(
            "Invalid GPX upload",
            extra={"file_name": decoded_file_name},
        )
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to parse GPX or render route image",
            extra={"file_name": decoded_file_name},
        )
        raise HTTPException(
            status_code=500,
            detail=(
                "Failed to parse GPX or render route image"
            ),
        ) from exc

    try:
        (
            stored_file_name,
            gpx_file_path,
        ) = store_gpx_file(
            decoded_file_name,
            file_bytes=io.BytesIO(file_bytes),
        )

    except Exception as exc:
        logger.exception(
            "Failed to store GPX file",
            extra={"file_name": decoded_file_name},
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to store GPX file",
        ) from exc

    route_payload = build_route_payload(
        file_name=decoded_file_name,
        metadata=metadata,

        stored_file_name=
            stored_file_name,

        gpx_file_path=
            gpx_file_path,

        rendered_image_file_name=
            rendered_image_file_name,

        rendered_image_path=
            rendered_image_path,

        rendered_image_url=
            rendered_image_url,

        title=title,
        area=area,
        shape=shape,
        course_type=course_type,
        tags=tags,
        description=description,
        source_url=source_url,
    )

    try:
        insert_result = db.insert_route(
            route_payload
        )

    except Exception as exc:
        logger.exception(
            "Failed to save route to database",
            extra={"file_name": decoded_file_name},
        )
        stored_path = Path(gpx_file_path)

        image_path = Path(
            rendered_image_path
        )

        if stored_path.exists():
            stored_path.unlink()

        if image_path.exists():
            image_path.unlink()

        if isinstance(exc, RuntimeError):
            raise HTTPException(
                status_code=500,
                detail=str(exc),
            ) from exc

        raise HTTPException(
            status_code=500,
            detail=(
                "Failed to save "
                "route to database"
            ),
        ) from exc

    background_tasks.add_task(
        request_route_embedding,
        insert_result["id"],
    )

    response_payload = dict(route_payload)
    response_payload.pop(
        "clip_image_embedding",
        None,
    )
    response_payload["coordinates"] = coordinates

    return {
        "id": insert_result["id"],
        **response_payload,
        "created_at":
            insert_result["created_at"],
    }


@app.post("/recommend-routes")
def recommend_routes(
    payload: RecommendRoutesRequest,
):
    message = payload.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="message is required",
        )

    search_query = build_search_query(
        message
    )

    search_data = search_routes_from_rag(
        search_query,
        payload.top_k,
    )

    results = search_data.get("results", [])

    if not isinstance(results, list):
        results = []

    results = with_routes_coordinates(results)

    answer = build_recommendation_answer(
        message,
        search_query,
        results,
    )

    return {
        "message": message,
        "search_query": search_query,
        "answer": answer,
        "results": results,
    }


@app.get("/search-routes")
def search_routes(
    query: str,
    top_k: int = 5,
):
    try:
        with httpx.Client(
            timeout=RAG_REQUEST_TIMEOUT_SECONDS
        ) as client:
            response = client.get(
                f"{RAG_SERVER_BASE_URL.rstrip('/')}"
                "/search-routes",
                params={
                    "query": query,
                    "top_k": top_k,
                },
            )
            response.raise_for_status()
            data = response.json()
            results = data.get("results", [])

            if isinstance(results, list):
                data["results"] = with_routes_coordinates(
                    results
                )

            return data

    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=exc.response.text,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to proxy route search to RAG server"
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to search routes",
        ) from exc
