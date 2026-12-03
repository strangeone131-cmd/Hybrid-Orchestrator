r"""check_change_log.py - self-check of change_log_service.py, in TEMPORARY folders (your real change log is never
touched: it does not even need to exist).

VERSION 1.0.2  (harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22; 2026-11-28)

Run (from C:\AI\Orchestrator\code):   python check_change_log.py        expect: ALL nn CHECKS PASSED

CHANGELOG
---------
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-28  new (CR 1).
"""

import json
import os
import shutil
import sqlite3
import sys
import tempfile
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import change_log_service as S    # noqa: E402

PASSED, FAILED = [], []


def check(label, ok):
    (PASSED if ok else FAILED).append(label)
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}")


def drop(inbox, name, data, age=60):
    p = inbox / name
    p.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
    old = time.time() - age
    os.utime(p, (old, old))
    return p


def good(cr=1, rows=None, date="2026-11-28"):
    return {"format": 1, "cr": cr, "date": date, "entries": rows or [
        {"file": "run_log.py", "machine": "ZenBook", "requested": "20:27", "oked": "20:40", "changed": "20:42"},
        {"file": "change_log_service.py", "machine": "ZenBook", "requested": "20:27", "oked": "20:40",
         "changed": "20:42 (new)"}]}


def rows(records):
    c = sqlite3.connect(str(records / S.DB_NAME))
    r = c.execute("SELECT change_date, cr, file, machine, requested, oked, changed FROM changes ORDER BY row_id").fetchall()
    c.close()
    return r


def flag_lines(flag_file):
    return flag_file.read_text(encoding="utf-8").splitlines() if flag_file.exists() else []


def main():
    tmp = Path(tempfile.mkdtemp(prefix="check_change_log_"))
    try:
        inbox, records, flag_file = tmp / "inbox", tmp / "records", tmp / "logs" / "CHANGE_LOG_ERROR.txt"
        print("[1] No database: the service makes none and stores nothing")
        records.mkdir()
        inbox.mkdir()
        p = drop(inbox, "CR0001_20261128_2042.json", good())
        res = S.one_pass(inbox, records, flag_file)
        check("drop file waits (NO_DATABASE)", res == {p.name: "NO_DATABASE"} and p.exists())
        check("no database file was created", not (records / S.DB_NAME).exists())
        check("the flag says the database is missing", any("missing" in x for x in flag_lines(flag_file)))
        flag_file.unlink()
        r = S.serve(inbox, tmp / "no_such_records", flag_file, once=True)
        check("records folder missing: the service stops and does not create it",
              r == 4 and not (tmp / "no_such_records").exists() and flag_lines(flag_file))
        flag_file.unlink()

        print("[2] create-db")
        db = S.create_database(records)
        check("empty change log created with tables and triggers", db.exists() and rows(records) == [])
        try:
            S.create_database(records)
            check("create-db refuses to replace an existing log", False)
        except FileExistsError:
            check("create-db refuses to replace an existing log", True)

        print("[3] A good drop file")
        res = S.one_pass(inbox, records, flag_file)
        check("stored", res == {p.name: "STORED"})
        check("drop file deleted after storing", not p.exists())
        check("both rows stored exactly", rows(records) == [
            ("2026-11-28", 1, "run_log.py", "ZenBook", "20:27", "20:40", "20:42"),
            ("2026-11-28", 1, "change_log_service.py", "ZenBook", "20:27", "20:40", "20:42 (new)")])
        check("no flag written", not flag_file.exists())
        conn = S.open_db(records)
        check("fingerprint chain intact", S.verify_chain(conn) is None)

        print("[4] Append-only, inside the database")
        for sql in ("UPDATE changes SET file='x'", "DELETE FROM changes", "UPDATE drop_files SET row_count=9",
                    "DELETE FROM drop_files"):
            try:
                conn.execute(sql)
                check(f"refused: {sql}", False)
            except sqlite3.DatabaseError as e:
                check(f"refused: {sql}", "append-only" in str(e))
        check("still 2 rows", len(rows(records)) == 2)
        conn.close()

        print("[5] Waiting for a file still being written")
        young = drop(inbox, "CR0002_20261128_2050.json", good(2), age=0)
        res = S.one_pass(inbox, records, flag_file)
        check("a file younger than 10 s is left alone", res == {} and young.exists())
        old = time.time() - 60
        os.utime(young, (old, old))
        check("then stored", S.one_pass(inbox, records, flag_file) == {young.name: "STORED"} and len(rows(records)) == 4)

        print("[6] Duplicates")
        again = drop(inbox, "CR0001_20261128_2042.json", good())
        check("the same file again (crash before delete): deleted, nothing added",
              S.one_pass(inbox, records, flag_file) == {again.name: "ALREADY_STORED"} and not again.exists()
              and len(rows(records)) == 4 and not flag_file.exists())
        same_name = drop(inbox, "CR0001_20261128_2042.json", good(rows=[
            {"file": "other.py", "machine": "Pinky", "requested": "21:00", "oked": "21:01", "changed": "21:02"}]))
        check("same name, different content: FAILED, flagged, moved to failed\\",
              S.one_pass(inbox, records, flag_file) == {same_name.name: "FAILED"}
              and (inbox / "failed" / same_name.name).exists() and len(rows(records)) == 4
              and any("already stored" in x for x in flag_lines(flag_file)))
        copy = drop(inbox, "CR0001_20261128_2043.json", json.dumps(good()))
        res = S.one_pass(inbox, records, flag_file)
        check("same content under another name: FAILED", res == {copy.name: "FAILED"} and len(rows(records)) == 4)

        print("[7] Bad drop files: FAILED, flagged, nothing stored")
        bad = {
            "not_a_cr_name.json": json.dumps(good()),
            "CR0003_20261128_2100.json": "{not json",
            "CR0004_20261128_2100.json": json.dumps({**good(4), "extra": 1}),
            "CR0005_20261128_2100.json": json.dumps(good(6)),
            "CR0007_20261128_2100.json": json.dumps(good(7, date="28-11-2026")),
            "CR0008_20261128_2100.json": json.dumps(good(8, rows=[
                {"file": "a.py", "machine": "ZenBook", "requested": "9:5", "oked": "20:40", "changed": "20:42"}])),
            "CR0009_20261128_2100.json": json.dumps(good(9, rows=[
                {"file": "a.py", "machine": "ZenBook", "requested": "20:27", "oked": "-", "changed": "20:42"}])),
            "CR0010_20261128_2100.json": json.dumps(good(10, rows=[
                {"file": "a.py", "machine": "ZenBook", "requested": "20:27", "oked": "20:40"}])),
            "CR0011_20261128_2100.json": json.dumps(good(11, rows=[
                {"file": "a\tb.py", "machine": "ZenBook", "requested": "20:27", "oked": "20:40", "changed": "20:42"}])),
            "CR0012_20261128_2100.json": json.dumps({**good(12), "entries": []}),
        }
        for name, text in bad.items():
            drop(inbox, name, text)
        res = S.one_pass(inbox, records, flag_file)
        check(f"all {len(bad)} bad files FAILED", res == {n: "FAILED" for n in bad})
        check("all moved to failed\\", all(any(f.name.startswith(Path(n).stem) for f in (inbox / "failed").iterdir())
                                          for n in bad))
        check("still 4 rows", len(rows(records)) == 4)
        lines = flag_lines(flag_file)
        check("one flag line per bad file, with the reason", all(any(n in x for x in lines) for n in bad))
        check("a row that was not OKed must be 'not written' (named in the flag)",
              any("not OKed" in x for x in lines))
        ok_not_written = drop(inbox, "CR0013_20261128_2110.json", good(13, rows=[
            {"file": "x.py", "machine": "Pinky", "requested": "21:05", "oked": "-", "changed": "not written"}]))
        check("a refused file is recorded as '-' / 'not written'",
              S.one_pass(inbox, records, flag_file) == {ok_not_written.name: "STORED"}
              and rows(records)[-1] == ("2026-11-28", 13, "x.py", "Pinky", "21:05", "-", "not written"))

        print("[8] Read-back differs: rolled back, tried again, then FAILED - nothing stored")
        conn = S.open_db(records)
        before = len(rows(records))
        calls = []

        def tamper(back):
            calls.append(1)
            return [tuple(list(back[0][:2]) + ["changed!"] + list(back[0][3:]))] + back[1:]
        d = drop(inbox, "CR0014_20261128_2120.json", good(14))
        res = S.process_one(d, conn, records, flag_file, tamper=tamper)
        check("tried twice", len(calls) == 2)
        check("FAILED and moved to failed\\", res == "FAILED" and (inbox / "failed" / d.name).exists())
        check("nothing stored (rolled back both times)", len(rows(records)) == before)
        check("the drop file's name was not recorded either",
              conn.execute("SELECT COUNT(*) FROM drop_files WHERE drop_file=?", (d.name,)).fetchone()[0] == 0)
        calls.clear()

        def tamper_once(back):
            calls.append(1)
            return tamper(back) if len(calls) == 1 else back
        d = drop(inbox, "CR0015_20261128_2130.json", good(15))
        check("differs once, right on the second try: STORED once",
              S.process_one(d, conn, records, flag_file, tamper=tamper_once) == "STORED"
              and len(rows(records)) == before + 2)
        check("chain still intact", S.verify_chain(conn) is None)
        conn.close()

        print("[9] Tampering outside the service is seen")
        raw = sqlite3.connect(str(records / S.DB_NAME))
        raw.execute("DROP TRIGGER no_update_changes")
        raw.execute("UPDATE changes SET machine='Laptop' WHERE row_id=1")
        raw.commit()
        raw.close()
        flag_file.unlink()
        d = drop(inbox, "CR0016_20261128_2140.json", good(16))
        res = S.one_pass(inbox, records, flag_file)
        check("a missing trigger stops storing (NO_DATABASE), the file waits",
              res == {d.name: "NO_DATABASE"} and d.exists())
        check("the flag names the missing trigger", any("no_update_changes" in x for x in flag_lines(flag_file)))
        ro = sqlite3.connect(str(records / S.DB_NAME))
        check("verify finds the changed row (chain broken at row 1)", S.verify_chain(ro) == 1)
        ro.close()
        check("'verify' command reports BROKEN (exit 1)", S.verify(records) == 1)

        print("[10] Only one copy runs")
        records2 = tmp / "records2"
        records2.mkdir()
        lock = S.take_lock(records2)
        check("first copy takes the lock", lock is not None)
        check("a second copy ends at once (exit 3)", S.serve(inbox, records2, flag_file, once=True) == 3)
        lock.close()

        print("[11] show")
        records3 = tmp / "records3"
        S.create_database(records3)
        inbox3 = tmp / "inbox3"
        inbox3.mkdir()
        drop(inbox3, "CR0001_20261128_2042.json", good())
        S.serve(inbox3, records3, flag_file, once=True)
        check("show and verify run (chain intact)", S.show(records3) == 0 and S.verify(records3) == 0)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    print()
    if FAILED:
        print(f"{len(FAILED)} of {len(PASSED) + len(FAILED)} CHECKS FAILED")
        return 1
    print(f"ALL {len(PASSED)} CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
