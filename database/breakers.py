r"""database/breakers.py - part of the database file (database_manager.py): the circuit breaker (the 3 + 3 + 3 retry counting).

VERSION 1.0.0  (2026-11-28: split out of database_manager.py 2.2.0 word for word; no behaviour change)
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


class BreakersPart:
    """Part of DatabaseManager: the circuit breaker (the 3 + 3 + 3 retry counting)."""

    # ==========================================================================
    # CIRCUIT BREAKER: 3 Pinky tries per round, 3 rounds, 2 Gemini fixes between
    #
    # How the conductor uses it:
    #   after a failed Pinky try ........ increment_pinky_retry()  (True = round used up)
    #   round used up ................... increment_cloud_retry()   (True = out of rounds: STOP,
    #                                      do NOT call Gemini; False = go ahead and call Gemini)
    #   Machinery failure (infra) ....... count nothing; abort_current_step().
    # ==========================================================================

    def init_circuit_breaker(self, step_id: int) -> None:
        with self.get_connection() as conn:
            self._insert_breaker(conn, step_id)

    def increment_pinky_retry(self, step_id: int, error_message: str = "") -> bool:
        self.init_circuit_breaker(step_id)
        snips = self._snip_error_traceback(
            error_message, max_lines=ERROR_FEEDBACK_MAX_LINES, max_bytes=ERROR_FEEDBACK_MAX_BYTES
        )

        with self.get_connection() as conn:
            conn.execute(
                """
                UPDATE circuit_breakers
                SET pinky_local_retries = pinky_local_retries + 1,
                    last_failure_reason = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE step_id = ?;
                """,
                (snips, step_id),
            )
            row = conn.execute(
                "SELECT pinky_local_retries, max_pinky_retries FROM circuit_breakers WHERE step_id = ?;",
                (step_id,),
            ).fetchone()
            return bool(row and row["pinky_local_retries"] >= row["max_pinky_retries"])

    def increment_cloud_retry(self, step_id: int, error_message: str = "") -> bool:
        """Close a round. Returns True (and halts the step) when no rounds are left,
        False when a Gemini fix may now be requested."""
        self.init_circuit_breaker(step_id)
        snips = self._snip_error_traceback(
            error_message, max_lines=ERROR_FEEDBACK_MAX_LINES, max_bytes=ERROR_FEEDBACK_MAX_BYTES
        )

        should_trip = False
        max_rounds = MAX_ROUNDS
        with self.get_connection() as conn:
            conn.execute(
                """
                UPDATE circuit_breakers
                SET cloud_escalations = cloud_escalations + 1,
                    pinky_local_retries = 0,
                    last_failure_reason = ?,
                    updated_at = CURRENT_TIMESTAMP
                WHERE step_id = ?;
                """,
                (snips, step_id),
            )
            row = conn.execute(
                "SELECT cloud_escalations, max_cloud_escalations FROM circuit_breakers WHERE step_id = ?;",
                (step_id,),
            ).fetchone()
            if row:
                max_rounds = row["max_cloud_escalations"]
                should_trip = row["cloud_escalations"] >= max_rounds

        if should_trip:
            self.trip_circuit_breaker(step_id, f"All {max_rounds} rounds used. Last error: {snips}")
            return True
        return False

    def trip_circuit_breaker(self, step_id: int, error_message: str = "") -> None:
        snips = self._snip_error_traceback(
            error_message, max_lines=ERROR_FEEDBACK_MAX_LINES, max_bytes=ERROR_FEEDBACK_MAX_BYTES
        )

        with self.get_connection() as conn:
            conn.execute(
                """
                INSERT INTO circuit_breakers (step_id, cloud_escalations, max_cloud_escalations,
                                              pinky_local_retries, max_pinky_retries, is_tripped, last_failure_reason)
                VALUES (?, ?, ?, ?, ?, 1, ?)
                ON CONFLICT(step_id) DO UPDATE SET
                    is_tripped = 1,
                    last_failure_reason = excluded.last_failure_reason,
                    updated_at = CURRENT_TIMESTAMP;
                """,
                (step_id, MAX_ROUNDS, MAX_ROUNDS, PINKY_TRIES_PER_ROUND, PINKY_TRIES_PER_ROUND, snips),
            )
            conn.execute(
                "UPDATE pipeline_queue SET status = 'HALTED_TRIAGE', updated_at = CURRENT_TIMESTAMP WHERE step_id = ?;",
                (step_id,),
            )

    def reset_circuit_breaker(self, step_id: int) -> None:
        query = """
        UPDATE circuit_breakers
        SET pinky_local_retries = 0,
            cloud_escalations = 0,
            is_tripped = 0,
            last_failure_reason = '',
            updated_at = CURRENT_TIMESTAMP
        WHERE step_id = ?;
        """
        with self.get_connection() as conn:
            conn.execute(query, (step_id,))

    def get_circuit_breaker(self, step_id: int) -> Optional[Dict[str, Any]]:
        query = "SELECT * FROM circuit_breakers WHERE step_id = ?;"
        with self.get_connection() as conn:
            row = conn.execute(query, (step_id,)).fetchone()
            if row is None:
                return None
            return dict(row)

    def get_attempt_position(self, step_id: int) -> Dict[str, Any]:
        """Where the step stands right now: which round and which try comes next."""
        self.init_circuit_breaker(step_id)
        cb = self.get_circuit_breaker(step_id)
        return {
            "round_no": cb["cloud_escalations"] + 1,
            "try_no": cb["pinky_local_retries"] + 1,
            "max_rounds": cb["max_cloud_escalations"],
            "tries_per_round": cb["max_pinky_retries"],
            "gemini_fixes_used": cb["cloud_escalations"],
            "is_tripped": bool(cb["is_tripped"]),
        }
