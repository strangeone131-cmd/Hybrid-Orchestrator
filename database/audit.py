r"""database/audit.py - part of the database file (database_manager.py): the execution audit log and telemetry.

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


class AuditPart:
    """Part of DatabaseManager: the execution audit log and telemetry."""

    # ==========================================================================
    # EXECUTION AUDIT LOG & TELEMETRY
    # ==========================================================================

    @staticmethod
    def _snip_error_traceback(raw_traceback: str, max_lines: int = 50, max_bytes: int = 5120) -> str:
        if not raw_traceback:
            return ""
        lines = raw_traceback.splitlines()
        if len(lines) > max_lines:
            lines = lines[-max_lines:]
        snipped = "\n".join(lines)
        encoded = snipped.encode("utf-8")
        if len(encoded) > max_bytes:
            encoded = encoded[-max_bytes:]
            snipped = encoded.decode("utf-8", errors="ignore")
        return snipped

    def log_execution_event(
        self,
        project_id: int,
        step_id: int,
        actor_from: str,
        actor_to: str,
        action_type: str,
        payload_json: Optional[Union[Dict, str]] = None,
        execution_time_ms: int = 0,
        tokens_used: int = 0,
        description: str = "",
        session_id: str = "",
        response: Optional[Union[Dict, str]] = None,
        error_traceback: str = "",
    ) -> int:
        af = actor_from.strip().upper()
        at = actor_to.strip().upper()
        if af not in self.VALID_ACTORS or at not in self.VALID_ACTORS:
            raise ValueError(f"Invalid actors '{actor_from}' -> '{actor_to}'. Must be in {self.VALID_ACTORS}")

        payload_str = self._json_text(payload_json, "{}", "payload_json")
        response_str = self._json_text(response, "{}", "response")

        query = """
        INSERT INTO execution_audit_log (
            project_id, step_id, session_id, actor, actor_from, actor_to, action_type,
            payload_sent, payload_json, response_received, error_traceback,
            execution_duration_ms, execution_time_ms, tokens_used, description
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?);
        """
        with self.get_connection() as conn:
            cursor = conn.execute(
                query,
                (
                    project_id,
                    step_id,
                    session_id or "",
                    af,
                    af,
                    at,
                    action_type.strip(),
                    payload_str,
                    payload_str,
                    response_str,
                    error_traceback or "",
                    execution_time_ms,
                    execution_time_ms,
                    tokens_used,
                    description.strip(),
                ),
            )
            return cursor.lastrowid

    def get_step_audit_trail(self, step_id: int) -> List[Dict[str, Any]]:
        query = "SELECT * FROM execution_audit_log WHERE step_id = ? ORDER BY log_id ASC;"
        with self.get_connection() as conn:
            rows = conn.execute(query, (step_id,)).fetchall()
            results = []
            for row in rows:
                r_dict = dict(row)
                r_dict["payload"] = json.loads(r_dict.get("payload_json") or r_dict.get("payload_sent") or "{}")
                results.append(r_dict)
            return results

    def get_recent_system_logs(self, project_id: int, limit: int = 50) -> List[Dict[str, Any]]:
        query = "SELECT * FROM execution_audit_log WHERE project_id = ? ORDER BY log_id DESC LIMIT ?;"
        with self.get_connection() as conn:
            rows = conn.execute(query, (project_id, limit)).fetchall()
            results = []
            for row in rows:
                r_dict = dict(row)
                r_dict["payload"] = json.loads(r_dict.get("payload_json") or r_dict.get("payload_sent") or "{}")
                results.append(r_dict)
            return results

    def get_failed_step_telemetry(self, step_id: int) -> Dict[str, Any]:
        cb = self.get_circuit_breaker(step_id)
        trail = self.get_step_audit_trail(step_id)
        return {
            "step_id": step_id,
            "circuit_breaker": cb,
            "audit_trail_count": len(trail),
            "latest_failure_reason": cb["last_failure_reason"] if cb else "",
            "events": trail,
        }

    def get_project_token_usage(self, project_id: int) -> Dict[str, Any]:
        query = """
        SELECT SUM(tokens_used) as total_tokens, SUM(execution_time_ms) as total_duration_ms, COUNT(*) as total_events
        FROM execution_audit_log
        WHERE project_id = ?;
        """
        with self.get_connection() as conn:
            row = conn.execute(query, (project_id,)).fetchone()
            return {
                "project_id": project_id,
                "total_tokens": row["total_tokens"] or 0,
                "total_duration_ms": row["total_duration_ms"] or 0,
                "total_events": row["total_events"] or 0,
            }

    def export_audit_log_json(
        self, project_id: int, export_path: Optional[Union[str, Path]] = None
    ) -> str:
        if export_path is None:
            target_path = BACKUPS_DIR / f"audit_log_project_{project_id}.json"
        else:
            target_path = Path(export_path)

        target_path.parent.mkdir(parents=True, exist_ok=True)
        logs = self.get_recent_system_logs(project_id, limit=10000)

        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(logs, f, indent=2, default=str)

        return str(target_path)
