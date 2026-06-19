CREATE TABLE IF NOT EXISTS incidents (
    id INTEGER PRIMARY KEY AUTOINCREMENT,

    incident_id TEXT NOT NULL UNIQUE,

    fingerprint TEXT NOT NULL UNIQUE,

    error_type TEXT NOT NULL,

    error_message TEXT,

    stack_trace TEXT,

    log_context TEXT,

    status TEXT NOT NULL CHECK (
        status IN (
            'NEW',
            'PR_OPEN',
            'FAILED'
        )
    ),

    attempts INTEGER NOT NULL DEFAULT 0,

    branch_name TEXT,

    pr_url TEXT,

    created_at TEXT NOT NULL,

    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_incident_fingerprint
ON incidents(fingerprint);

CREATE INDEX IF NOT EXISTS idx_incident_status
ON incidents(status);