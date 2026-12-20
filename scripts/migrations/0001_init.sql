-- 0001_init.sql — Idempotent DDL for the AI PR Review Agent
-- Target: Tiger Cloud (Postgres + TimescaleDB + pgvector)

-- Extensions
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS timescaledb;

-- -------------------------------------------------------------------
-- 1. Code chunks (for RAG / vector search)
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS code_chunks (
    id          BIGSERIAL PRIMARY KEY,
    repo        TEXT NOT NULL,
    file_path   TEXT NOT NULL,
    chunk_index INT  NOT NULL,
    content     TEXT NOT NULL,
    language    TEXT,
    embedding   vector(768),
    symbol      TEXT,
    start_line  INT,
    end_line    INT,
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (repo, file_path, chunk_index)
);

CREATE INDEX IF NOT EXISTS idx_code_chunks_embedding
    ON code_chunks USING hnsw (embedding vector_cosine_ops);

CREATE INDEX IF NOT EXISTS idx_code_chunks_fts
    ON code_chunks USING gin (to_tsvector('english', content));

-- -------------------------------------------------------------------
-- 2. Repo file index (freshness tracking)
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS repo_file_index (
    id          BIGSERIAL PRIMARY KEY,
    repo        TEXT NOT NULL,
    file_path   TEXT NOT NULL,
    sha256      TEXT NOT NULL,
    last_synced TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (repo, file_path)
);

-- -------------------------------------------------------------------
-- 3. Agent events (hypertable — append-only event spine)
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS agent_events (
    ts          TIMESTAMPTZ NOT NULL DEFAULT now(),
    review_id   TEXT NOT NULL,
    agent_type  TEXT,
    event_type  TEXT NOT NULL,
    payload     JSONB NOT NULL DEFAULT '{}',
    duration_ms INT,
    tokens_in   INT,
    tokens_out  INT,
    cost_usd    DOUBLE PRECISION
);

SELECT create_hypertable('agent_events', 'ts', if_not_exists => TRUE);

CREATE INDEX IF NOT EXISTS idx_agent_events_review
    ON agent_events (review_id, ts);

-- -------------------------------------------------------------------
-- 4. Continuous aggregates
-- -------------------------------------------------------------------

-- Agent health per minute
CREATE MATERIALIZED VIEW IF NOT EXISTS agent_health_1m
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 minute', ts)  AS bucket,
    agent_type,
    count(*)                     AS event_count,
    avg(duration_ms)             AS avg_duration_ms,
    sum(cost_usd)                AS total_cost_usd,
    sum(tokens_in)               AS total_tokens_in,
    sum(tokens_out)              AS total_tokens_out
FROM agent_events
GROUP BY bucket, agent_type
WITH NO DATA;

-- PR cost per hour
CREATE MATERIALIZED VIEW IF NOT EXISTS pr_cost_hourly
WITH (timescaledb.continuous) AS
SELECT
    time_bucket('1 hour', ts)    AS bucket,
    review_id,
    sum(cost_usd)                AS total_cost_usd,
    sum(tokens_in + tokens_out)  AS total_tokens,
    count(*)                     AS event_count
FROM agent_events
GROUP BY bucket, review_id
WITH NO DATA;

-- -------------------------------------------------------------------
-- 5. PR review records
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS pr_review_records (
    review_id          TEXT PRIMARY KEY,
    pr_number          INT NOT NULL,
    repo               TEXT NOT NULL,
    status             TEXT NOT NULL DEFAULT 'queued',
    commit_sha         TEXT NOT NULL,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    total_findings     INT NOT NULL DEFAULT 0,
    overall_confidence DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    cost_usd           DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    duration_seconds   DOUBLE PRECISION NOT NULL DEFAULT 0.0
);

CREATE INDEX IF NOT EXISTS idx_pr_review_repo_pr
    ON pr_review_records (repo, pr_number);

-- -------------------------------------------------------------------
-- 6. Finding records
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS finding_records (
    id             BIGSERIAL PRIMARY KEY,
    review_id      TEXT NOT NULL REFERENCES pr_review_records(review_id),
    agent_type     TEXT NOT NULL,
    file_path      TEXT NOT NULL,
    line_start     INT NOT NULL,
    line_end       INT,
    severity       TEXT NOT NULL,
    category       TEXT NOT NULL,
    summary        TEXT NOT NULL,
    suggestion     TEXT,
    confidence     DOUBLE PRECISION NOT NULL DEFAULT 0.8,
    rationale      TEXT,
    agreed_by      TEXT[] NOT NULL DEFAULT '{}'
);

CREATE INDEX IF NOT EXISTS idx_finding_review
    ON finding_records (review_id);

-- -------------------------------------------------------------------
-- 7. HITL reviews
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hitl_reviews (
    id          BIGSERIAL PRIMARY KEY,
    review_id   TEXT NOT NULL REFERENCES pr_review_records(review_id),
    status      TEXT NOT NULL DEFAULT 'pending',
    reason      TEXT,
    assigned_to TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    resolved_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_hitl_review
    ON hitl_reviews (review_id);

CREATE INDEX IF NOT EXISTS idx_hitl_status
    ON hitl_reviews (status) WHERE status = 'pending';

-- -------------------------------------------------------------------
-- 8. HITL feedback
-- -------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS hitl_feedback (
    id          BIGSERIAL PRIMARY KEY,
    finding_id  BIGINT NOT NULL REFERENCES finding_records(id),
    review_id   TEXT NOT NULL REFERENCES pr_review_records(review_id),
    decision    TEXT NOT NULL,
    comment     TEXT,
    reviewer    TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_hitl_feedback_review
    ON hitl_feedback (review_id);
