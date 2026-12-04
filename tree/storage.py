r"""tree/storage.py - TREE STORAGE: the nodes, the class registry and the dependency map of one project (phase 3).

VERSION 1.0.0  (2026-12-04, CR 55; roadmap.md sections 39.3, 39.5 and 39.9)

What it is
  Every project planned as a tree gets ONE SQLite file in the data folder:
      data\projects\<project>\tree.db           (DATA - never in code\; permanent project data)
  It is separate from conductor_control.db on purpose: the running orchestrator's database does not change.

  Tables
    nodes     one row per node: id, parent (the parent pointer), level, kind, status, the node itself as JSON
              (the node form, engine\schemas\node.json, checked on every save), tries, problems seen, times
    registry  every class (later also methods) with its ONE OWNER node - strong code ownership
    needs     the dependency map: node X uses name Y. users_of(Y) answers "if Y changes, who is affected?"
    events    every station call and decision, in order (what happened, which model, the reason code). Together
              with the node statuses this is what a resume after a crash starts from.
    meta      the layout version, the project name, the design document's name and hash

  Node statuses (where a node is on the line)
    NEW         made by a split, waiting for Specify
    SPECIFIED   filled in by Specify and passed the code inspection; waiting for the checker
    RESPECIFY   the checker (or the parent route) sent it back to Specify, with the problem
    PASSED      signed off by a model other than its maker
    SPLIT_DONE  (branch) its children exist
    ESCALATED   waits for the user (reason code in the events); nothing more happens to it by itself
    WAITS_DEEPER a branch below the two levels of phase 4 (split further from phase 7)

CHANGELOG
---------
1.0.0  2026-12-04  new (CR 55): phase 3 of the tree redesign.
"""

import json
import sqlite3
import hashlib
import datetime
import contextlib
from pathlib import Path
from typing import Any, Dict, Iterator, List, Optional

from engine import schemas

LAYOUT_VERSION = "1"
STATUSES = ("NEW", "SPECIFIED", "RESPECIFY", "PASSED", "SPLIT_DONE", "ESCALATED", "WAITS_DEEPER")

_LAYOUT = """
CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS nodes (
    id TEXT PRIMARY KEY, parent TEXT, level INTEGER NOT NULL, kind TEXT NOT NULL, status TEXT NOT NULL,
    content TEXT NOT NULL, tries INTEGER NOT NULL DEFAULT 0, problems TEXT NOT NULL DEFAULT '[]',
    created TEXT NOT NULL, updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS registry (
    name TEXT PRIMARY KEY, kind TEXT NOT NULL, owner TEXT NOT NULL, signature TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS needs (node TEXT NOT NULL, name TEXT NOT NULL, PRIMARY KEY (node, name));
CREATE TABLE IF NOT EXISTS events (
    n INTEGER PRIMARY KEY AUTOINCREMENT, time TEXT NOT NULL, node TEXT NOT NULL, station TEXT NOT NULL,
    model TEXT NOT NULL DEFAULT '', outcome TEXT NOT NULL, reason_code TEXT NOT NULL DEFAULT '',
    detail TEXT NOT NULL DEFAULT '');
"""


class TreeError(Exception):
    """A refused change. kind is a reason code (engine/reason_codes.py) or STORAGE."""

    def __init__(self, kind: str, message: str):
        super().__init__(f"{kind}: {message}")
        self.kind = kind
        self.message = message


def _now() -> str:
    return datetime.datetime.now().isoformat(timespec="seconds")


def key(name: str) -> str:
    """How names are compared (contracts, registry): case and spaces do not count."""
    return "".join(str(name or "").split()).lower()


class TreeStore:
    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.node_form = schemas.load("node")
        with self._db() as db:
            db.executescript(_LAYOUT)
            db.execute("INSERT OR IGNORE INTO meta VALUES ('layout_version', ?)", (LAYOUT_VERSION,))

    @contextlib.contextmanager
    def _db(self) -> Iterator[sqlite3.Connection]:
        """One connection per job, always closed (Windows cannot move or delete an open file)."""
        db = sqlite3.connect(str(self.path), timeout=10)
        db.row_factory = sqlite3.Row
        try:
            with db:                      # commit on success, roll back on an error
                yield db
        finally:
            db.close()

    # ---------------------------------------------------------------- meta
    def set_meta(self, name: str, value: str) -> None:
        with self._db() as db:
            db.execute("INSERT OR REPLACE INTO meta VALUES (?, ?)", (name, str(value)))

    def meta(self, name: str) -> str:
        with self._db() as db:
            row = db.execute("SELECT value FROM meta WHERE key = ?", (name,)).fetchone()
        return row["value"] if row else ""

    def set_design(self, name: str, text: str) -> None:
        self.set_meta("design_document", name)
        self.set_meta("design_sha256", hashlib.sha256(text.encode("utf-8")).hexdigest())

    # ---------------------------------------------------------------- nodes
    def _check_form(self, node: Dict[str, Any]) -> None:
        problems = schemas.validate(node, self.node_form, "node")
        if problems:
            raise TreeError("BAD_FORM", "; ".join(problems))

    def add_node(self, node: Dict[str, Any], status: str = "NEW") -> None:
        self._check_form(node)
        if status not in STATUSES:
            raise TreeError("STORAGE", f"unknown status {status}")
        with self._db() as db:
            if db.execute("SELECT 1 FROM nodes WHERE id = ?", (node["id"],)).fetchone():
                raise TreeError("STORAGE", f"a node {node['id']} already exists")
            if node["parent"] is not None and not db.execute("SELECT 1 FROM nodes WHERE id = ?",
                                                             (node["parent"],)).fetchone():
                raise TreeError("STORAGE", f"node {node['id']}: its parent {node['parent']} does not exist")
            now = _now()
            db.execute("INSERT INTO nodes (id, parent, level, kind, status, content, created, updated) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                       (node["id"], node["parent"], node["level"], node["kind"], status,
                        json.dumps(node, ensure_ascii=False), now, now))

    def save_node(self, node: Dict[str, Any]) -> None:
        """Replace a node's content (same id, same parent, same level)."""
        self._check_form(node)
        with self._db() as db:
            old = db.execute("SELECT parent, level FROM nodes WHERE id = ?", (node["id"],)).fetchone()
            if not old:
                raise TreeError("STORAGE", f"no node {node['id']}")
            if old["parent"] != node["parent"] or old["level"] != node["level"]:
                raise TreeError("STORAGE", f"node {node['id']}: parent and level cannot change")
            db.execute("UPDATE nodes SET kind = ?, content = ?, updated = ? WHERE id = ?",
                       (node["kind"], json.dumps(node, ensure_ascii=False), _now(), node["id"]))

    def node(self, node_id: str) -> Dict[str, Any]:
        with self._db() as db:
            row = db.execute("SELECT content FROM nodes WHERE id = ?", (node_id,)).fetchone()
        if not row:
            raise TreeError("STORAGE", f"no node {node_id}")
        return json.loads(row["content"])

    def row(self, node_id: str) -> Dict[str, Any]:
        """The bookkeeping of one node: status, tries, problems."""
        with self._db() as db:
            r = db.execute("SELECT id, status, tries, problems FROM nodes WHERE id = ?", (node_id,)).fetchone()
        if not r:
            raise TreeError("STORAGE", f"no node {node_id}")
        return {"id": r["id"], "status": r["status"], "tries": r["tries"], "problems": json.loads(r["problems"])}

    def children(self, node_id: str) -> List[Dict[str, Any]]:
        with self._db() as db:
            rows = db.execute("SELECT content FROM nodes WHERE parent = ? ORDER BY rowid", (node_id,)).fetchall()
        return [json.loads(r["content"]) for r in rows]

    def root(self) -> Optional[Dict[str, Any]]:
        with self._db() as db:
            row = db.execute("SELECT content FROM nodes WHERE parent IS NULL").fetchone()
        return json.loads(row["content"]) if row else None

    def ids_with_status(self, status: str, level: Optional[int] = None) -> List[str]:
        sql, args = "SELECT id FROM nodes WHERE status = ?", [status]
        if level is not None:
            sql, args = sql + " AND level = ?", args + [level]
        with self._db() as db:
            return [r["id"] for r in db.execute(sql + " ORDER BY rowid", args).fetchall()]

    def set_status(self, node_id: str, status: str) -> None:
        if status not in STATUSES:
            raise TreeError("STORAGE", f"unknown status {status}")
        with self._db() as db:
            db.execute("UPDATE nodes SET status = ?, updated = ? WHERE id = ?", (status, _now(), node_id))

    def count_try(self, node_id: str, problem: str = "") -> int:
        """One more try for this node (and the problem that caused it, if any). Returns the new count."""
        with self._db() as db:
            r = db.execute("SELECT tries, problems FROM nodes WHERE id = ?", (node_id,)).fetchone()
            problems = json.loads(r["problems"])
            if problem:
                problems.append(problem)
            db.execute("UPDATE nodes SET tries = ?, problems = ?, updated = ? WHERE id = ?",
                       (r["tries"] + 1, json.dumps(problems, ensure_ascii=False), _now(), node_id))
            return r["tries"] + 1

    def remove_children(self, node_id: str) -> None:
        """Before a parent is split again: its children, their registry entries and needs go."""
        with self._db() as db:
            kids = [r["id"] for r in db.execute("SELECT id FROM nodes WHERE parent = ?", (node_id,)).fetchall()]
            for k in kids:
                db.execute("DELETE FROM registry WHERE owner = ?", (k,))
                db.execute("DELETE FROM needs WHERE node = ?", (k,))
                db.execute("DELETE FROM nodes WHERE id = ?", (k,))

    # ---------------------------------------------------------------- registry (strong code ownership)
    def register(self, name: str, owner: str, kind: str = "class", signature: str = "") -> None:
        """Give a class its owner. Another owner already having it is refused (DUPLICATE_CLASS)."""
        with self._db() as db:
            for r in db.execute("SELECT name, owner FROM registry").fetchall():
                if key(r["name"]) == key(name):
                    if r["owner"] == owner:
                        return
                    raise TreeError("DUPLICATE_CLASS", f"{name} already exists, owned by {r['owner']}")
            db.execute("INSERT INTO registry VALUES (?, ?, ?, ?)", (name, kind, owner, signature))

    def owner_of(self, name: str) -> str:
        with self._db() as db:
            for r in db.execute("SELECT name, owner FROM registry").fetchall():
                if key(r["name"]) == key(name):
                    return r["owner"]
        return ""

    def check_owner(self, node_id: str, name: str) -> None:
        """A node may change only what it owns (NOT_OWNER)."""
        owner = self.owner_of(name)
        if owner and owner != node_id:
            raise TreeError("NOT_OWNER", f"{node_id} may not change {name}: its owner is {owner}")

    def registry_summary(self, max_chars: int = 600) -> str:
        """The short registry text a station sees (never the whole project)."""
        with self._db() as db:
            rows = db.execute("SELECT name, owner FROM registry ORDER BY name").fetchall()
        text = "; ".join(f"{r['name']} (owner {r['owner']})" for r in rows) or "(no classes yet)"
        return text if len(text) <= max_chars else text[: max_chars - 15] + " ... (more)"

    # ---------------------------------------------------------------- dependency map
    def set_needs(self, node_id: str, names: List[str]) -> None:
        with self._db() as db:
            db.execute("DELETE FROM needs WHERE node = ?", (node_id,))
            for n in names:
                db.execute("INSERT OR IGNORE INTO needs VALUES (?, ?)", (node_id, n))

    def users_of(self, name: str) -> List[str]:
        """Every node that uses this name (the ripple list of a change order)."""
        with self._db() as db:
            rows = db.execute("SELECT node, name FROM needs ORDER BY node").fetchall()
        return [r["node"] for r in rows if key(r["name"]) == key(name)]

    # ---------------------------------------------------------------- events
    def log(self, node_id: str, station: str, outcome: str, model: str = "", reason_code: str = "",
            detail: str = "") -> None:
        with self._db() as db:
            db.execute("INSERT INTO events (time, node, station, model, outcome, reason_code, detail) "
                       "VALUES (?, ?, ?, ?, ?, ?, ?)", (_now(), node_id, station, model, outcome, reason_code,
                                                         str(detail)[:2000]))

    def events(self) -> List[Dict[str, Any]]:
        with self._db() as db:
            return [dict(r) for r in db.execute("SELECT * FROM events ORDER BY n").fetchall()]
