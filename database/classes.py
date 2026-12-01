r"""database/classes.py - part of the database file (database_manager.py): classes (the finished files of a project).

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
from database.layout import (_FORBIDDEN_PATH_CHARS)


class ClassesPart:
    """Part of DatabaseManager: classes (the finished files of a project)."""

    # ==========================================================================
    # CLASSES
    # ==========================================================================

    @staticmethod
    def _normalize_relative_file_path(file_path: str) -> str:
        """Check a project-relative file path and return it with forward slashes.

        The capitalisation is kept (Pinky's file system is case-sensitive).
        Raises ValueError for absolute paths, '..' and characters NTFS forbids.
        """
        if not file_path or not str(file_path).strip():
            raise ValueError("file_path cannot be empty.")
        text = str(file_path).strip().replace("\\", "/")
        if text.startswith("/") or (len(text) > 1 and text[1] == ":"):
            raise ValueError(f"file_path '{file_path}' must be relative to the project, not absolute.")
        parts = [p for p in text.split("/") if p not in ("", ".")]
        if not parts:
            raise ValueError("file_path cannot be empty.")
        for part in parts:
            if part == "..":
                raise ValueError(f"file_path '{file_path}' may not contain '..'.")
            bad = _FORBIDDEN_PATH_CHARS.intersection(part)
            if bad:
                raise ValueError(
                    f"file_path '{file_path}' contains characters Windows does not allow: {''.join(sorted(bad))}"
                )
            if part.endswith(".") or part.endswith(" "):
                raise ValueError(f"file_path '{file_path}': names may not end with a dot or a space.")
        return "/".join(parts)

    def register_class(
        self,
        project_id: int,
        class_name: str,
        namespace: str,
        file_path: str,
        unit_type: str = "CLASS",
        description: str = "",
        dependencies: Optional[Union[List[str], str]] = None,
        members: Optional[Union[Dict[str, Any], str]] = None,
    ) -> int:
        clean_class_name = class_name.strip()
        if not clean_class_name:
            raise ValueError("class_name cannot be empty.")

        clean_unit_type = unit_type.strip().upper()
        if clean_unit_type not in self.VALID_UNIT_TYPES:
            raise ValueError(
                f"Invalid unit_type '{unit_type}'. Must be one of {sorted(self.VALID_UNIT_TYPES)}"
            )

        normalized_file_path = self._normalize_relative_file_path(file_path)
        dependencies_json_str = self._json_text(dependencies, "[]", "dependencies")
        members_json_str = self._json_text(members, "{}", "members")

        query = """
        INSERT INTO classes (
            project_id, class_name, unit_type, description, namespace, file_path,
            status, dependencies_json, members_json
        ) VALUES (?, ?, ?, ?, ?, ?, 'STAGED', ?, ?);
        """

        with self.get_connection() as conn:
            clash = conn.execute(
                "SELECT class_name FROM classes WHERE project_id = ? AND LOWER(file_path) = LOWER(?);",
                (project_id, normalized_file_path),
            ).fetchone()
            if clash:
                raise ValueError(
                    f"File '{normalized_file_path}' is already used by class '{clash['class_name']}' "
                    f"in project_id={project_id} (file names are compared ignoring capitals)."
                )
            try:
                cursor = conn.execute(
                    query,
                    (
                        project_id,
                        clean_class_name,
                        clean_unit_type,
                        description.strip(),
                        namespace.strip(),
                        normalized_file_path,
                        dependencies_json_str,
                        members_json_str,
                    ),
                )
                return cursor.lastrowid
            except sqlite3.IntegrityError as ie:
                raise ValueError(
                    f"Class '{clean_class_name}' in namespace '{namespace}' already exists for project_id={project_id}: {ie}"
                ) from ie

    def update_class_status(self, class_id: int, status: str) -> None:
        clean_status = status.strip().upper()
        if clean_status not in self.VALID_CLASS_STATUSES:
            raise ValueError(
                f"Invalid class status '{status}'. Must be one of {self.VALID_CLASS_STATUSES}"
            )

        query = """
        UPDATE classes
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE class_id = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (clean_status, class_id))
            if cursor.rowcount == 0:
                raise ValueError(f"No class record found with class_id={class_id}")

    def update_class_hash_and_size(
        self, class_id: int, file_hash: str, file_size_bytes: int
    ) -> None:
        if file_size_bytes < 0:
            raise ValueError(f"file_size_bytes cannot be negative (got {file_size_bytes}).")

        query = """
        UPDATE classes
        SET file_hash = ?, file_size_bytes = ?, updated_at = CURRENT_TIMESTAMP
        WHERE class_id = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (file_hash.strip(), file_size_bytes, class_id))
            if cursor.rowcount == 0:
                raise ValueError(f"No class record found with class_id={class_id}")

    def get_all_project_classes(self, project_id: int) -> List[Dict[str, Any]]:
        query = "SELECT * FROM classes WHERE project_id = ? ORDER BY class_name ASC;"
        with self.get_connection() as conn:
            rows = conn.execute(query, (project_id,)).fetchall()
            results = []
            for row in rows:
                c_dict = dict(row)
                c_dict["dependencies"] = json.loads(c_dict.get("dependencies_json") or "[]")
                c_dict["members"] = json.loads(c_dict.get("members_json") or "{}")
                results.append(c_dict)
            return results

    def get_class_by_id_or_name(
        self,
        class_id: Optional[int] = None,
        project_id: Optional[int] = None,
        class_name: Optional[str] = None,
    ) -> Optional[Dict[str, Any]]:
        if class_id is not None:
            query = "SELECT * FROM classes WHERE class_id = ?;"
            param = (class_id,)
        elif project_id is not None and class_name is not None:
            query = "SELECT * FROM classes WHERE project_id = ? AND LOWER(class_name) = LOWER(?);"
            param = (project_id, class_name.strip())
        else:
            raise ValueError("Must provide either class_id OR (project_id and class_name).")

        with self.get_connection() as conn:
            row = conn.execute(query, param).fetchone()
            if row is None:
                return None
            c_dict = dict(row)
            c_dict["dependencies"] = json.loads(c_dict.get("dependencies_json") or "[]")
            c_dict["members"] = json.loads(c_dict.get("members_json") or "{}")
            return c_dict
