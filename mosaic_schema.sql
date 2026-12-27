CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS studies (
    nct_id              TEXT PRIMARY KEY,
    title               TEXT,
    sponsor             TEXT,
    phase               TEXT,
    status              TEXT,
    conditions          TEXT[],
    interventions       TEXT[],
    primary_outcome     TEXT,
    secondary_outcomes  TEXT[],
    start_date          TEXT,
    completion_date     TEXT,
    results_posted      BOOLEAN,
    enrollment          INT,
    gcs_path            TEXT,
    ingested_at         TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS chunks (
    chunk_id        UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nct_id          TEXT REFERENCES studies(nct_id),
    chunk_text      TEXT,
    embedding       VECTOR(3072),
    chunk_index     INT,
    source          TEXT
);

CREATE TABLE IF NOT EXISTS signals (
    signal_id       UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    nct_id          TEXT REFERENCES studies(nct_id),
    agent           TEXT,
    signal_type     TEXT,
    summary         TEXT,
    evidence        JSONB,
    confidence      FLOAT,
    status          TEXT DEFAULT 'pending',
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS hitl_reviews (
    review_id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    signal_id           UUID REFERENCES signals(signal_id),
    reviewer            TEXT,
    decision            TEXT,
    edit_summary        TEXT,
    rejection_reason    TEXT,
    reviewed_at         TIMESTAMPTZ DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS sponsor_profiles (
    sponsor             TEXT PRIMARY KEY,
    credibility_score   FLOAT,
    total_studies       INT,
    results_posted      INT,
    avg_delay_days      FLOAT,
    broken_promises     INT,
    last_updated        TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS chunks_embedding_idx
    ON chunks USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
