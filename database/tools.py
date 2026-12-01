r"""database/tools.py - part of the database file (database_manager.py): the universal tool catalog.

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


class ToolsPart:
    """Part of DatabaseManager: the universal tool catalog."""

    # ==========================================================================
    # UNIVERSAL TOOL CATALOG (unchanged from version 1.0.0)
    # ==========================================================================

    def sync_tool_catalog(self, tools_manifest: List[Dict[str, Any]]) -> Dict[str, int]:
        if not isinstance(tools_manifest, list):
            raise TypeError("tools_manifest must be a list of tool dictionaries.")

        synced_tool_names = set()
        added_or_updated = 0

        with self.get_connection() as conn:
            for tool in tools_manifest:
                t_name = tool.get("tool_name", "").strip()
                if not t_name:
                    continue
                synced_tool_names.add(t_name)

                domain = tool.get("domain", "GENERAL").strip().upper()
                desc = tool.get("description", "").strip()
                exec_path = tool.get("execution_path", "").strip()
                is_act = 1 if tool.get("is_active", True) else 0
                status_str = "ACTIVE" if is_act == 1 else "DEPRECATED"

                params = tool.get("parameters", {})
                returns = tool.get("returns", {})
                params_str = json.dumps(params) if isinstance(params, (dict, list)) else str(params)
                returns_str = json.dumps(returns) if isinstance(returns, (dict, list)) else str(returns)

                query = """
                INSERT INTO tool_catalog (
                    tool_name, domain, description, parameters_json, returns_json,
                    status, is_active, execution_path, last_synced, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP, CURRENT_TIMESTAMP)
                ON CONFLICT(tool_name) DO UPDATE SET
                    domain = excluded.domain,
                    description = excluded.description,
                    parameters_json = excluded.parameters_json,
                    returns_json = excluded.returns_json,
                    status = excluded.status,
                    is_active = excluded.is_active,
                    execution_path = excluded.execution_path,
                    last_synced = CURRENT_TIMESTAMP,
                    updated_at = CURRENT_TIMESTAMP;
                """
                conn.execute(
                    query,
                    (t_name, domain, desc, params_str, returns_str, status_str, is_act, exec_path),
                )
                added_or_updated += 1

            deprecated_count = 0
            if synced_tool_names:
                all_tools = conn.execute("SELECT tool_name FROM tool_catalog;").fetchall()
                for r in all_tools:
                    name = r["tool_name"]
                    if name not in synced_tool_names:
                        conn.execute(
                            "UPDATE tool_catalog SET is_active = 0, status = 'DEPRECATED', updated_at = CURRENT_TIMESTAMP WHERE tool_name = ?;",
                            (name,),
                        )
                        deprecated_count += 1

            active_row = conn.execute("SELECT COUNT(*) as cnt FROM tool_catalog WHERE is_active = 1;").fetchone()

            return {
                "added_or_updated": added_or_updated,
                "deprecated": deprecated_count,
                "total_active": active_row["cnt"],
            }

    def get_available_tools(self, active_only: bool = True) -> List[Dict[str, Any]]:
        if active_only:
            query = "SELECT * FROM tool_catalog WHERE is_active = 1 AND status = 'ACTIVE' ORDER BY tool_name ASC;"
        else:
            query = "SELECT * FROM tool_catalog ORDER BY tool_name ASC;"

        with self.get_connection() as conn:
            rows = conn.execute(query).fetchall()
            results = []
            for row in rows:
                t_dict = dict(row)
                t_dict.pop("execution_path", None)  # Path-Stripped Safety for LLM Prompts
                t_dict["parameters"] = json.loads(t_dict.get("parameters_json") or "{}")
                t_dict["returns"] = json.loads(t_dict.get("returns_json") or "{}")
                results.append(t_dict)
            return results

    def get_tool_by_name(self, tool_name: str) -> Optional[Dict[str, Any]]:
        query = "SELECT * FROM tool_catalog WHERE tool_name = ?;"
        with self.get_connection() as conn:
            row = conn.execute(query, (tool_name.strip(),)).fetchone()
            if row is None:
                return None
            t_dict = dict(row)
            t_dict["parameters"] = json.loads(t_dict.get("parameters_json") or "{}")
            t_dict["returns"] = json.loads(t_dict.get("returns_json") or "{}")
            return t_dict

    def update_tool_status(self, tool_name: str, status_or_active: Union[str, bool]) -> None:
        if isinstance(status_or_active, bool):
            is_act = 1 if status_or_active else 0
            status_str = "ACTIVE" if is_act == 1 else "DEPRECATED"
        elif isinstance(status_or_active, str):
            status_str = status_or_active.strip().upper()
            is_act = 1 if status_str == "ACTIVE" else 0
        else:
            raise TypeError("status_or_active must be a boolean or string.")

        query = """
        UPDATE tool_catalog
        SET status = ?, is_active = ?, updated_at = CURRENT_TIMESTAMP
        WHERE tool_name = ?;
        """
        with self.get_connection() as conn:
            cursor = conn.execute(query, (status_str, is_act, tool_name.strip()))
            if cursor.rowcount == 0:
                raise ValueError(f"No tool found in catalog with tool_name='{tool_name}'")

    def export_master_tool_catalog_json(
        self, export_path: Optional[Union[str, Path]] = None
    ) -> str:
        if export_path is None:
            target_path = TOOLS_DIR / "tool_catalog_master.json"
        else:
            target_path = Path(export_path)

        target_path.parent.mkdir(parents=True, exist_ok=True)
        tools = self.get_available_tools(active_only=False)

        with open(target_path, "w", encoding="utf-8") as f:
            json.dump(tools, f, indent=2, default=str)

        return str(target_path)
