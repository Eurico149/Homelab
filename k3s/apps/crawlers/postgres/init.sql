CREATE TABLE IF NOT EXISTS pages (
    id           BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    crawler      TEXT        NOT NULL,
    url          TEXT        NOT NULL,
    url_hash     TEXT        GENERATED ALWAYS AS (md5(url)) STORED,
    object_key   TEXT,
    status_code  INTEGER,
    data         JSONB       NOT NULL DEFAULT '{}'::jsonb,
    fetched_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (crawler, url_hash)
);

CREATE INDEX IF NOT EXISTS pages_crawler_fetched_at_idx ON pages (crawler, fetched_at DESC);
CREATE INDEX IF NOT EXISTS pages_data_gin_idx ON pages USING GIN (data);
