r"""database/projects.py - part of the database file (database_manager.py): projects.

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


class ProjectsPart:
    """Part of DatabaseManager: projects."""

    # ==========================================================================
    # PROJECTS
    # ==========================================================================

    def create_project(
        self,
        project_name: str,
        root_path: str,
        target_framework: str = TARGET_FRAMEWORK,
        description: str = "",
        config_override: Optional[Union[Dict, str]] = None,
    ) -> int:
        if not project_name or not project_name.strip():
            raise ValueError("Project name cannot be empty.")

        p_path = Path(root_path)
        if not p_path.exists():
            p_path.mkdir(parents=True, exist_ok=True)

        config_json_str = self._json_text(config_override, "{}", "config_override")

        query = """
        INSERT INTO projects (
            project_name, description, project_status, target_framework, root_path, config_override_json
        ) VALUES (?, ?, 'ACTIVE', ?, ?, ?);
        """

        with self.get_connection() as conn:
            if conn.execute("SELECT 1 FROM projects WHERE project_name = ?;", (project_name.strip(),)).fetchone():
                raise ValueError(f"A project named '{project_name.strip()}' already exists.")
            cursor = conn.execute(
                query,
                (
                    project_name.strip(),
                    description.strip(),
                    target_framework.strip(),
                    str(p_path),
                    config_json_str,
                ),
            )
            return cursor.lastrowid

    def list_selectable_projects(self, include_paused: bool = True) -> List[Dict[str, Any]]:
        if include_paused:
            query = "SELECT * FROM projects WHERE project_status IN ('ACTIVE', 'PAUSED') ORDER BY project_name ASC;"
        else:
            query = "SELECT * FROM projects WHERE project_status = 'ACTIVE' ORDER BY project_name ASC;"

        with self.get_connection() as conn:
            rows = conn.execute(query).fetchall()
            results = []
            for row in rows:
                p_dict = dict(row)
                p_dict["config_override"] = json.loads(p_dict.get("config_override_json") or "{}")
                results.append(p_dict)
            return results

    def get_project(
        self, project_id: Optional[int] = None, project_name: Optional[str] = None
    ) -> Optional[Dict[str, Any]]:
        if project_id is None and project_name is None:
            raise ValueError("Must provide either project_id or project_name to get_project.")

        if project_id is not None:
            query = "SELECT * FROM projects WHERE project_id = ?;"
            param = (project_id,)
        else:
            query = "SELECT * FROM projects WHERE project_name = ?;"
            param = (project_name,)

        with self.get_connection() as conn:
            row = conn.execute(query, param).fetchone()
            if row is None:
                return None
            p_dict = dict(row)
            p_dict["config_override"] = json.loads(p_dict.get("config_override_json") or "{}")
            return p_dict

    def update_project_status(self, project_id: int, new_status: str) -> None:
        status_clean = new_status.strip().upper()
        if status_clean not in self.VALID_PROJECT_STATUSES:
            raise ValueError(
                f"Invalid project status '{new_status}'. Must be one of {self.VALID_PROJECT_STATUSES}"
            )

        query = """
        UPDATE projects
        SET project_status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE project_id = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (status_clean, project_id))
            if cursor.rowcount == 0:
                raise ValueError(f"No project found with project_id={project_id}")

    def delete_project(
        self, project_id: int, confirm_project_name: Optional[str] = None
    ) -> bool:
        project = self.get_project(project_id=project_id)
        if not project:
            raise ValueError(f"Project with ID {project_id} does not exist.")

        if project["project_status"] != "ARCHIVED":
            raise ValueError(
                f"Cannot delete project '{project['project_name']}' in status '{project['project_status']}'. "
                "Project must be in 'ARCHIVED' status prior to deletion."
            )

        if confirm_project_name is not None:
            if confirm_project_name.strip() != project["project_name"]:
                raise ValueError(
                    f"Confirmation name mismatch. Provided '{confirm_project_name}', expected '{project['project_name']}'."
                )

        query = "DELETE FROM projects WHERE project_id = ?;"
        with self.get_connection() as conn:
            cursor = conn.execute(query, (project_id,))
            return cursor.rowcount > 0
