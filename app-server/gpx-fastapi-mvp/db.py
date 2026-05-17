import os
from typing import Dict, List, Optional

import psycopg2

from psycopg2.extras import (
    RealDictCursor,
)

from dotenv import load_dotenv

load_dotenv()


def get_db_connection():
    required_keys = [
        "DB_HOST",
        "DB_PORT",
        "DB_NAME",
        "DB_USER",
        "DB_PASSWORD",
    ]

    config = {}

    for key in required_keys:
        value = os.getenv(key)

        if not value:
            raise RuntimeError(
                f"Missing required "
                f"environment variable: {key}"
            )

        config[key] = value

    return psycopg2.connect(
        host=config["DB_HOST"],
        port=config["DB_PORT"],
        dbname=config["DB_NAME"],
        user=config["DB_USER"],
        password=config["DB_PASSWORD"],
        cursor_factory=RealDictCursor,
    )


def vector_to_pgvector(
    values: Optional[List[float]]
) -> Optional[str]:
    if values is None:
        return None

    return (
        "["
        + ",".join(
            str(float(v))
            for v in values
        )
        + "]"
    )


def insert_route(
    route_data: Dict
) -> Dict:
    payload = dict(route_data)

    payload[
        "clip_image_embedding"
    ] = vector_to_pgvector(
        payload.get(
            "clip_image_embedding"
        )
    )

    query = """
        INSERT INTO running_routes (
            file_name,
            stored_file_name,
            gpx_file_path,

            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,

            route_name,

            title,
            area,
            shape,
            course_type,

            tags,
            description,
            source_url,

            distance_km,
            start_lat,
            start_lon,
            end_lat,
            end_lon,

            elevation_gain_m,
            duration_minutes,
            estimated_difficulty,

            embedding_status,
            embedding_text,
            clip_image_embedding
        )
        VALUES (
            %(file_name)s,
            %(stored_file_name)s,
            %(gpx_file_path)s,

            %(rendered_image_file_name)s,
            %(rendered_image_path)s,
            %(rendered_image_url)s,

            %(route_name)s,

            %(title)s,
            %(area)s,
            %(shape)s,
            %(course_type)s,

            %(tags)s,
            %(description)s,
            %(source_url)s,

            %(distance_km)s,
            %(start_lat)s,
            %(start_lon)s,
            %(end_lat)s,
            %(end_lon)s,

            %(elevation_gain_m)s,
            %(duration_minutes)s,
            %(estimated_difficulty)s,

            %(embedding_status)s,
            %(embedding_text)s,
            %(clip_image_embedding)s::vector
        )
        RETURNING id, created_at
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                payload,
            )

            row = cur.fetchone()

            conn.commit()

            return dict(row)


def list_routes() -> List[Dict]:
    query = """
        SELECT
            id,

            file_name,
            stored_file_name,
            gpx_file_path,

            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,

            route_name,

            title,
            area,
            shape,
            course_type,

            tags,
            description,
            source_url,

            distance_km,
            start_lat,
            start_lon,
            end_lat,
            end_lon,

            elevation_gain_m,
            duration_minutes,
            estimated_difficulty,

            embedding_status,
            embedding_text,
            created_at

        FROM running_routes

        ORDER BY created_at DESC, id DESC
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(query)

            return [
                dict(row)
                for row in cur.fetchall()
            ]


def get_route(
    route_id: int
) -> Optional[Dict]:
    query = """
        SELECT
            id,

            file_name,
            stored_file_name,
            gpx_file_path,

            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,

            route_name,

            title,
            area,
            shape,
            course_type,

            tags,
            description,
            source_url,

            distance_km,
            start_lat,
            start_lon,
            end_lat,
            end_lon,

            elevation_gain_m,
            duration_minutes,
            estimated_difficulty,

            embedding_status,
            embedding_text,
            created_at

        FROM running_routes

        WHERE id = %s
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (route_id,),
            )

            row = cur.fetchone()

            return (
                dict(row)
                if row
                else None
            )


def search_routes_by_embedding(
    query_embedding: List[float],
    top_k: int = 5,
) -> List[Dict]:
    embedding = vector_to_pgvector(
        query_embedding
    )

    query = """
        SELECT
            id,

            file_name,
            stored_file_name,
            gpx_file_path,

            rendered_image_file_name,
            rendered_image_path,
            rendered_image_url,

            route_name,

            title,
            area,
            shape,
            course_type,

            tags,
            description,
            source_url,

            distance_km,
            start_lat,
            start_lon,
            end_lat,
            end_lon,

            elevation_gain_m,
            duration_minutes,
            estimated_difficulty,

            embedding_status,
            embedding_text,
            created_at,

            1 - (
                clip_image_embedding
                <=>
                %s::vector
            ) AS similarity

        FROM running_routes

        WHERE clip_image_embedding
        IS NOT NULL
        AND embedding_status = 'completed'

        ORDER BY
            clip_image_embedding
            <=>
            %s::vector

        LIMIT %s
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    embedding,
                    embedding,
                    top_k,
                ),
            )

            return [
                dict(row)
                for row in cur.fetchall()
            ]


def update_route_embedding(
    route_id: int,
    embedding_text: str,
    embedding: List[float],
    status: str = "completed",
) -> Optional[Dict]:
    vector = vector_to_pgvector(embedding)

    query = """
        UPDATE running_routes
        SET
            embedding_text = %s,
            clip_image_embedding = %s::vector,
            embedding_status = %s
        WHERE id = %s
        RETURNING id, embedding_status
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    embedding_text,
                    vector,
                    status,
                    route_id,
                ),
            )

            row = cur.fetchone()
            conn.commit()

            return dict(row) if row else None


def update_embedding_status(
    route_id: int,
    status: str,
) -> Optional[Dict]:
    query = """
        UPDATE running_routes
        SET embedding_status = %s
        WHERE id = %s
        RETURNING id, embedding_status
    """

    with get_db_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                query,
                (
                    status,
                    route_id,
                ),
            )

            row = cur.fetchone()
            conn.commit()

            return dict(row) if row else None
