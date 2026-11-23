CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY,
    metadata TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS sessions (
    id TEXT PRIMARY KEY,
    dataset_id TEXT NOT NULL REFERENCES datasets(id),
    warmup INTEGER NOT NULL CHECK (warmup > 0),
    strategy TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS session_dataset ON sessions(dataset_id);
CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY,
    kind TEXT NOT NULL,
    evidence TEXT NOT NULL CHECK (evidence IN ('synthetic', 'historical')),
    result TEXT NOT NULL,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS run_kind ON runs(kind, created_at);
PRAGMA user_version = 2;
