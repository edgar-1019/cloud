import db

from services.clip_embedder import (
    embed_text,
)


def search_routes(
    query: str,
    top_k: int = 5,
):
    if not query.strip():
        raise ValueError(
            "Query must not be empty"
        )

    if top_k < 1:
        raise ValueError(
            "top_k must be at least 1"
        )

    if top_k > 20:
        raise ValueError(
            "top_k must be 20 or less"
        )

    query_embedding = embed_text(query)

    results = db.search_routes_by_embedding(
        query_embedding,
        top_k=top_k,
    )

    return {
        "query": query,
        "top_k": top_k,
        "results": results,
    }