import logging

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

import db

from services.clip_embedder import embed_text
from services.route_embedding_text import build_route_embedding_text
from services.route_search import search_routes as search_routes_service

load_dotenv()

logger = logging.getLogger(__name__)

app = FastAPI(
    title="GPX RAG API",
    description=(
        "Owns route embedding generation, vector storage, "
        "and vector search."
    ),
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
)


class EmbedRouteRequest(BaseModel):
    route_id: int


@app.get("/")
def read_root():
    return {
        "message": "GPX RAG API",
        "embed_route_url": "/embed-route",
        "search_url": "/search-routes",
    }


@app.post("/embed-route")
def embed_route(request: EmbedRouteRequest):
    route_id = request.route_id

    try:
        route = db.get_route(route_id)

    except Exception as exc:
        logger.exception(
            "Failed to fetch route for embedding",
            extra={"route_id": route_id},
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to fetch route",
        ) from exc

    if not route:
        raise HTTPException(
            status_code=404,
            detail="Route not found",
        )

    try:
        db.update_embedding_status(
            route_id,
            "processing",
        )

        embedding_text = build_route_embedding_text(route)

        if not embedding_text.strip():
            raise ValueError(
                "Route has no embedding text"
            )

        embedding = embed_text(embedding_text)

        updated = db.update_route_embedding(
            route_id=route_id,
            embedding_text=embedding_text,
            embedding=embedding,
            status="completed",
        )

    except Exception as exc:
        logger.exception(
            "Failed to embed route",
            extra={"route_id": route_id},
        )

        try:
            db.update_embedding_status(
                route_id,
                "failed",
            )
        except Exception:
            logger.exception(
                "Failed to mark route embedding as failed",
                extra={"route_id": route_id},
            )

        raise HTTPException(
            status_code=500,
            detail="Failed to embed route",
        ) from exc

    if not updated:
        raise HTTPException(
            status_code=404,
            detail="Route not found",
        )

    return {
        "success": True,
        "route_id": route_id,
        "status": "completed",
    }


@app.get("/search-routes")
def search_routes(
    query: str,
    top_k: int = 5,
):
    try:
        return search_routes_service(
            query=query,
            top_k=top_k,
        )

    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc

    except Exception as exc:
        logger.exception(
            "Failed to search routes",
            extra={"query": query, "top_k": top_k},
        )
        raise HTTPException(
            status_code=500,
            detail="Failed to search routes",
        ) from exc
