import io
import logging
import os
import shutil
import uuid
from pathlib import Path
from typing import List, Optional, Tuple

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

import db

from services.gpx_parser import (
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

app.mount(
    "/uploads",
    StaticFiles(directory="uploads"),
    name="uploads",
)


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
        return db.list_routes()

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

    return route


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
    if (
        not file.filename
        or not file.filename.lower().endswith(".gpx")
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
            file.filename,
            file_bytes,
        )

        (
            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,
        ) = render_gpx_to_image(
            file.filename,
            file_bytes,
        )

    except ValueError as exc:
        logger.exception(
            "Invalid GPX upload",
            extra={"file_name": file.filename},
        )
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to parse GPX or render route image",
            extra={"file_name": file.filename},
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
            file.filename,
            file_bytes=io.BytesIO(file_bytes),
        )

    except Exception as exc:
        logger.exception(
            "Failed to store GPX file",
            extra={"file_name": file.filename},
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to store GPX file",
        ) from exc

    route_payload = build_route_payload(
        file_name=file.filename,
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
            extra={"file_name": file.filename},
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

    return {
        "id": insert_result["id"],
        **response_payload,
        "created_at":
            insert_result["created_at"],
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
            return response.json()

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
