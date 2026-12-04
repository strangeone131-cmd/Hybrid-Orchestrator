"""check_milestone1.py - self-check for conductor_config.py and database_manager.py

VERSION 1.0.4 (model profiles, CR 53; 1.0.3 internal names harness -> orchestrator, CR 49; 1.0.2 CR 38: Pinky addresses from the private settings file; 1.0.1 milestone 1)

What it does: runs about 60 small tests against the settings file and the database
file. It works in a TEMPORARY folder that is deleted afterwards, so it never touches
your real database, projects or backups.

How to run (from the folder that holds the three files):
    python check_milestone1.py

At the end you get either "ALL n CHECKS PASSED" or a list of what failed.

CHANGELOG
---------
1.0.4  2026-12-04  CR 53 (model profiles, conductor_config 2.11.0): the out-of-date PINKY_NUM_CTX (8192) is gone; the
                   check now asks that the coder's window (CODER_NUM_CTX) comes from the coder profile in
                   data\model_profiles.json and that the advisor model comes from the advisor profile.
1.0.3  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   uses ORCHESTRATOR_PRIVATE_SETTINGS (conductor_config 2.10.2).
                   No change in what the program does.
1.0.2  2026-12-01  CR 38: Pinky's addresses are private data (conductor_config 2.9.0 reads them from
                   data\\private_settings.json). This check no longer contains the real addresses: it writes a test
                   file with made-up example addresses (192.0.2.1, 198.51.100.1 - reserved for examples, they never
                   exist), points HARNESS_PRIVATE_SETTINGS at it and checks they are read in order. New checks: a
                   missing, broken or empty private settings file gives a plain error; no file in the code folder
                   contains an address from the REAL private settings file (skipped if that file does not exist).
1.0.1  2026-11-26  only change: every run is also written to the logs folder (one dated file per run + run_history.log; run_log.py).
1.0.0  2026-11-24  new.
"""

import os
import sys
import json
import sqlite3
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

results = []


def check(name, condition, detail=""):
    results.append((name, bool(condition), detail))
    print(("  PASS  " if condition else "  FAIL  ") + name + (f"   [{detail}]" if (detail and not condition) else ""))


def expect_error(name, func, error_type=Exception, must_contain=""):
    try:
        func()
    except error_type as e:
        ok = must_contain.lower() in str(e).lower()
        check(name, ok, f"error text was: {e}")
        return
    except Exception as e:
        check(name, False, f"wrong kind of error: {type(e).__name__}: {e}")
        return
    check(name, False, "no error was raised")


def main():
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        os.environ["PINKY_WORKSPACE_ROOT"] = tmp
        print(f"Testing in a temporary folder: {tmp}\n")
        # (1.0.2) made-up example addresses (reserved for documentation, they never exist) - never the real ones
        test_private = Path(tmp) / "private_settings_test.json"
        test_private.write_text(json.dumps({"pinky_hosts": ["192.0.2.1", "198.51.100.1"]}), encoding="utf-8")
        os.environ["ORCHESTRATOR_PRIVATE_SETTINGS"] = str(test_private)

        # ------------------------------------------------------------------
        print("[1] Settings file")
        import conductor_config as cfg
        check("workspace folder comes from the override", Path(cfg.WORKSPACE_ROOT) == Path(tmp).resolve())
        for label in ["DD_DIR", "PROJECTS_DIR", "BACKUPS_DIR", "STAGING_DIR", "TOOLS_DIR", "VERIFY_DIR"]:
            check(f"folder created: {label}", getattr(cfg, label).is_dir())
        check("database sits in the workspace", cfg.DATABASE_PATH.parent == cfg.WORKSPACE_ROOT)
        check("Pinky: addresses read from the private settings file, in its order (LAN first, Tailscale second)",
              cfg.PINKY_HOSTS == ("192.0.2.1", "198.51.100.1") and cfg.PINKY_PORT == 5000)
        check("private settings file = the one named by ORCHESTRATOR_PRIVATE_SETTINGS",
              cfg.PRIVATE_SETTINGS_PATH == test_private.resolve())
        expect_error("private settings: a missing file gives a plain error",
                     lambda: cfg.load_private_settings(Path(tmp) / "no_such_file.json"), RuntimeError, "is missing")
        bad_json = Path(tmp) / "bad_private.json"
        bad_json.write_text("{not json", encoding="utf-8")
        expect_error("private settings: a broken file gives a plain error",
                     lambda: cfg.load_private_settings(bad_json), RuntimeError, "cannot be read as JSON")
        empty_hosts = Path(tmp) / "empty_private.json"
        empty_hosts.write_text(json.dumps({"pinky_hosts": []}), encoding="utf-8")
        expect_error("private settings: an empty address list gives a plain error",
                     lambda: cfg.load_private_settings(empty_hosts), RuntimeError, "must be a list")
        real_private = cfg.CODE_ROOT.parent / "data" / "private_settings.json"
        if real_private.is_file():
            real_hosts = cfg.load_private_settings(real_private)["pinky_hosts"]
            leaks = [f.name for f in cfg.CODE_ROOT.rglob("*") if f.is_file() and "__pycache__" not in f.parts
                     and ".git" not in f.parts and any(h in f.read_text(encoding="utf-8", errors="ignore")
                                                       for h in real_hosts)]
            check("no file in the code folder contains a real Pinky address", not leaks, f"found in: {leaks}")
        else:
            print("  SKIP  no real private settings file - the address scan of the code folder is skipped")
        check("retry rule: 3 tries x 3 rounds = 9 attempts, 2 Gemini fixes",
              (cfg.PINKY_TRIES_PER_ROUND, cfg.MAX_ROUNDS, cfg.MAX_ATTEMPTS_PER_STEP, cfg.GEMINI_FIXES_ALLOWED) == (3, 3, 9, 2))
        check("Gemini spacing is 4.5 s and model name is set",
              cfg.GEMINI_MIN_SECONDS_BETWEEN_CALLS == 4.5 and cfg.GEMINI_CLOUD_MODEL == "gemini-3.5-flash-lite")
        check("old names still present for the older files",
              all(hasattr(cfg, n) for n in ["WORKSPACE_ROOT", "PROJECTS_DIR", "BACKUPS_DIR", "STAGING_DIR", "TOOLS_DIR",
                                              "DATABASE_PATH", "GEMINI_CLOUD_MODEL", "DEFAULT_TEMPERATURE",
                                              "MAX_RESPONSE_TOKENS", "LOG_TRUNCATION_LIMIT"]))
        check("coder window and advisor model come from the profile list (CR 53)",
              cfg.CODER_NUM_CTX == cfg.MODEL_PROFILES.one("coder").num_ctx
              and cfg.GEMINI_CLOUD_MODEL == cfg.MODEL_PROFILES.one("advisor").model
              and not hasattr(cfg, "PINKY_NUM_CTX"))

        # ------------------------------------------------------------------
        print("\n[2] Database creation")
        from database_manager import DatabaseManager
        db = DatabaseManager()
        check("database file created", cfg.DATABASE_PATH.exists())
        with db.get_connection() as c:
            tables = {r[0] for r in c.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
            mode = c.execute("PRAGMA journal_mode;").fetchone()[0]
            fk = c.execute("PRAGMA foreign_keys;").fetchone()[0]
            uv = c.execute("PRAGMA user_version;").fetchone()[0]
        for t in ["projects", "classes", "pipeline_queue", "circuit_breakers", "execution_audit_log",
                  "tool_catalog", "attempts", "gemini_guidance"]:
            check(f"table exists: {t}", t in tables)
        check("write-ahead mode (WAL) is on", str(mode).lower() == "wal")
        check("foreign keys are enforced", fk == 1)
        check("layout version stored", uv == 2)
        DatabaseManager()   # opening it a second time must be harmless
        check("opening an existing database again works", True)

        # ------------------------------------------------------------------
        print("\n[3] Projects, steps and classes")
        proj_root = cfg.PROJECTS_DIR / "demo"
        pid = db.create_project("demo", str(proj_root), description="check project")
        check("project created and folder made", pid > 0 and proj_root.is_dir())
        check("project framework default is net8.0", db.get_project(project_id=pid)["target_framework"] == "net8.0")
        expect_error("duplicate project name rejected", lambda: db.create_project("demo", str(proj_root)),
                     ValueError, "already exists")

        steps = [
            {"step_order": 1, "step_name": "Greeter", "spec_prompt": "Write class Greeter.",
             "class_name": "Greeter", "filename": "Greeter.cs", "namespace": "Demo", "unit_type": "CLASS",
             "test_cases": [{"method": "Greet", "args": ["Ann"], "expected": "Hello Ann"}]},
            {"step_order": 2, "step_name": "Program", "spec_prompt": "Write the entry point.",
             "class_name": "Program", "filename": "Program.cs", "namespace": "Demo", "unit_type": "ENTRY_POINT"},
        ]
        ids = db.enqueue_pipeline_steps(pid, steps)
        check("two steps queued", len(ids) == 2)
        s1 = db.get_step(ids[0])
        check("step keeps class name, file, namespace, unit type",
              (s1["class_name"], s1["filename"], s1["namespace"], s1["unit_type"], s1["language"])
              == ("Greeter", "Greeter.cs", "Demo", "CLASS", "csharp"))
        check("step keeps its test cases", s1["test_cases"][0]["expected"] == "Hello Ann")
        check("ENTRY_POINT unit type accepted on a step", db.get_step(ids[1])["unit_type"] == "ENTRY_POINT")
        check("breaker created with limits 3 and 3",
              (lambda b: (b["max_pinky_retries"], b["max_cloud_escalations"]))(db.get_circuit_breaker(ids[0])) == (3, 3))
        expect_error("bad unit type on a step rejected",
                     lambda: db.enqueue_pipeline_steps(pid, [{"step_name": "x", "spec_prompt": "p", "unit_type": "WIDGET"}]),
                     ValueError, "unit_type")
        expect_error("empty prompt rejected",
                     lambda: db.enqueue_pipeline_steps(pid, [{"step_name": "x", "spec_prompt": "  "}]),
                     ValueError, "empty prompt")

        db.set_step_prerequisites(ids[1], [ids[0]])
        nxt = db.get_next_pending_step(pid)
        check("first ready step is Greeter (Program waits for it)", nxt and nxt["step_name"] == "Greeter")
        check("that step is now IN_PROGRESS", db.get_step(ids[0])["status"] == "IN_PROGRESS")
        check("nothing else starts while one is running", db.get_next_pending_step(pid) is None)
        db.update_step_status(ids[0], "COMPLETED")
        nxt = db.get_next_pending_step(pid)
        check("Program becomes ready after Greeter completes", nxt and nxt["step_name"] == "Program")
        db.abort_current_step(ids[1])
        check("abort puts a step back to PENDING", db.get_step(ids[1])["status"] == "PENDING")

        cid = db.register_class(pid, "Greeter", "Demo", "Models\\Greeter.cs")
        c = db.get_class_by_id_or_name(class_id=cid)
        check("file path uses forward slashes and keeps capitals", c["file_path"] == "Models/Greeter.cs")
        check("ENTRY_POINT class accepted", db.register_class(pid, "Program", "Demo", "Program.cs", unit_type="ENTRY_POINT") > 0)
        check("MANIFEST class accepted", db.register_class(pid, "Demo", "Demo", "Demo.csproj", unit_type="MANIFEST") > 0)
        expect_error("bad class unit type rejected",
                     lambda: db.register_class(pid, "Zed", "Demo", "Zed.cs", unit_type="WIDGET"), ValueError, "unit_type")
        expect_error("same file with different capitals rejected",
                     lambda: db.register_class(pid, "Other", "Demo", "models/greeter.cs"), ValueError, "already used")
        expect_error("absolute path rejected",
                     lambda: db.register_class(pid, "A", "Demo", "C:\\x\\A.cs"), ValueError, "relative")
        expect_error("'..' in path rejected",
                     lambda: db.register_class(pid, "B", "Demo", "../B.cs"), ValueError, "..")
        expect_error("character Windows forbids rejected",
                     lambda: db.register_class(pid, "C", "Demo", "C?.cs"), ValueError, "characters")
        db.update_class_status(cid, "COMMITTED")
        db.update_class_hash_and_size(cid, "abc123", 42)
        c = db.get_class_by_id_or_name(class_id=cid)
        check("class status, hash and size update", (c["status"], c["file_hash"], c["file_size_bytes"]) == ("COMMITTED", "abc123", 42))

        # ------------------------------------------------------------------
        print("\n[4] The retry rule (3 tries - Gemini fix - 3 - fix - 3 - stop)")
        pid2 = db.create_project("retrytest", str(cfg.PROJECTS_DIR / "retrytest"))
        sid = db.enqueue_pipeline_steps(pid2, [{"step_name": "Always fails", "spec_prompt": "p"}])[0]
        db.get_next_pending_step(pid2)
        pos = db.get_attempt_position(sid)
        check("starts at round 1, try 1", (pos["round_no"], pos["try_no"]) == (1, 1))

        pinky_attempts, gemini_calls, positions = 0, 0, []
        while True:
            pos = db.get_attempt_position(sid)
            positions.append((pos["round_no"], pos["try_no"]))
            a = db.start_attempt(sid, pos["round_no"], pos["try_no"], "the prompt", "old code", "old error", "")
            db.finish_attempt(a, "FAILED", stage_reached="BUILD", build_output="error CS1002", failure_summary="boom")
            pinky_attempts += 1
            if db.increment_pinky_retry(sid, "error CS1002: ; expected"):
                if db.increment_cloud_retry(sid, "error CS1002: ; expected"):
                    break
                gemini_calls += 1
                db.record_guidance(sid, pos["round_no"], "A semicolon is missing.", "syntax", "Greet()")
            if pinky_attempts > 20:
                break
        check("exactly 9 Pinky attempts", pinky_attempts == 9, str(pinky_attempts))
        check("exactly 2 Gemini calls", gemini_calls == 2, str(gemini_calls))
        check("rounds and tries ran in order",
              positions == [(1, 1), (1, 2), (1, 3), (2, 1), (2, 2), (2, 3), (3, 1), (3, 2), (3, 3)], str(positions))
        check("step halted for the user", db.get_step(sid)["status"] == "HALTED_TRIAGE")
        check("breaker marked tripped", db.get_circuit_breaker(sid)["is_tripped"] == 1)
        check("9 failed attempts recorded", db.count_code_attempts(sid) == 9)
        check("2 pieces of guidance stored", len(db.get_all_guidance(sid)) == 2)
        check("latest guidance can be read back", db.get_latest_guidance(sid)["guidance_text"] == "A semicolon is missing.")
        last = db.get_last_failed_attempt(sid)
        check("last failed attempt keeps its build output", last["build_output"] == "error CS1002" and last["stage_reached"] == "BUILD")
        db.retry_step(sid)
        check("user retry resets the counters and un-halts the step",
              (lambda p: (p["round_no"], p["try_no"], p["is_tripped"]))(db.get_attempt_position(sid)) == (1, 1, False)
              and db.get_step(sid)["status"] == "PENDING")
        check("attempt history survives a user retry", len(db.get_attempts(sid)) == 9)

        # ------------------------------------------------------------------
        print("\n[5] Machinery failures must not count as code attempts")
        sid2 = db.enqueue_pipeline_steps(pid2, [{"step_name": "Pinky unreachable", "spec_prompt": "p"}])[0]
        db.update_step_status(sid2, "IN_PROGRESS")
        a = db.start_attempt(sid2, 1, 1, "prompt")
        db.finish_attempt(a, "INFRA_ERROR", stage_reached="GENERATION", failure_summary="Pinky did not answer")
        db.abort_current_step(sid2)
        cb = db.get_circuit_breaker(sid2)
        check("retry counters untouched", (cb["pinky_local_retries"], cb["cloud_escalations"]) == (0, 0))
        check("not counted as a code attempt", db.count_code_attempts(sid2) == 0)
        check("no 'last failed attempt' from it", db.get_last_failed_attempt(sid2) is None)
        check("step is back to PENDING", db.get_step(sid2)["status"] == "PENDING")
        check("next try is still round 1, try 1",
              (lambda p: (p["round_no"], p["try_no"]))(db.get_attempt_position(sid2)) == (1, 1))
        expect_error("bad attempt status rejected", lambda: db.finish_attempt(a, "MAYBE"), ValueError, "status")

        sid3 = db.enqueue_pipeline_steps(pid2, [{"step_name": "Passes", "spec_prompt": "p"}])[0]
        a = db.start_attempt(sid3, 1, 1, "prompt")
        db.finish_attempt(a, "PASSED", stage_reached="WINDOWS_TEST", code_returned="class A {}",
                          tests_passed=3, tests_failed=0, model_name="pinky-coder", worker_version="x")
        got = db.get_attempts(sid3)[0]
        check("a passing attempt stores code, counts and model",
              (got["status"], got["code_returned"], got["tests_passed"], got["model_name"]) == ("PASSED", "class A {}", 3, "pinky-coder"))
        check("passing attempt counts as a code attempt", db.count_code_attempts(sid3) == 1)

        # ------------------------------------------------------------------
        print("\n[6] Re-ingest (replace steps)")
        old_ids = [sid, sid2, sid3]
        before_snaps = len(list((cfg.BACKUPS_DIR / "db_snapshots").glob("*.db")))
        db.register_class(pid2, "OldClass", "Demo", "OldClass.cs")
        new_steps = [{"step_order": 1, "step_name": "Fresh", "spec_prompt": "new prompt", "class_name": "Fresh"}]
        out = db.replace_pipeline_steps(pid2, new_steps)
        check("old steps and class records reported as removed", (out["removed_steps"], out["removed_classes"]) == (3, 1))
        check("only the new step exists now", [s["step_name"] for s in db.get_project_steps(pid2)] == ["Fresh"])
        check("old attempts and guidance went with the old steps",
              all(db.get_attempts(i) == [] and db.get_all_guidance(i) == [] for i in old_ids))
        check("old class record gone", db.get_all_project_classes(pid2) == [])
        check("a database snapshot was taken first",
              Path(out["snapshot_path"]).is_file()
              and len(list((cfg.BACKUPS_DIR / "db_snapshots").glob("*.db"))) == before_snaps + 1)
        expect_error("replacing with nothing is refused", lambda: db.replace_pipeline_steps(pid2, []), ValueError, "at least one")
        fresh = db.get_project_steps(pid2)[0]["step_id"]
        before_names = [s["step_name"] for s in db.get_project_steps(pid2)]
        expect_error("bad replacement leaves the old steps untouched",
                     lambda: db.replace_pipeline_steps(pid2, [{"step_name": "Bad", "spec_prompt": ""}], make_backup=False),
                     ValueError, "empty prompt")
        check("old steps still there after the failed replacement",
              [s["step_name"] for s in db.get_project_steps(pid2)] == before_names)
        db.update_step_status(fresh, "IN_PROGRESS")
        expect_error("refused while a step is running",
                     lambda: db.replace_pipeline_steps(pid2, new_steps, make_backup=False), ValueError, "running")
        db.update_step_status(fresh, "PENDING")

        # ------------------------------------------------------------------
        print("\n[7] Audit log, projects and older database files")
        ev = db.log_execution_event(pid2, fresh, "LAPTOP", "PINKY", "SEND_ATTEMPT", {"round": 1},
                                    execution_time_ms=12, session_id="s1",
                                    response={"status": "FAILED"}, error_traceback="trace here")
        trail = db.get_step_audit_trail(fresh)
        check("audit event stores session, response and traceback",
              ev > 0 and trail[0]["session_id"] == "s1" and json.loads(trail[0]["response_received"])["status"] == "FAILED"
              and trail[0]["error_traceback"] == "trace here")
        expect_error("unknown actor rejected", lambda: db.log_execution_event(pid2, fresh, "BOB", "PINKY", "X"),
                     ValueError, "actors")
        check("pause and resume a project",
              (db.request_queue_pause(pid2), db.get_project(project_id=pid2)["project_status"])[1] == "PAUSED"
              and (db.clear_queue_pause(pid2), db.get_project(project_id=pid2)["project_status"])[1] == "ACTIVE")
        summary = db.get_pipeline_summary(pid2)
        check("pipeline summary counts steps", summary["total_steps"] == 1)

        # an older-layout database file must be upgraded, not rejected
        old_path = Path(tmp) / "old_layout.db"
        oc = sqlite3.connect(str(old_path))
        oc.execute("CREATE TABLE pipeline_queue (step_id INTEGER PRIMARY KEY AUTOINCREMENT, project_id INTEGER NOT NULL, "
                   "step_order INTEGER NOT NULL, step_name TEXT NOT NULL, description TEXT DEFAULT '', "
                   "status TEXT NOT NULL DEFAULT 'PENDING', spec_prompt TEXT NOT NULL, "
                   "prerequisite_step_ids_json TEXT DEFAULT '[]', rollback_snapshot_path TEXT DEFAULT '', "
                   "created_at DATETIME DEFAULT CURRENT_TIMESTAMP, updated_at DATETIME DEFAULT CURRENT_TIMESTAMP);")
        oc.commit()
        oc.close()
        old_db = DatabaseManager(db_path=old_path)
        with old_db.get_connection() as c:
            cols = {r[1] for r in c.execute("PRAGMA table_info(pipeline_queue);").fetchall()}
        check("older database gets the new step columns",
              {"class_name", "filename", "namespace", "unit_type", "language", "test_cases_json"} <= cols)

    # ----------------------------------------------------------------------
    failed = [r for r in results if not r[1]]
    print("\n" + "=" * 60)
    if failed:
        print(f"{len(failed)} OF {len(results)} CHECKS FAILED:")
        for name, _, detail in failed:
            print(f"  - {name}   {detail}")
        print("=" * 60)
        return 1
    print(f"ALL {len(results)} CHECKS PASSED")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("check_milestone1", main))
