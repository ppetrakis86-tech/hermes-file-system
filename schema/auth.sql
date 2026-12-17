-- HFS auth store — schema v3 (DRAFT, 2026-12-17)
-- Kept in its own file, apart from memory: users, secrets and the write audit.
-- A memory export or a demo copy never carries credentials.
-- Carried over from the v1 hfs.db; the role list is install data, not a CHECK.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    id         TEXT PRIMARY KEY,
    username   TEXT NOT NULL UNIQUE,
    pw_hash    TEXT NOT NULL,                 -- PBKDF2-SHA256, salted
    name       TEXT,
    lastname   TEXT,
    role       TEXT NOT NULL,                 -- must exist in memory.role (checked by the bridge)
    job        TEXT,
    notes      TEXT,
    enabled    INTEGER NOT NULL DEFAULT 1 CHECK (enabled IN (0, 1)),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

CREATE TABLE IF NOT EXISTS secrets (
    name        TEXT PRIMARY KEY,
    value       TEXT NOT NULL,
    description TEXT,
    updated_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now'))
);

-- Write events only. A role change silently changes what memory a person sees,
-- so "who changed it, and when" must be answerable.
CREATE TABLE IF NOT EXISTS audit_log (
    id      INTEGER PRIMARY KEY,
    ts      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    actor   TEXT,
    action  TEXT NOT NULL,
    target  TEXT,
    details TEXT
);
CREATE INDEX IF NOT EXISTS idx_audit_ts     ON audit_log(ts);
CREATE INDEX IF NOT EXISTS idx_audit_target ON audit_log(target);
