r"""database/attempts.py - part of the database file (database_manager.py): attempts (one row per Pinky try) and Gemini guidance.

VERSION 1.1.0  (model profile per attempt, CR 53; 1.0.0 2026-11-28: split out of database_manager.py 2.2.0 word for word)

CHANGELOG
---------
1.1.0  2026-12-04  finish_attempt takes model_profile (the profile's name) and model_settings (every setting of that
                   profile, stored as JSON in model_settings_json), so each try records exactly which model and
                   settings wrote it (CR 53, backlog A2). Both are optional: callers that leave them out store ''.
1.0.0  2026-11-28  split out (see the VERSION line).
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


class AttemptsPart:
    """Part of DatabaseManager: attempts (one row per Pinky try) and Gemini guidance."""

    # ==========================================================================
    # ATTEMPTS: one row per Pinky try
    # ==========================================================================

    def start_attempt(
        self,
        step_id: int,
        round_no: int,
        try_no: int,
        prompt_text: str,
        previous_code: str = "",
        previous_error: str = "",
        guidance_text: str = "",
    ) -> int:
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO attempts (step_id, round_no, try_no, status, prompt_text,
                                      previous_code, previous_error, guidance_text)
                VALUES (?, ?, ?, 'RUNNING', ?, ?, ?, ?);
                """,
                (step_id, int(round_no), int(try_no), prompt_text or "",
                 previous_code or "", previous_error or "", guidance_text or ""),
            )
            return cursor.lastrowid

    def finish_attempt(
        self,
        attempt_id: int,
        status: str,
        stage_reached: str = "",
        code_returned: str = "",
        tests_used: str = "",
        build_output: str = "",
        test_output: str = "",
        tests_passed: int = 0,
        tests_failed: int = 0,
        windows_build_output: str = "",
        windows_test_output: str = "",
        failure_summary: str = "",
        generation_ms: int = 0,
        build_ms: int = 0,
        test_ms: int = 0,
        windows_ms: int = 0,
        model_name: str = "",
        worker_version: str = "",
        model_profile: str = "",
        model_settings: Optional[Dict[str, Any]] = None,
    ) -> None:
        status_clean = status.strip().upper()
        if status_clean not in self.VALID_ATTEMPT_STATUSES:
            raise ValueError(
                f"Invalid attempt status '{status}'. Must be one of {sorted(self.VALID_ATTEMPT_STATUSES)}"
            )
        stage_clean = (stage_reached or "").strip().upper()
        if stage_clean not in self.VALID_ATTEMPT_STAGES:
            raise ValueError(
                f"Invalid stage '{stage_reached}'. Must be one of {sorted(self.VALID_ATTEMPT_STAGES)}"
            )
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                UPDATE attempts SET
                    status = ?, stage_reached = ?, code_returned = ?, tests_used = ?,
                    build_output = ?, test_output = ?, tests_passed = ?, tests_failed = ?,
                    windows_build_output = ?, windows_test_output = ?, failure_summary = ?,
                    generation_ms = ?, build_ms = ?, test_ms = ?, windows_ms = ?,
                    model_name = ?, worker_version = ?, model_profile = ?, model_settings_json = ?,
                    finished_at = CURRENT_TIMESTAMP
                WHERE attempt_id = ?;
                """,
                (status_clean, stage_clean, code_returned or "", tests_used or "",
                 build_output or "", test_output or "", int(tests_passed), int(tests_failed),
                 windows_build_output or "", windows_test_output or "", failure_summary or "",
                 int(generation_ms), int(build_ms), int(test_ms), int(windows_ms),
                 model_name or "", worker_version or "", model_profile or "",
                 json.dumps(model_settings, ensure_ascii=False) if model_settings else "{}", attempt_id),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No attempt found with attempt_id={attempt_id}")

    def get_attempts(self, step_id: int) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM attempts WHERE step_id = ? ORDER BY attempt_id ASC;", (step_id,)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_last_failed_attempt(self, step_id: int) -> Optional[Dict[str, Any]]:
        """The most recent attempt that failed on the code (INFRA_ERROR is ignored)."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM attempts WHERE step_id = ? AND status = 'FAILED' ORDER BY attempt_id DESC LIMIT 1;",
                (step_id,),
            ).fetchone()
            return dict(row) if row else None

    def count_code_attempts(self, step_id: int) -> int:
        """Attempts that really tried the code (PASSED or FAILED). INFRA_ERROR and RUNNING are not counted."""
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS c FROM attempts WHERE step_id = ? AND status IN ('PASSED', 'FAILED');",
                (step_id,),
            ).fetchone()
            return row["c"]

    # ==========================================================================
    # GEMINI GUIDANCE
    # ==========================================================================

    def record_guidance(
        self,
        step_id: int,
        after_round: int,
        guidance_text: str,
        root_cause: str = "",
        target_section: str = "",
        raw_response: str = "",
        model_name: str = "",
    ) -> int:
        if not guidance_text or not guidance_text.strip():
            raise ValueError("guidance_text cannot be empty.")
        with self.get_connection() as conn:
            cursor = conn.execute(
                """
                INSERT INTO gemini_guidance (step_id, after_round, guidance_text, root_cause,
                                             target_section, raw_response, model_name)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (step_id, int(after_round), guidance_text.strip(), root_cause or "",
                 target_section or "", raw_response or "", model_name or ""),
            )
            return cursor.lastrowid

    def get_latest_guidance(self, step_id: int) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            row = conn.execute(
                "SELECT * FROM gemini_guidance WHERE step_id = ? ORDER BY guidance_id DESC LIMIT 1;",
                (step_id,),
            ).fetchone()
            return dict(row) if row else None

    def get_all_guidance(self, step_id: int) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM gemini_guidance WHERE step_id = ? ORDER BY guidance_id ASC;", (step_id,)
            ).fetchall()
            return [dict(r) for r in rows]
