r"""change_log_service.py - the CHANGE LOG: a silent service that turns drop files into permanent records.

VERSION 1.2.2  (internal names harness -> orchestrator, CR 49; 1.2.1 harness -> orchestrator, CR 48; 1.2.0 records folder renamed to Orchestrator_Records, CR 44; 1.1.0 new folder layout, CR 21; 1.0.0 2026-11-28, the user's design: Claude may only PLACE a log file; a service Claude cannot reach stores
                it permanently, so a record can never be changed or removed afterwards)

How it works
  Claude (or anyone) places one small JSON file per change request in the DROP FOLDER
        C:\AI\Orchestrator\data\logs\change_inbox\   e.g. CR0001_20261128_2036.json
  Every 30 seconds this service looks there. For each drop file that has not changed for 10 seconds:
    1. it reads and checks the file (exact layout, see DROP FILE below); a bad file -> step 6;
    2. it starts a TRANSACTION and adds the rows to the database
        C:\AI\Orchestrator_Records\change_log.db      (a folder that is NEVER connected to Claude);
    3. it reads the rows back inside the transaction and compares them with the file;
    4. same -> COMMIT (now permanent) -> the drop file is deleted. Nothing else happens: no message, no window.
    5. different -> ROLLBACK (nothing was ever stored, so there is nothing to remove) and one more try;
    6. still different, or a bad file -> the file is moved to change_inbox\failed\ and the FLAG is written:
        C:\AI\Orchestrator\data\logs\CHANGE_LOG_ERROR.txt   (one line per problem; the orchestrator shows it in red).
  A database problem (for example the file is locked) writes the flag and leaves the drop file where it is; the next
  pass tries again.
  The service NEVER creates the database (user's decision 2026-11-28: the empty database is made once, by hand or with
  "create-db", and placed in the records folder by the user). If change_log.db is missing, or its tables or append-only
  triggers are gone, nothing is stored, the flag says so, and the drop files wait.

Append-only, enforced inside the database: triggers refuse every UPDATE and DELETE on both tables, so even this
service can only ADD rows. Each row also carries a fingerprint chain (SHA-256 of the previous row's fingerprint + this
row): if a row were ever changed or removed by other means, the chain breaks there ("verify" shows it).
No double entries: the database keeps every drop file's name and fingerprint. The same file again (for example after
a crash between COMMIT and delete) is simply deleted; a DIFFERENT file with a name or content already stored goes to
failed\ with the flag.
Only one copy of the service runs at a time (a lock in the records folder); a second copy ends at once, silently.

DROP FILE (format 1), JSON, nothing more and nothing less:
    {"format": 1, "cr": 1, "date": "2026-11-28",
     "entries": [{"file": "run_log.py", "machine": "ZenBook", "requested": "20:27", "oked": "20:40", "changed": "20:42"}]}
  name      CR<number, 4 or 5 digits>_<YYYYMMDD>_<HHMM>[_<n>].json   (the number must equal "cr")
  file      the file name only;  machine  ZenBook, Pinky or another place by name
  requested HH:MM;  oked  HH:MM, or "-" (not OKed);  changed  HH:MM, "HH:MM (new)" for a new file, or "not written"
  a file that was not OKed must be "not written"

Command line (from C:\AI\Orchestrator\code):
    pythonw change_log_service.py           the service (no window; started by Task Scheduler at log-on)
    python change_log_service.py --once     one pass, then stop (for a test by hand)
    python change_log_service.py show [N]   the last N changes (default 20) - reading only
    python change_log_service.py verify     checks the whole fingerprint chain - reading only
    python change_log_service.py create-db FOLDER
                                            makes a NEW, empty change_log.db in FOLDER (refuses if one exists)
  For the self-check only: --inbox FOLDER --records FOLDER --flag FILE (default: the folders above).
  Standard library only (Python 3.8 or newer).

CHANGELOG
---------
1.2.2  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the internal name HARNESS_ROOT is now ORCHESTRATOR_ROOT (same folder, C:\AI\Orchestrator).
                   No change in what the program does.
1.2.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.2.0  2026-12-03  the RECORDS FOLDER is renamed (CR 44; the project is renamed from "harness" to "orchestrator"):
                   C:\AI\harness_records -> C:\AI\Orchestrator_Records, renamed by the user, still outside the
                   folder connected to Claude. Only the default records folder and the help text changed. From this
                   version on all locations follow that name; folder names in older entries describe their time.
1.1.0  2026-11-29  the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34): C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. The drop folder and the flag file are now in the data folder beside the
                   code folder (code\..\data\logs). The records folder is unchanged: C:\AI\harness_records, outside
                   the harness folder and never connected to Claude. Nothing else changed.
1.0.0  2026-11-28  new.
"""

import datetime
import hashlib
import json
import os
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

SERVICE_VERSION = "1.2.2"
FORMAT = 1
POLL_SECONDS = 30
STABLE_SECONDS = 10           # a drop file must be this old (unchanged) before it is read: never a half-written file
DB_NAME = "change_log.db"
LOCK_NAME = "service.lock"
RECORDS_ERRORS = "service_errors.log"

HERE = Path(__file__).resolve().parent                 # C:\AI\Orchestrator\code
ORCHESTRATOR_ROOT = HERE.parent                        # C:\AI\Orchestrator
AI_ROOT = ORCHESTRATOR_ROOT.parent                          # C:\AI
DEFAULT_INBOX = ORCHESTRATOR_ROOT / "data" / "logs" / "change_inbox"
DEFAULT_RECORDS = AI_ROOT / "Orchestrator_Records"     # outside the code/data folder, never connected to Claude
DEFAULT_FLAG = ORCHESTRATOR_ROOT / "data" / "logs" / "CHANGE_LOG_ERROR.txt"

FIELDS = ("file", "machine", "requested", "oked", "changed")
_NAME = re.compile(r"^CR(\d{4,5})_(\d{8})_(\d{4})(?:_\d{1,3})?\.json$")
_HHMM = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")
_CHANGED = re.compile(r"^(([01]\d|2[0-3]):[0-5]\d( \(new\))?|not written)$")

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS changes (
        row_id      INTEGER PRIMARY KEY AUTOINCREMENT,
        change_date TEXT NOT NULL,
        cr          INTEGER NOT NULL,
        file        TEXT NOT NULL,
        machine     TEXT NOT NULL,
        requested   TEXT NOT NULL,
        oked        TEXT NOT NULL,
        changed     TEXT NOT NULL,
        drop_file   TEXT NOT NULL,
        stored_at   TEXT NOT NULL,
        chain       TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS drop_files (
        drop_file   TEXT PRIMARY KEY,
        sha256      TEXT NOT NULL UNIQUE,
        row_count   INTEGER NOT NULL,
        stored_at   TEXT NOT NULL)""",
]
for _t in ("changes", "drop_files"):
    for _op in ("UPDATE", "DELETE"):
        SCHEMA.append(f"""CREATE TRIGGER IF NOT EXISTS no_{_op.lower()}_{_t} BEFORE {_op} ON {_t}
            BEGIN SELECT RAISE(ABORT, 'the change log is append-only: {_op} refused'); END""")


class BadDrop(Exception):
    """The drop file itself is wrong (layout, values, duplicate): it goes to failed\\ with the flag."""


# ---------------------------------------------------------------------------------------------- small helpers
def _now(fmt: str = "%Y-%m-%d %H:%M:%S") -> str:
    return datetime.datetime.now().strftime(fmt)


def flag(flag_file: Path, records: Path, drop_name: str, reason: str) -> None:
    """The only thing the service ever 'says': one line in the flag file (and the same in the records folder)."""
    line = f"{_now('%Y-%m-%d %H:%M')} | {drop_name} | {reason}\n"
    targets = [flag_file] + ([records / RECORDS_ERRORS] if records.is_dir() else [])   # never creates the records folder
    for target in targets:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            with open(target, "a", encoding="utf-8", newline="\n") as f:
                f.write(line)
        except Exception:
            pass


def chain_value(previous: str, row: Tuple[Any, ...]) -> str:
    """Fingerprint of this row, linked to the one before it: (date, cr, file, machine, requested, oked, changed,
    drop_file)."""
    text = previous + "\n" + "\t".join(str(x) for x in row)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


class NoDatabase(Exception):
    """change_log.db is missing or not as built (tables or append-only triggers gone): nothing is stored."""


REQUIRED_OBJECTS = {("table", "changes"), ("table", "drop_files")} | {
    ("trigger", f"no_{op}_{t}") for t in ("changes", "drop_files") for op in ("update", "delete")}


def create_database(folder: Path) -> Path:
    """Make a NEW, empty change log (tables + append-only triggers). Refuses if one is already there."""
    db = folder / DB_NAME
    if db.exists():
        raise FileExistsError(f"{db} already exists: a change log is never replaced")
    folder.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db), isolation_level=None)
    try:
        for statement in SCHEMA:
            conn.execute(statement)
    finally:
        conn.close()
    return db


def open_db(records: Path) -> sqlite3.Connection:
    """Open the EXISTING change log. The service never makes one: a missing or altered database is a problem to see,
    not something to cover up with a fresh, empty log."""
    db = records / DB_NAME
    if not db.is_file():
        raise NoDatabase(f"{db} is missing: nothing is stored until it is back (drop files wait in the inbox)")
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=rw", uri=True, timeout=10, isolation_level=None)   # never creates a file
    found = {(t, n) for t, n in conn.execute("SELECT type, name FROM sqlite_master WHERE type IN ('table','trigger')")}
    missing = sorted(n for _, n in REQUIRED_OBJECTS - found)
    if missing:
        conn.close()
        raise NoDatabase(f"{db} is not as built (missing: {', '.join(missing)}): nothing is stored")
    return conn


# ---------------------------------------------------------------------------------------------- the drop file
def read_drop(path: Path) -> Tuple[Dict[str, Any], str]:
    """Read and check one drop file. Returns (content, sha256). Raises BadDrop with a plain reason."""
    m = _NAME.match(path.name)
    if not m:
        raise BadDrop("the file name is not CR<number>_<YYYYMMDD>_<HHMM>.json")
    raw = path.read_bytes()
    sha = hashlib.sha256(raw).hexdigest()
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, ValueError) as e:
        raise BadDrop(f"not readable JSON ({e.__class__.__name__})")
    if not isinstance(data, dict) or set(data) != {"format", "cr", "date", "entries"}:
        raise BadDrop("the file must hold exactly: format, cr, date, entries")
    if data["format"] != FORMAT:
        raise BadDrop(f"format must be {FORMAT}")
    cr = data["cr"]
    if not isinstance(cr, int) or isinstance(cr, bool) or not 1 <= cr <= 99999:
        raise BadDrop("cr must be a whole number from 1 to 99999")
    if int(m.group(1)) != cr:
        raise BadDrop(f"the CR number in the file name ({int(m.group(1))}) is not the cr in the file ({cr})")
    try:
        datetime.date.fromisoformat(str(data["date"]))
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", str(data["date"])):
            raise ValueError
    except ValueError:
        raise BadDrop("date must be YYYY-MM-DD")
    entries = data["entries"]
    if not isinstance(entries, list) or not 1 <= len(entries) <= 200:
        raise BadDrop("entries must be a list of 1 to 200 rows")
    for i, e in enumerate(entries, 1):
        if not isinstance(e, dict) or set(e) != set(FIELDS):
            raise BadDrop(f"row {i} must hold exactly: {', '.join(FIELDS)}")
        for k in FIELDS:
            v = e[k]
            if not isinstance(v, str) or not v.strip() or v != v.strip() or len(v) > 200 or any(c in v for c in "\t\r\n"):
                raise BadDrop(f"row {i}: {k} must be plain text on one line (1-200 characters)")
        if not _HHMM.match(e["requested"]):
            raise BadDrop(f"row {i}: requested must be HH:MM")
        if e["oked"] != "-" and not _HHMM.match(e["oked"]):
            raise BadDrop(f"row {i}: oked must be HH:MM or -")
        if not _CHANGED.match(e["changed"]):
            raise BadDrop(f"row {i}: changed must be HH:MM, 'HH:MM (new)' or 'not written'")
        if e["oked"] == "-" and e["changed"] != "not written":
            raise BadDrop(f"row {i}: {e['file']} was not OKed, so changed must be 'not written'")
    return data, sha


def rows_of(data: Dict[str, Any], drop_name: str) -> List[Tuple[Any, ...]]:
    return [(data["date"], data["cr"]) + tuple(e[k] for k in FIELDS) + (drop_name,) for e in data["entries"]]


def last_chain(conn: sqlite3.Connection) -> str:
    row = conn.execute("SELECT chain FROM changes ORDER BY row_id DESC LIMIT 1").fetchone()
    return row[0] if row else ""


def store(conn: sqlite3.Connection, data: Dict[str, Any], sha: str, drop_name: str, tamper=None) -> bool:
    """One transaction: add the rows, read them back, compare. True = committed; False = rolled back (nothing kept).
    'tamper' is only for the self-check (changes the read-back to prove that a difference is caught)."""
    rows = rows_of(data, drop_name)
    conn.execute("BEGIN IMMEDIATE")
    try:
        prev = last_chain(conn)
        stamp = _now()
        expected = []
        for r in rows:
            prev = chain_value(prev, r)
            conn.execute("INSERT INTO changes (change_date, cr, file, machine, requested, oked, changed, drop_file, "
                         "stored_at, chain) VALUES (?,?,?,?,?,?,?,?,?,?)", r + (stamp, prev))
            expected.append(r + (prev,))
        conn.execute("INSERT INTO drop_files (drop_file, sha256, row_count, stored_at) VALUES (?,?,?,?)",
                     (drop_name, sha, len(rows), stamp))
        back = [tuple(x) for x in conn.execute(
            "SELECT change_date, cr, file, machine, requested, oked, changed, drop_file, chain FROM changes "
            "WHERE drop_file = ? ORDER BY row_id", (drop_name,)).fetchall()]
        if tamper:
            back = tamper(back)
        if back != expected:
            conn.execute("ROLLBACK")
            return False
        conn.execute("COMMIT")
        return True
    except BaseException:
        try:
            conn.execute("ROLLBACK")
        except Exception:
            pass
        raise


def verify_chain(conn: sqlite3.Connection) -> Optional[int]:
    """None = the whole chain is intact; else the row_id where it breaks."""
    prev = ""
    for row in conn.execute("SELECT row_id, change_date, cr, file, machine, requested, oked, changed, drop_file, "
                            "chain FROM changes ORDER BY row_id"):
        prev = chain_value(prev, tuple(row[1:9]))
        if prev != row[9]:
            return row[0]
    return None


def _move_to_failed(path: Path) -> None:
    failed = path.parent / "failed"
    failed.mkdir(exist_ok=True)
    target = failed / path.name
    n = 2
    while target.exists():
        target = failed / f"{path.stem}_{n}{path.suffix}"
        n += 1
    path.replace(target)


# ---------------------------------------------------------------------------------------------- one pass
def process_one(path: Path, conn: sqlite3.Connection, records: Path, flag_file: Path, tamper=None) -> str:
    """Handle one drop file. Returns what happened: STORED, ALREADY_STORED, FAILED, DB_PROBLEM."""
    name = path.name
    try:
        data, sha = read_drop(path)
        known = conn.execute("SELECT drop_file, sha256 FROM drop_files WHERE drop_file = ? OR sha256 = ?",
                             (name, sha)).fetchall()
        if known:
            if any(k[0] == name and k[1] == sha for k in known):
                path.unlink()                           # stored before (e.g. a crash before the delete): done
                return "ALREADY_STORED"
            raise BadDrop(f"already stored as {known[0][0]} with different content or name")
        for _ in range(2):                              # one more try if the read-back differs
            if store(conn, data, sha, name, tamper):
                break
        else:
            raise BadDrop("the rows read back from the database differed from the file twice: nothing was stored")
        broken = verify_chain(conn)                     # after the commit: the whole chain must still hold
        if broken is not None:
            flag(flag_file, records, name, f"stored, but the fingerprint chain is broken at row {broken}")
        path.unlink()
        return "STORED"
    except BadDrop as e:
        flag(flag_file, records, name, str(e))
        try:
            _move_to_failed(path)
        except Exception as e2:
            flag(flag_file, records, name, f"could not move it to failed\\: {e2}")
        return "FAILED"
    except sqlite3.Error as e:
        flag(flag_file, records, name, f"database problem ({e}); the file stays in the inbox and is tried again")
        return "DB_PROBLEM"


def one_pass(inbox: Path, records: Path, flag_file: Path, stable: float = STABLE_SECONDS) -> Dict[str, str]:
    inbox.mkdir(parents=True, exist_ok=True)
    results: Dict[str, str] = {}
    candidates = []
    for p in sorted(inbox.iterdir()):
        if p.is_file() and not p.name.startswith("."):
            try:
                st = p.stat()
            except OSError:
                continue
            if time.time() - st.st_mtime >= stable:
                candidates.append((p, st.st_size, st.st_mtime))
    if not candidates:
        return results
    time.sleep(1)                                       # still the same size and time? then it is complete
    try:
        conn = open_db(records)
    except NoDatabase as e:
        flag(flag_file, records, "(service)", str(e))
        return {p.name: "NO_DATABASE" for p, _, _ in candidates}
    try:
        for p, size, mtime in candidates:
            try:
                st = p.stat()
            except OSError:
                continue
            if (st.st_size, st.st_mtime) != (size, mtime):
                continue
            results[p.name] = process_one(p, conn, records, flag_file)
    finally:
        conn.close()
    return results


# ---------------------------------------------------------------------------------------------- one copy only
def take_lock(records: Path):
    """Returns an open lock file, or None if another copy of the service already holds it."""
    if not records.is_dir():
        return None
    f = open(records / LOCK_NAME, "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()
        return None


def serve(inbox: Path, records: Path, flag_file: Path, once: bool = False) -> int:
    if not records.is_dir():
        flag(flag_file, records, "(service)", f"the records folder {records} does not exist: the service stopped")
        return 4
    lock = take_lock(records)
    if lock is None:
        return 3                                        # another copy is running: end silently
    try:
        while True:
            try:
                one_pass(inbox, records, flag_file)
            except Exception as e:                      # never die silently: say it, then go on
                flag(flag_file, records, "(service)", f"unexpected problem: {e.__class__.__name__}: {e}")
            if once:
                return 0
            time.sleep(POLL_SECONDS)
    finally:
        lock.close()


# ---------------------------------------------------------------------------------------------- reading only
def show(records: Path, n: int = 20) -> int:
    db = records / DB_NAME
    if not db.exists():
        print(f"No change log yet ({db}).")
        return 0
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    rows = conn.execute("SELECT change_date, cr, file, machine, requested, oked, changed FROM changes "
                        "ORDER BY row_id DESC LIMIT ?", (n,)).fetchall()[::-1]
    total = conn.execute("SELECT COUNT(*) FROM changes").fetchone()[0]
    broken = verify_chain(conn)
    conn.close()
    head = ("Date", "CR", "File", "Machine", "Requested", "OKed", "Changed")
    table = [head] + [tuple(str(x) for x in r) for r in rows]
    widths = [max(len(r[i]) for r in table) for i in range(len(head))]
    for i, r in enumerate(table):
        print("  ".join(c.ljust(widths[j]) for j, c in enumerate(r)))
        if i == 0:
            print("  ".join("-" * w for w in widths))
    print(f"\n{len(rows)} of {total} changes shown. Fingerprint chain: "
          + ("intact." if broken is None else f"BROKEN at row {broken}."))
    return 0 if broken is None else 1


def verify(records: Path) -> int:
    db = records / DB_NAME
    if not db.exists():
        print(f"No change log yet ({db}).")
        return 0
    conn = sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True)
    total = conn.execute("SELECT COUNT(*) FROM changes").fetchone()[0]
    broken = verify_chain(conn)
    conn.close()
    print(f"{total} changes; fingerprint chain " + ("INTACT." if broken is None else f"BROKEN at row {broken}."))
    return 0 if broken is None else 1


def main(argv: List[str]) -> int:
    args = list(argv)

    def option(name: str, default: Path) -> Path:
        if name in args:
            i = args.index(name)
            value = Path(args[i + 1])
            del args[i:i + 2]
            return value
        return default

    inbox = option("--inbox", DEFAULT_INBOX)
    records = option("--records", DEFAULT_RECORDS)
    flag_file = option("--flag", DEFAULT_FLAG)
    once = "--once" in args
    if once:
        args.remove("--once")
    if args and args[0] == "show":
        return show(records, int(args[1]) if len(args) > 1 else 20)
    if args and args[0] == "verify":
        return verify(records)
    if args and args[0] == "create-db" and len(args) == 2:
        try:
            print(f"Created the empty change log {create_database(Path(args[1]))}")
            return 0
        except FileExistsError as e:
            print(e)
            return 1
    if args:
        print(__doc__)
        return 2
    return serve(inbox, records, flag_file, once)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
