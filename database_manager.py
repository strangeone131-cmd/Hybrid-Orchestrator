"""
database_manager.py - Data Access Layer (DAL) for conductor_control.db

VERSION 2.3.0  (split into parts; 2.2.0 milestone 9: blame the right class; 2.1.0 work orders; 2.0.0 milestone 1)

The database is the single source of truth for projects, classes, steps,
every attempt Pinky makes, every piece of Gemini guidance, retry counters and
the audit log.

WHERE THINGS ARE (2.3.0)
  database_manager.py      this file: the class DatabaseManager (its lists of allowed values and __init__), made of
                           the parts below. Every name the other files and the checks use is still offered here
                           (from database_manager import DatabaseManager - unchanged).
  database/layout.py       the table layout: SCHEMA_VERSION, the tables (DDL_STATEMENTS), the columns added to older
                           database files (REQUIRED_TABLE_COLUMNS), the characters Windows forbids in file names
  database/connection.py   ConnectionPart: the connection, setting up the file, snapshots, small helpers
  database/projects.py     ProjectsPart: projects
  database/classes.py      ClassesPart: classes (the finished files of a project)
  database/steps.py        StepsPart: the pipeline queue (the steps)
  database/breakers.py     BreakersPart: the circuit breaker (the 3 + 3 + 3 retry counting)
  database/attempts.py     AttemptsPart: attempts (one row per Pinky try) and Gemini guidance
  database/audit.py        AuditPart: the execution audit log and telemetry
  database/tools.py        ToolsPart: the universal tool catalog

CHANGELOG
---------
2.3.0  2026-11-28 SPLIT INTO PARTS (user's request 18:41: the 1,600-line file was hard to manage). No change to the
  database layout (layout version stays 2) and NO BEHAVIOUR CHANGE. The code was cut out of 2.2.0 by its exact line
  ranges and moved WORD FOR WORD: the table layout to database/layout.py, each section of the class to its own part
  class in database/ (see WHERE THINGS ARE); DatabaseManager is made of those parts. Proof: every statement of 2.2.0
  (each method, setting and table definition) appears unchanged in exactly one new file; DatabaseManager offers the
  same members and they compile to the same code; every file finds every outside name it uses; every earlier check
  passes UNCHANGED.
2.2.0  2026-11-28 milestone 9, "blame the right class" (no change to the database layout; version stays 2):
  * attempt status NOT_COUNTED: a try of the entry point whose check run found a fault that belongs to ANOTHER class
    (for example the window's layout). It is recorded, never counted, and its code is re-checked later without
    asking Pinky.
  * attempt stage LATE_CHECK: a FAILED try written for the class at fault when the fault was found later (in the
    entry point's run). It holds that class's committed code and the exact fault; it counts as one of its tries.
2.1.0  2026-11-26 work orders
  * Steps store the WORK ORDER (the filled-in form from ingest.py 1.2.0) in the new column
    pipeline_queue.work_order_json (default '{}'). Older database files get the column
    automatically the first time they are opened; nothing is removed or changed.
    get_step / get_project_steps / get_next_pending_step return it as step["work_order"]
    (an empty dict for steps without one, e.g. the milestone 4 test steps).
  * The layout version stays 2: adding a column is handled by the automatic column check.
2.0.0  2026-11-24 rebuild, milestone 1
  * Settings are imported from conductor_config with NO silent fallback (the old
    fallback pointed at a different folder and hid mismatched settings).
  * Retry limits come from conductor_config (PINKY_TRIES_PER_ROUND, MAX_ROUNDS).
    The breaker logic itself is unchanged: it already gave 3 Pinky rounds with
    2 Gemini fixes between them. The column named max_cloud_escalations really
    means "rounds" (kept so older code still works).
  * Steps now store: class_name, filename, namespace, unit_type, language and
    test cases (pipeline_queue got 6 new columns; older databases are migrated).
  * Unit types ENTRY_POINT and MANIFEST are now accepted (they were rejected).
  * NEW table attempts: one row per Pinky try (prompt, previous code and error,
    guidance, returned code, build and test output, Windows output, result,
    timings, model name). Methods: start_attempt, finish_attempt, get_attempts,
    get_last_failed_attempt, count_code_attempts, get_attempt_position.
    INFRA_ERROR attempts (Pinky/Gemini machinery failures) never count as code tries.
  * NEW table gemini_guidance: every piece of Gemini advice, so it can be fed to
    the next round. Methods: record_guidance, get_latest_guidance, get_all_guidance.
  * NEW get_step, get_project_steps, set_step_prerequisites.
  * NEW replace_pipeline_steps: re-ingest replaces old steps and class records in
    one transaction (takes a database snapshot first; refuses while a step runs).
  * File names keep their capitalisation (the old code lower-cased them, which
    breaks on Pinky's case-sensitive file system). Duplicates are still caught
    ignoring case. Absolute paths, '..' and characters Windows/NTFS forbid are rejected.
  * log_execution_event accepts optional session_id, response and error_traceback
    so the previously empty audit columns can be filled.
  * Validation errors (bad status, duplicate class...) no longer print a scary
    stack trace; only genuine database errors do. A duplicate project name now
    raises a plain ValueError instead of a raw sqlite3.IntegrityError.
  * A new database file announces itself on first creation.
1.0.0  Phase 2.2 original.
"""

import json
import sqlite3
import datetime
import traceback
import sys
from pathlib import Path
from contextlib import contextmanager
from typing import Generator, Any, Optional, Union, List, Dict

# Strict import: if the settings file is missing or old, stop with a clear error.
from conductor_config import (
    DATABASE_PATH,
    BACKUPS_DIR,
    WORKSPACE_ROOT,
    PROJECTS_DIR,
    TOOLS_DIR,
    PINKY_TRIES_PER_ROUND,
    MAX_ROUNDS,
    ERROR_FEEDBACK_MAX_LINES,
    ERROR_FEEDBACK_MAX_BYTES,
    TARGET_FRAMEWORK,
)

DB_VERSION = "2.3.0"

# (2.3.0) the parts of the database file; every name is still offered here, so other files and the checks see
# no change (from database_manager import DatabaseManager). The table layout is in database/layout.py, each
# section of the class in its own file under database/; DatabaseManager below is made of those parts.
from database.layout import (SCHEMA_VERSION, DDL_STATEMENTS, REQUIRED_TABLE_COLUMNS, _FORBIDDEN_PATH_CHARS)  # noqa: F401
from database.connection import ConnectionPart
from database.projects import ProjectsPart
from database.classes import ClassesPart
from database.steps import StepsPart
from database.breakers import BreakersPart
from database.attempts import AttemptsPart
from database.audit import AuditPart
from database.tools import ToolsPart


class DatabaseManager(ConnectionPart, ProjectsPart, ClassesPart, StepsPart,
                      BreakersPart, AttemptsPart, AuditPart, ToolsPart):
    """
    Exclusive Data Access Layer (DAL) Manager for conductor_control.db.
    Enforces WAL mode, foreign key constraints, busy timeouts and
    context-managed transactions.
    """

    VALID_PROJECT_STATUSES = {"ACTIVE", "PAUSED", "ARCHIVED"}
    VALID_UNIT_TYPES = {"CLASS", "INTERFACE", "ENUM", "STRUCT", "RECORD", "ENTRY_POINT", "MANIFEST"}
    VALID_CLASS_STATUSES = {"STAGED", "VERIFIED", "COMMITTED"}
    VALID_STEP_STATUSES = {
        "PENDING",
        "IN_PROGRESS",
        "WAITING_DEPENDENCY_APPROVAL",
        "HALTED_TRIAGE",
        "COMPLETED",
    }
    VALID_ACTORS = {"GEMINI_CLOUD", "LAPTOP", "PINKY", "USER"}
    VALID_LANGUAGES = {"csharp", "python"}
    VALID_ATTEMPT_STATUSES = {"PASSED", "FAILED", "INFRA_ERROR", "NOT_COUNTED"}
    VALID_ATTEMPT_STAGES = {
        "", "GENERATION", "BUILD", "TEST", "RULE_CHECK",
        "WINDOWS_BUILD", "WINDOWS_TEST", "ENTRY_CHECK", "LATE_CHECK",
    }

    def __init__(self, db_path: Union[str, Path] = DATABASE_PATH, busy_timeout: float = 30.0):
        self.db_path = Path(db_path)
        self.busy_timeout = busy_timeout
        self._init_db()
