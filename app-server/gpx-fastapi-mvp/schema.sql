CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS running_routes (
    id BIGSERIAL PRIMARY KEY,

    file_name TEXT NOT NULL,
    stored_file_name TEXT NOT NULL,
    gpx_file_path TEXT NOT NULL,

    rendered_image_file_name TEXT,
    rendered_image_path TEXT,
    rendered_image_url TEXT,

    route_name TEXT NOT NULL,

    title TEXT,
    area TEXT,
    shape TEXT,
    course_type TEXT,

    tags TEXT[] NOT NULL DEFAULT '{}',

    description TEXT,
    source_url TEXT,

    distance_km DOUBLE PRECISION NOT NULL,

    start_lat DOUBLE PRECISION NOT NULL,
    start_lon DOUBLE PRECISION NOT NULL,

    end_lat DOUBLE PRECISION NOT NULL,
    end_lon DOUBLE PRECISION NOT NULL,

    elevation_gain_m DOUBLE PRECISION NOT NULL,

    duration_minutes DOUBLE PRECISION,

    estimated_difficulty TEXT NOT NULL,

    embedding_status TEXT NOT NULL DEFAULT 'pending'
        CHECK (
            embedding_status IN (
                'pending',
                'processing',
                'completed',
                'failed'
            )
        ),

    embedding_text TEXT,

    clip_image_embedding VECTOR(512),

    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

ALTER TABLE running_routes
ADD COLUMN IF NOT EXISTS embedding_status TEXT NOT NULL DEFAULT 'pending';

ALTER TABLE running_routes
ADD COLUMN IF NOT EXISTS embedding_text TEXT;

DO $$
BEGIN
    IF NOT EXISTS (
        SELECT 1
        FROM pg_constraint
        WHERE conname = 'running_routes_embedding_status_check'
    ) THEN
        ALTER TABLE running_routes
        ADD CONSTRAINT running_routes_embedding_status_check
        CHECK (
            embedding_status IN (
                'pending',
                'processing',
                'completed',
                'failed'
            )
        );
    END IF;
END $$;

CREATE INDEX IF NOT EXISTS idx_running_routes_clip_embedding
ON running_routes
USING ivfflat (
    clip_image_embedding
    vector_cosine_ops
)
WITH (lists = 100);
