r"""database/steps.py - part of the database file (database_manager.py): the pipeline queue (the steps).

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


class StepsPart:
    """Part of DatabaseManager: the pipeline queue (the steps)."""

    # ==========================================================================
    # PIPELINE QUEUE (the steps)
    # ==========================================================================

    def _insert_steps(self, conn: sqlite3.Connection, project_id: int, steps: List[Dict[str, Any]]) -> List[int]:
        """Insert steps (and their retry counters) using an already-open connection."""
        step_ids = []
        for step in steps:
            step_name = (step.get("step_name") or "").strip()
            spec_prompt = (step.get("spec_prompt") or "").strip()
            if not step_name:
                raise ValueError("Every step needs a step_name.")
            if not spec_prompt:
                raise ValueError(f"Step '{step_name}' has an empty prompt (spec_prompt).")
            step_order = int(step.get("step_order", 1))
            description = (step.get("description") or "").strip()

            prereqs = step.get("prerequisite_step_ids", [])
            if isinstance(prereqs, (list, str)):
                prereqs_json_str = self._json_text(prereqs, "[]", "prerequisite_step_ids")
            else:
                prereqs_json_str = "[]"

            unit_type = (step.get("unit_type") or "CLASS").strip().upper()
            if unit_type not in self.VALID_UNIT_TYPES:
                raise ValueError(
                    f"Step '{step_name}': invalid unit_type '{unit_type}'. Must be one of {sorted(self.VALID_UNIT_TYPES)}"
                )
            language = (step.get("language") or "csharp").strip().lower()
            if language not in self.VALID_LANGUAGES:
                raise ValueError(
                    f"Step '{step_name}': invalid language '{language}'. Must be one of {sorted(self.VALID_LANGUAGES)}"
                )
            filename = (step.get("filename") or "").strip()
            if filename:
                filename = self._normalize_relative_file_path(filename)
            test_cases_json = self._json_text(step.get("test_cases"), "[]", "test_cases")
            work_order = step.get("work_order") or {}
            if not isinstance(work_order, dict):
                raise ValueError(f"Step '{step_name}': work_order must be a JSON object (dict).")
            work_order_json = json.dumps(work_order)

            cursor = conn.execute(
                """
                INSERT INTO pipeline_queue (
                    project_id, step_order, step_name, description, status, spec_prompt,
                    prerequisite_step_ids_json, class_name, filename, namespace,
                    unit_type, language, test_cases_json, work_order_json
                ) VALUES (?, ?, ?, ?, 'PENDING', ?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    project_id, step_order, step_name, description, spec_prompt,
                    prereqs_json_str,
                    (step.get("class_name") or "").strip(),
                    filename,
                    (step.get("namespace") or "").strip(),
                    unit_type, language, test_cases_json, work_order_json,
                ),
            )
            sid = cursor.lastrowid
            step_ids.append(sid)
            self._insert_breaker(conn, sid)
        return step_ids

    @staticmethod
    def _insert_breaker(conn: sqlite3.Connection, step_id: int) -> None:
        conn.execute(
            """
            INSERT INTO circuit_breakers (step_id, cloud_escalations, max_cloud_escalations,
                                          pinky_local_retries, max_pinky_retries, is_tripped)
            VALUES (?, 0, ?, 0, ?, 0)
            ON CONFLICT(step_id) DO NOTHING;
            """,
            (step_id, MAX_ROUNDS, PINKY_TRIES_PER_ROUND),
        )

    def enqueue_pipeline_steps(
        self, project_id: int, steps: List[Dict[str, Any]]
    ) -> List[int]:
        if not steps:
            return []
        with self.get_connection() as conn:
            return self._insert_steps(conn, project_id, steps)

    def replace_pipeline_steps(
        self, project_id: int, steps: List[Dict[str, Any]], make_backup: bool = True
    ) -> Dict[str, Any]:
        """Re-ingest: delete this project's old steps and class records, insert the new steps.

        Everything happens in ONE transaction, so a failure leaves the old data untouched.
        Attempts, guidance, counters and audit rows of the old steps go with them
        (a snapshot of the whole database is taken first unless make_backup=False).
        Refuses while a step is IN_PROGRESS, and refuses an empty list (to avoid wiping by accident).
        """
        if not steps:
            raise ValueError("replace_pipeline_steps needs at least one step (refusing to wipe the project).")
        if self.get_project(project_id=project_id) is None:
            raise ValueError(f"Project with ID {project_id} does not exist.")

        snapshot = ""
        if make_backup:
            snapshot = self.backup_database_snapshot()

        with self.get_connection() as conn:
            running = conn.execute(
                "SELECT step_name FROM pipeline_queue WHERE project_id = ? AND status = 'IN_PROGRESS';",
                (project_id,),
            ).fetchone()
            if running:
                raise ValueError(
                    f"Step '{running['step_name']}' is running. Abort or pause it before re-ingesting."
                )
            old_steps = conn.execute(
                "SELECT COUNT(*) AS c FROM pipeline_queue WHERE project_id = ?;", (project_id,)
            ).fetchone()["c"]
            old_classes = conn.execute(
                "SELECT COUNT(*) AS c FROM classes WHERE project_id = ?;", (project_id,)
            ).fetchone()["c"]
            conn.execute("DELETE FROM classes WHERE project_id = ?;", (project_id,))
            conn.execute("DELETE FROM pipeline_queue WHERE project_id = ?;", (project_id,))
            new_ids = self._insert_steps(conn, project_id, steps)

        return {
            "removed_steps": old_steps,
            "removed_classes": old_classes,
            "new_step_ids": new_ids,
            "snapshot_path": snapshot,
        }

    def set_step_prerequisites(self, step_id: int, prerequisite_step_ids: List[int]) -> None:
        """Set a step's prerequisites once the real step IDs are known (used by ingestion)."""
        if not isinstance(prerequisite_step_ids, list):
            raise TypeError("prerequisite_step_ids must be a list of step IDs.")
        with self.get_connection() as conn:
            cursor = conn.execute(
                "UPDATE pipeline_queue SET prerequisite_step_ids_json = ?, updated_at = CURRENT_TIMESTAMP WHERE step_id = ?;",
                (json.dumps([int(i) for i in prerequisite_step_ids]), step_id),
            )
            if cursor.rowcount == 0:
                raise ValueError(f"No pipeline step found with step_id={step_id}")

    @staticmethod
    def _decorate_step(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        d["prerequisite_step_ids"] = json.loads(d.get("prerequisite_step_ids_json") or "[]")
        d["test_cases"] = json.loads(d.get("test_cases_json") or "[]")
        try:
            wo = json.loads(d.get("work_order_json") or "{}")
        except (TypeError, ValueError):
            wo = {}
        d["work_order"] = wo if isinstance(wo, dict) else {}
        return d

    def get_step(self, step_id: int) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            row = conn.execute("SELECT * FROM pipeline_queue WHERE step_id = ?;", (step_id,)).fetchone()
            return self._decorate_step(row) if row else None

    def get_project_steps(self, project_id: int) -> List[Dict[str, Any]]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT * FROM pipeline_queue WHERE project_id = ? ORDER BY step_order ASC, step_id ASC;",
                (project_id,),
            ).fetchall()
            return [self._decorate_step(r) for r in rows]

    def get_next_pending_step(self, project_id: int) -> Optional[Dict[str, Any]]:
        with self.get_connection() as conn:
            active = conn.execute(
                "SELECT step_id FROM pipeline_queue WHERE project_id = ? AND status = 'IN_PROGRESS';",
                (project_id,),
            ).fetchone()
            if active is not None:
                return None

            completed_rows = conn.execute(
                "SELECT step_id FROM pipeline_queue WHERE project_id = ? AND status = 'COMPLETED';",
                (project_id,),
            ).fetchall()
            completed_step_ids = {r["step_id"] for r in completed_rows}

            pending_rows = conn.execute(
                "SELECT * FROM pipeline_queue WHERE project_id = ? AND status = 'PENDING' ORDER BY step_order ASC, step_id ASC;",
                (project_id,),
            ).fetchall()

            selected_step = None
            for row in pending_rows:
                prereqs_val = row["prerequisite_step_ids_json"]
                prereqs = json.loads(prereqs_val if prereqs_val else "[]")
                if not prereqs or all(pid in completed_step_ids for pid in prereqs):
                    selected_step = self._decorate_step(row)
                    break

            if selected_step is None:
                return None

            conn.execute(
                "UPDATE pipeline_queue SET status = 'IN_PROGRESS', updated_at = CURRENT_TIMESTAMP WHERE step_id = ?;",
                (selected_step["step_id"],),
            )
            selected_step["status"] = "IN_PROGRESS"
            return selected_step

    def update_step_status(self, step_id: int, new_status: str) -> None:
        clean_status = new_status.strip().upper()
        if clean_status not in self.VALID_STEP_STATUSES:
            raise ValueError(
                f"Invalid step status '{new_status}'. Must be one of {self.VALID_STEP_STATUSES}"
            )

        query = """
        UPDATE pipeline_queue
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE step_id = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (clean_status, step_id))
            if cursor.rowcount == 0:
                raise ValueError(f"No pipeline step found with step_id={step_id}")

    def update_step_rollback_path(self, step_id: int, rollback_snapshot_path: str) -> None:
        query = """
        UPDATE pipeline_queue
        SET rollback_snapshot_path = ?, updated_at = CURRENT_TIMESTAMP
        WHERE step_id = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (rollback_snapshot_path.strip(), step_id))
            if cursor.rowcount == 0:
                raise ValueError(f"No pipeline step found with step_id={step_id}")

    def recover_orphaned_in_progress_steps(self, project_id: int) -> List[Dict[str, Any]]:
        query = "SELECT * FROM pipeline_queue WHERE project_id = ? AND status = 'IN_PROGRESS';"
        with self.get_connection() as conn:
            rows = conn.execute(query, (project_id,)).fetchall()
            recovered = []
            for row in rows:
                sid = row["step_id"]
                conn.execute(
                    "UPDATE pipeline_queue SET status = 'PENDING', updated_at = CURRENT_TIMESTAMP WHERE step_id = ?;",
                    (sid,),
                )
                r_dict = dict(row)
                r_dict["status"] = "PENDING"
                recovered.append(r_dict)
            return recovered

    def request_queue_pause(self, project_id: int) -> None:
        self.update_project_status(project_id, "PAUSED")

    def clear_queue_pause(self, project_id: int) -> None:
        self.update_project_status(project_id, "ACTIVE")

    def abort_current_step(self, step_id: int) -> None:
        """Put a running step back to PENDING without touching its retry counters
        (used when the machinery fails, e.g. Pinky is unreachable)."""
        self.update_step_status(step_id, "PENDING")

    def retry_step(self, step_id: int) -> None:
        """User-requested retry: counters reset to zero, step back to PENDING.
        The attempt history is kept."""
        self.reset_circuit_breaker(step_id)
        self.update_step_status(step_id, "PENDING")

    def remove_step(self, step_id: int) -> bool:
        with self.get_connection() as conn:
            step = conn.execute(
                "SELECT status FROM pipeline_queue WHERE step_id = ?;", (step_id,)
            ).fetchone()
            if not step:
                return False
            if step["status"] == "IN_PROGRESS":
                raise ValueError("Cannot remove step currently IN_PROGRESS. Abort or pause first.")
            cursor = conn.execute("DELETE FROM pipeline_queue WHERE step_id = ?;", (step_id,))
            return cursor.rowcount > 0

    def get_pipeline_summary(self, project_id: int) -> Dict[str, Any]:
        with self.get_connection() as conn:
            rows = conn.execute(
                "SELECT status, COUNT(*) as cnt FROM pipeline_queue WHERE project_id = ? GROUP BY status;",
                (project_id,),
            ).fetchall()
            status_counts = {r["status"]: r["cnt"] for r in rows}
            total = sum(status_counts.values())

            halted_rows = conn.execute(
                """
                SELECT p.step_id, p.step_name, cb.last_failure_reason
                FROM pipeline_queue p
                LEFT JOIN circuit_breakers cb ON p.step_id = cb.step_id
                WHERE p.project_id = ? AND p.status = 'HALTED_TRIAGE';
                """,
                (project_id,),
            ).fetchall()

            return {
                "total_steps": total,
                "status_counts": status_counts,
                "halted_steps": [dict(r) for r in halted_rows],
            }
