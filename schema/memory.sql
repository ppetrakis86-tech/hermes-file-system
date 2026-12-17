-- HFS memory store — schema v3 (DRAFT, 2026-12-17)
-- SQLite is the source of truth for blocks. The vector index (ChromaDB, one
-- collection per embedder) is derived from `block` and can be rebuilt.
-- Only the bridge opens this file (single writer).
--
-- Conventions
--   * Human-readable times: ISO-8601 UTC text.  Decay clocks (`last`, `sat_t`): julianday REAL.
--   * Event dates (`date_from`, `date_to`, `pin.date`): YYYY-MM-DD, the date the thing happened,
--     never the date a night run processed it.
--   * Nothing is deleted in normal operation: blocks are deactivated (`active = 0`).
--     Deletes exist for tests and cleanup; they cascade per row, never table-wide.
--   * Install-specific names (drawers, agents, roles, universes, tags) live in vocabulary
--     tables, not in CHECK lists, so the schema carries no private names.

PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS meta (
    key   TEXT PRIMARY KEY,           -- schema_version, embedder, collection, ...
    value TEXT NOT NULL
);

-- ── Vocabularies (seeded per install) ────────────────────────────────────

CREATE TABLE IF NOT EXISTS drawer (           -- the `for` axis: who a block belongs to
    name        TEXT PRIMARY KEY,
    is_agent    INTEGER NOT NULL DEFAULT 0 CHECK (is_agent IN (0, 1)),  -- an agent's own chats
    description TEXT
);

CREATE TABLE IF NOT EXISTS agent (            -- which AI is asking (session only, never on a block)
    name        TEXT PRIMARY KEY,
    description TEXT
);

CREATE TABLE IF NOT EXISTS role (             -- which human is asking
    name        TEXT PRIMARY KEY,
    description TEXT
);

CREATE TABLE IF NOT EXISTS agent_drawer (     -- drawers an agent may read
    agent  TEXT NOT NULL REFERENCES agent(name)  ON DELETE CASCADE,
    drawer TEXT NOT NULL REFERENCES drawer(name) ON DELETE CASCADE,
    PRIMARY KEY (agent, drawer)
);

CREATE TABLE IF NOT EXISTS role_drawer (      -- drawers a human role may read
    role     TEXT NOT NULL REFERENCES role(name)   ON DELETE CASCADE,
    drawer   TEXT NOT NULL REFERENCES drawer(name) ON DELETE CASCADE,
    own_only INTEGER NOT NULL DEFAULT 0 CHECK (own_only IN (0, 1)),  -- only blocks where owner = user
    PRIMARY KEY (role, drawer)
);

CREATE TABLE IF NOT EXISTS universe (
    name        TEXT PRIMARY KEY,
    description TEXT
);

CREATE TABLE IF NOT EXISTS tag (              -- closed tag vocabulary, used only by exact tag lookup
    name    TEXT PRIMARY KEY,
    family  TEXT NOT NULL CHECK (family IN ('role', 'structure', 'series')),
    subtype TEXT                              -- suggested block subtype for this tag, if any
);

CREATE TABLE IF NOT EXISTS emotion (          -- EMS v0.5: closed list of 10, with caps
    name   TEXT PRIMARY KEY,
    cap    INTEGER NOT NULL CHECK (cap IN (3, 5)),
    earned INTEGER NOT NULL DEFAULT 0 CHECK (earned IN (0, 1))  -- 1: reaches 5 only by repetition
);

INSERT OR IGNORE INTO emotion (name, cap, earned) VALUES
    ('love', 5, 0), ('anger', 5, 0), ('joy', 5, 0), ('sadness', 5, 0), ('trust', 5, 0),
    ('nostalgia', 3, 0), ('confusion', 3, 0), ('surprise', 3, 0), ('disgust', 3, 0),
    ('fear', 3, 1);

-- ── Blocks ───────────────────────────────────────────────────────────────

CREATE TABLE IF NOT EXISTS block (
    id              TEXT PRIMARY KEY,         -- stable, never reused
    type            TEXT NOT NULL CHECK (type IN
                      ('hmv', 'hmp_raw', 'hmp_summary', 'hmp_compressed', 'hmp_archived', 'hdm')),
    subtype         TEXT CHECK (subtype IN
                      ('character', 'plot', 'theory', 'family', 'project', 'general', 'fiction', 'unresolved')),
    universe        TEXT REFERENCES universe(name),
    drawer          TEXT NOT NULL REFERENCES drawer(name),   -- the `for` axis (explicit, no empty = library)
    owner           TEXT,                     -- username whose chat this is
    title           TEXT NOT NULL DEFAULT '',
    content         TEXT NOT NULL,            -- speaker lives in the content; EMS tags inline
    source          TEXT NOT NULL,            -- e.g. vault, chat, manual, night
    kind            TEXT CHECK (kind IN ('experience', 'knowledge', 'self')),  -- consolidation, set at night
    date_from       TEXT NOT NULL,            -- event date range; a raw QA has from = to
    date_to         TEXT NOT NULL,
    conversation_id TEXT,
    turn            INTEGER,                  -- position of a raw QA in its conversation
    chain_id        TEXT,                     -- topic chain (proposal, QA chains)
    chain_pos       INTEGER,
    theme           TEXT,                     -- summarizer's topic label
    case_id         TEXT,                     -- open account for an unresolved level-5 negative
    model           TEXT,                     -- model that wrote this text
    active          INTEGER NOT NULL DEFAULT 1 CHECK (active IN (0, 1)),
    created_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    updated_at      TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (date(date_from) IS NOT NULL AND date(date_to) IS NOT NULL AND date_to >= date_from),
    CHECK (type NOT LIKE 'hmp%' OR conversation_id IS NOT NULL),
    CHECK (type = 'hmp_raw' OR turn IS NULL),
    CHECK ((chain_id IS NULL) = (chain_pos IS NULL)),
    CHECK (case_id IS NULL OR subtype = 'unresolved')
);

CREATE INDEX IF NOT EXISTS idx_block_type   ON block(type, active);
CREATE INDEX IF NOT EXISTS idx_block_drawer ON block(drawer, owner);
CREATE INDEX IF NOT EXISTS idx_block_date   ON block(date_from, date_to);
CREATE INDEX IF NOT EXISTS idx_block_conv   ON block(conversation_id, turn);
CREATE INDEX IF NOT EXISTS idx_block_chain  ON block(chain_id, chain_pos);

-- Guard 1 (from /add): an HMP block in an agent's drawer must have an owner.
CREATE TRIGGER IF NOT EXISTS block_owner_ins BEFORE INSERT ON block
WHEN NEW.type LIKE 'hmp%' AND NEW.owner IS NULL
     AND (SELECT is_agent FROM drawer WHERE name = NEW.drawer) = 1
BEGIN SELECT RAISE(ABORT, 'hmp block in an agent drawer needs an owner'); END;

CREATE TRIGGER IF NOT EXISTS block_owner_upd BEFORE UPDATE OF type, drawer, owner ON block
WHEN NEW.type LIKE 'hmp%' AND NEW.owner IS NULL
     AND (SELECT is_agent FROM drawer WHERE name = NEW.drawer) = 1
BEGIN SELECT RAISE(ABORT, 'hmp block in an agent drawer needs an owner'); END;

CREATE TABLE IF NOT EXISTS block_tag (
    block_id TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    tag      TEXT NOT NULL REFERENCES tag(name),
    PRIMARY KEY (block_id, tag)
);

CREATE TRIGGER IF NOT EXISTS block_tag_max BEFORE INSERT ON block_tag
WHEN (SELECT COUNT(*) FROM block_tag WHERE block_id = NEW.block_id) >= 4
BEGIN SELECT RAISE(ABORT, 'a block has at most 4 tags'); END;

-- Structural facts between blocks. Written by code, never learned, never decayed.
CREATE TABLE IF NOT EXISTS link (
    src        TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    dst        TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    kind       TEXT NOT NULL CHECK (kind IN (
                 'summarizes',   -- summary/compressed -> the blocks it covers
                 'refs',         -- block -> blocks retrieved while it was written
                 'continues',    -- chain merge: later chain -> earlier chain's card
                 'split_from',   -- new block -> the mixed block it was split from
                 'promoted_to'   -- experience -> the knowledge block it became
               )),
    created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    note       TEXT,
    PRIMARY KEY (src, dst, kind),
    CHECK (src <> dst)
);
CREATE INDEX IF NOT EXISTS idx_link_dst ON link(dst, kind);

-- ── Pin / resolution index (derived, never semantic) ─────────────────────
-- Every 4/5 tag and every pin, written when produced. Level 4 rows are candidates
-- (not shown as "times you upset me"); level 5 rows are open accounts.
-- Rows are marked resolved, and deleted only at compression, after the judgement.

CREATE TABLE IF NOT EXISTS pin (
    id          INTEGER PRIMARY KEY,
    block_id    TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    who         TEXT NOT NULL CHECK (who IN ('user', 'agent')),   -- EMS perspective
    mark        TEXT NOT NULL CHECK (mark IN ('tag', 'pin')),
    emotion     TEXT REFERENCES emotion(name),
    level       INTEGER CHECK (level BETWEEN 1 AND 5),
    date        TEXT NOT NULL CHECK (date(date) IS NOT NULL),     -- event date
    resolved_at TEXT,
    resolved_by TEXT CHECK (resolved_by IN ('user', 'auto')),
    created_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    CHECK (mark = 'pin' OR (emotion IS NOT NULL AND level IN (4, 5))),
    CHECK ((resolved_at IS NULL) = (resolved_by IS NULL)),
    CHECK (NOT (level = 5 AND resolved_by = 'auto'))                 -- only the user resolves a 5
);
CREATE INDEX IF NOT EXISTS idx_pin_emotion ON pin(emotion, level);
CREATE INDEX IF NOT EXISTS idx_pin_date    ON pin(date);
CREATE INDEX IF NOT EXISTS idx_pin_block   ON pin(block_id);

-- Tags outside the closed list, logged at runtime. Never stored as blocks.
CREATE TABLE IF NOT EXISTS unknown_tag (
    id              INTEGER PRIMARY KEY,
    ts              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    model           TEXT NOT NULL,
    raw             TEXT NOT NULL,
    block_id        TEXT REFERENCES block(id) ON DELETE SET NULL,
    conversation_id TEXT
);

-- ── Recall journal (day = collection) ────────────────────────────────────
-- One row per memory call. The day only writes here; the night reads it and
-- updates the learned tables below. Nothing learned changes during the day.

CREATE TABLE IF NOT EXISTS night_run (
    id          INTEGER PRIMARY KEY,
    started_at  TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    finished_at TEXT,
    status      TEXT NOT NULL DEFAULT 'running' CHECK (status IN ('running', 'done', 'failed')),
    report      TEXT                          -- JSON summary
);

CREATE TABLE IF NOT EXISTS recall (
    id              INTEGER PRIMARY KEY,
    ts              TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
    conversation_id TEXT,
    username        TEXT,
    agent           TEXT,                     -- logged for analysis; never copied onto blocks
    model           TEXT NOT NULL,
    native_call     INTEGER NOT NULL CHECK (native_call IN (0, 1)),  -- 0: no tool call = no search
    qry             TEXT NOT NULL DEFAULT '',
    q_src           TEXT NOT NULL DEFAULT '' CHECK (q_src IN ('', 'hmp', 'hmv', 'archived')),
    q_when          TEXT NOT NULL DEFAULT '',
    q_what          TEXT NOT NULL DEFAULT '',
    night_run_id    INTEGER REFERENCES night_run(id)   -- set when a night consumed this row
);
CREATE INDEX IF NOT EXISTS idx_recall_pending ON recall(night_run_id);

CREATE TABLE IF NOT EXISTS recall_item (
    recall_id INTEGER NOT NULL REFERENCES recall(id) ON DELETE CASCADE,
    pos       INTEGER NOT NULL,               -- order delivered to the model (excretion order)
    block_id  TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    path      TEXT NOT NULL CHECK (path IN ('semantic', 'table', 'chain')),
    score     REAL,                           -- NULL for table hits (no score)
    anchor    TEXT REFERENCES block(id) ON DELETE SET NULL,  -- block that pulled this one in
    verdict   TEXT CHECK (verdict IN ('used', 'partial', 'waste')),  -- NULL: missing, no judgement
    human     TEXT CHECK (human IN ('up', 'down')),
    PRIMARY KEY (recall_id, pos)
);
CREATE INDEX IF NOT EXISTS idx_recall_item_block ON recall_item(block_id);

-- ── Learned state (night only) — the locked phase-2.5 config ─────────────
-- Feedback keyed by the meaning of the query (key_query = 1), trust hierarchy
-- counters kept apart: c_* = the model's verdicts, h_* = the human's.

CREATE TABLE IF NOT EXISTS cad_fb (
    id       INTEGER PRIMARY KEY,
    qtext    TEXT NOT NULL,
    qvec     BLOB,                            -- query embedding (float32), same embedder as meta.embedder
    block_id TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    w        REAL NOT NULL DEFAULT 0,
    pos      INTEGER NOT NULL DEFAULT 0,
    neg      INTEGER NOT NULL DEFAULT 0,
    c_pos    INTEGER NOT NULL DEFAULT 0,
    c_neg    INTEGER NOT NULL DEFAULT 0,
    h_pos    INTEGER NOT NULL DEFAULT 0,
    h_neg    INTEGER NOT NULL DEFAULT 0,
    last     REAL NOT NULL DEFAULT 0          -- julianday of last use
);
CREATE INDEX IF NOT EXISTS idx_cad_fb_block ON cad_fb(block_id);

CREATE TABLE IF NOT EXISTS cad_qstat (        -- running mean of all queries (centering)
    id     INTEGER PRIMARY KEY CHECK (id = 1),
    n      INTEGER NOT NULL DEFAULT 0,
    sumvec BLOB
);

CREATE TABLE IF NOT EXISTS block_stat (       -- per-block exposure (boredom / saturation)
    block_id TEXT PRIMARY KEY REFERENCES block(id) ON DELETE CASCADE,
    sat      REAL NOT NULL DEFAULT 0,
    sat_t    REAL NOT NULL DEFAULT 0,         -- julianday
    shown    INTEGER NOT NULL DEFAULT 0
);

-- HSP graph: directed, learned, weighted. a -> b = "when a is right, b is ...".
-- Sign of w: + neighbour, - rival (the locked config only applies the negative side).
-- Human lock (h_lock) is derived from h_pos/h_neg; n_pos/n_neg count confirming nights.
CREATE TABLE IF NOT EXISTS edge (
    a       TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    b       TEXT NOT NULL REFERENCES block(id) ON DELETE CASCADE,
    w       REAL NOT NULL DEFAULT 0,
    pos     INTEGER NOT NULL DEFAULT 0,
    neg     INTEGER NOT NULL DEFAULT 0,
    c_pos   INTEGER NOT NULL DEFAULT 0,
    c_neg   INTEGER NOT NULL DEFAULT 0,
    h_pos   INTEGER NOT NULL DEFAULT 0,
    h_neg   INTEGER NOT NULL DEFAULT 0,
    n_pos   INTEGER NOT NULL DEFAULT 0,
    n_neg   INTEGER NOT NULL DEFAULT 0,
    today_d REAL NOT NULL DEFAULT 0,          -- today's confirmations, folded in at night
    last    REAL NOT NULL DEFAULT 0,          -- julianday
    PRIMARY KEY (a, b),
    CHECK (a <> b)
);
CREATE INDEX IF NOT EXISTS idx_edge_b ON edge(b);

INSERT OR IGNORE INTO meta (key, value) VALUES ('schema_version', '3.0-draft');
