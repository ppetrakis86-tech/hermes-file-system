"""Checks for the v3 schema draft: guards, the queries the bridge needs, per-row deletes.

Runs on an in-memory SQLite with neutral demo vocabulary. Standard library only.
    py -3.11 test_schema.py
"""
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
FAILS = []


def check(name, cond):
    print(("  ok   " if cond else "  FAIL ") + name)
    if not cond:
        FAILS.append(name)


def raises(con, sql, args=()):
    try:
        con.execute(sql, args)
        return False
    except sqlite3.IntegrityError:
        return True


def build():
    con = sqlite3.connect(":memory:")
    con.executescript((HERE / "memory.sql").read_text(encoding="utf-8"))
    con.executescript("""
        INSERT INTO drawer VALUES ('library',0,'shared knowledge'),('projects',0,'work data'),
                                  ('agent_a',1,'chats of agent A'),('agent_b',1,'chats of agent B');
        INSERT INTO agent VALUES ('agent_a',NULL),('agent_b',NULL);
        INSERT INTO role VALUES ('admin',NULL),('trusted',NULL),('guest',NULL);
        INSERT INTO agent_drawer VALUES ('agent_a','library'),('agent_a','agent_a'),
                                        ('agent_b','library'),('agent_b','agent_b'),('agent_b','projects');
        INSERT INTO role_drawer VALUES ('admin','library',0),('admin','projects',0),('admin','agent_a',0),
                                       ('admin','agent_b',0),('trusted','library',0),('trusted','agent_a',0),
                                       ('trusted','agent_b',0),('guest','agent_a',1);
        INSERT INTO universe VALUES ('demo',NULL),('real',NULL);
        INSERT INTO tag VALUES ('protagonist','role','character'),('episode','structure','plot'),
                               ('concept','structure','theory'),('meta','structure','theory'),
                               ('series1','series',NULL);
    """)
    return con


B = ("INSERT INTO block (id,type,subtype,universe,drawer,owner,title,content,source,"
     "date_from,date_to,conversation_id,turn,chain_id,chain_pos) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


def seed(con):
    rows = [
        ("V1", "hmv", "character", "demo", "library", None, "Hero", "lore text", "vault",
         "2026-07-01", "2026-07-01", None, None, None, None),
        ("R1", "hmp_raw", None, "real", "agent_a", "alice", "", "[user]: hi [agent]: hi", "chat",
         "2026-12-16", "2026-12-16", "c1", 1, "c1-t1", 0),
        ("R2", "hmp_raw", None, "real", "agent_a", "alice", "", "[user]: more [agent]: ok", "chat",
         "2026-12-16", "2026-12-16", "c1", 2, "c1-t1", 1),
        ("R3", "hmp_raw", None, "real", "agent_a", "bob", "", "[user]: bob talks", "chat",
         "2026-11-15", "2026-11-15", "c2", 1, None, None),
        ("R4", "hmp_raw", None, "real", "agent_b", "alice", "", "[user]: other agent", "chat",
         "2026-12-16", "2026-12-16", "c3", 1, None, None),
        ("P1", "hmv", "project", "real", "projects", None, "Work", "project notes", "manual",
         "2026-10-01", "2026-10-01", None, None, None, None),
        ("S1", "hmp_summary", None, "real", "agent_a", "alice", "", "summary of R1-R2", "night",
         "2026-12-16", "2026-12-16", "c1", None, None, None),
    ]
    con.executemany(B, rows)
    con.executemany("INSERT INTO link (src,dst,kind) VALUES (?,?,?)",
                    [("S1", "R1", "summarizes"), ("S1", "R2", "summarizes"), ("R2", "V1", "refs")])
    con.executemany("INSERT INTO pin (block_id,who,mark,emotion,level,date) VALUES (?,?,?,?,?,?)",
                    [("R1", "user", "tag", "anger", 5, "2026-12-16"),
                     ("R2", "agent", "tag", "sadness", 4, "2026-12-16"),
                     ("R3", "user", "tag", "anger", 5, "2026-11-15")])


VISIBLE = """
SELECT b.id FROM block b
WHERE b.active = 1
  AND b.drawer IN (SELECT drawer FROM role_drawer WHERE role = :role)
  AND (:agent IS NULL OR b.drawer IN (SELECT drawer FROM agent_drawer WHERE agent = :agent))
  AND (NOT EXISTS (SELECT 1 FROM role_drawer rd WHERE rd.role = :role AND rd.drawer = b.drawer AND rd.own_only = 1)
       OR b.owner = :user)
ORDER BY b.id
"""


def visible(con, role, agent, user):
    return [r[0] for r in con.execute(VISIBLE, {"role": role, "agent": agent, "user": user})]


def main():
    con = build()
    seed(con)

    print("guards")
    check("hmp in agent drawer without owner is refused",
          raises(con, B, ("X1", "hmp_raw", None, None, "agent_a", None, "", "x", "chat",
                          "2026-12-17", "2026-12-17", "c9", 1, None, None)))
    check("hmp without conversation_id is refused",
          raises(con, B, ("X2", "hmp_raw", None, None, "library", None, "", "x", "chat",
                          "2026-12-17", "2026-12-17", None, 1, None, None)))
    check("date_to before date_from is refused",
          raises(con, B, ("X3", "hmv", None, None, "library", None, "", "x", "vault",
                          "2026-12-17", "2026-12-01", None, None, None, None)))
    check("bad date text is refused",
          raises(con, B, ("X4", "hmv", None, None, "library", None, "", "x", "vault",
                          "17/12/2026", "17/12/2026", None, None, None, None)))
    check("chain_id without chain_pos is refused",
          raises(con, B, ("X5", "hmv", None, None, "library", None, "", "x", "vault",
                          "2026-12-17", "2026-12-17", None, None, "ch", None)))
    check("unknown drawer is refused (foreign key)",
          raises(con, B, ("X6", "hmv", None, None, "nowhere", None, "", "x", "vault",
                          "2026-12-17", "2026-12-17", None, None, None, None)))
    con.executemany("INSERT INTO block_tag VALUES ('V1', ?)",
                    [("protagonist",), ("episode",), ("concept",), ("meta",)])
    check("fifth tag is refused", raises(con, "INSERT INTO block_tag VALUES ('V1','series1')"))
    check("tag outside the vocabulary is refused",
          raises(con, "INSERT INTO block_tag VALUES ('P1','made_up')"))
    check("pin tag at level 3 is refused",
          raises(con, "INSERT INTO pin (block_id,who,mark,emotion,level,date) VALUES ('R1','user','tag','joy',3,'2026-12-16')"))
    check("emotion outside the 10 is refused",
          raises(con, "INSERT INTO pin (block_id,who,mark,emotion,level,date) VALUES ('R1','user','tag','curiosity',4,'2026-12-16')"))
    check("auto-resolving a level 5 is refused",
          raises(con, "UPDATE pin SET resolved_at='2026-12-17', resolved_by='auto' WHERE block_id='R1'"))
    check("excretion value outside used/partial/waste is refused",
          raises(con, "INSERT INTO recall (model,native_call) VALUES ('m',1)") is False and
          raises(con, "INSERT INTO recall_item VALUES (1,0,'V1','semantic',55.0,NULL,'good',NULL)"))

    print("visibility (role AND agent drawer AND own chat)")
    check("admin talking to agent_a: library + agent_a, not agent_b or projects",
          visible(con, "admin", "agent_a", "alice") == ["R1", "R2", "R3", "S1", "V1"])
    check("admin talking to agent_b: library + agent_b + projects",
          visible(con, "admin", "agent_b", "alice") == ["P1", "R4", "V1"])
    check("guest bob talking to agent_a: only his own chat",
          visible(con, "guest", "agent_a", "bob") == ["R3"])
    check("no agent (scripts): everything the role allows",
          len(visible(con, "admin", None, "alice")) == 7)
    con.execute("UPDATE block SET active = 0 WHERE id = 'R3'")
    check("deactivated block disappears", "R3" not in visible(con, "admin", "agent_a", "alice"))
    con.execute("UPDATE block SET active = 1 WHERE id = 'R3'")

    print("table retrieval (WHAT / WHEN)")
    upset = [r[0] for r in con.execute(
        "SELECT block_id FROM pin WHERE emotion='anger' AND level=5 AND resolved_at IS NULL ORDER BY date")]
    check("'have I ever made you angry?' finds the open level-5 rows", upset == ["R3", "R1"])
    yday = [r[0] for r in con.execute(
        "SELECT DISTINCT block_id FROM pin WHERE date BETWEEN date(:t,'-1 day') AND date(:t,'-1 day')",
        {"t": "2026-12-17"})]
    check("'yesterday' (-1..-1) finds yesterday's rows", sorted(yday) == ["R1", "R2"])
    month = [r[0] for r in con.execute(
        "SELECT block_id FROM pin WHERE date BETWEEN date(:t,'-40 day') AND date(:t,'-25 day')",
        {"t": "2026-12-17"})]
    check("'a month ago' (-40..-25) finds the November row", month == ["R3"])

    print("chains and stages")
    chain = [r[0] for r in con.execute(
        "SELECT id FROM block WHERE chain_id=(SELECT chain_id FROM block WHERE id='R2') ORDER BY chain_pos")]
    check("chain of R2 comes back in order", chain == ["R1", "R2"])
    covered = [r[0] for r in con.execute("SELECT dst FROM link WHERE src='S1' AND kind='summarizes' ORDER BY dst")]
    check("summary knows the raw blocks it covers", covered == ["R1", "R2"])
    counts = dict(con.execute("SELECT type, COUNT(*) FROM block WHERE active=1 GROUP BY type"))
    check("stage counts by type", counts.get("hmp_raw") == 4 and counts.get("hmp_summary") == 1)

    print("per-row deletes (the old trigger bug)")
    con.executemany("INSERT INTO edge (a,b,w) VALUES (?,?,?)",
                    [("R1", "R2", 0.5), ("V1", "P1", -0.3), ("R3", "V1", -0.2)])
    con.execute("INSERT INTO cad_fb (qtext,block_id,w) VALUES ('q','V1',0.4)")
    con.execute("INSERT INTO cad_fb (qtext,block_id,w) VALUES ('q','R4',0.1)")
    con.execute("DELETE FROM block WHERE id = 'R4'")
    check("deleting one block keeps the other blocks' feedback",
          con.execute("SELECT COUNT(*) FROM cad_fb").fetchone()[0] == 1)
    check("deleting one block keeps unrelated edges",
          con.execute("SELECT COUNT(*) FROM edge").fetchone()[0] == 3)
    con.execute("DELETE FROM block WHERE id = 'R3'")
    check("edges and pins of the deleted block go with it",
          con.execute("SELECT COUNT(*) FROM edge WHERE a='R3' OR b='R3'").fetchone()[0] == 0
          and con.execute("SELECT COUNT(*) FROM pin WHERE block_id='R3'").fetchone()[0] == 0)

    print("auth file")
    a = sqlite3.connect(":memory:")
    a.executescript((HERE / "auth.sql").read_text(encoding="utf-8"))
    tables = {r[0] for r in a.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    check("auth has users, secrets, audit_log", {"users", "secrets", "audit_log"} <= tables)

    print()
    print(f"{'ALL OK' if not FAILS else str(len(FAILS)) + ' FAILED'} - sqlite {sqlite3.sqlite_version}")
    sys.exit(1 if FAILS else 0)


if __name__ == "__main__":
    main()
