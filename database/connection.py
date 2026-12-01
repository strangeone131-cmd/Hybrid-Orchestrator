r"""database/connection.py - part of the database file (database_manager.py): the connection, setting up the database file, snapshots and small helpers.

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
from database.layout import (DDL_STATEMENTS, REQUIRED_TABLE_COLUMNS, SCHEMA_VERSION)


class ConnectionPart:
    """Part of DatabaseManager: the connection, setting up the database file, snapshots and small helpers."""

    # ------------------------------------------------------------------
    # connection and set-up
    # ------------------------------------------------------------------
    @contextmanager
    def get_connection(self) -> Generator[sqlite3.Connection, None, None]:
        if not self.db_path.parent.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(self.db_path), timeout=self.busy_timeout)
        conn.row_factory = sqlite3.Row

        try:
            conn.execute("PRAGMA busy_timeout = 30000;")
            conn.execute("PRAGMA foreign_keys = ON;")
            yield conn
            conn.commit()
        except Exception as e:
            conn.rollback()
            if isinstance(e, sqlite3.Error):      # only genuine database problems get a stack trace
                self._log_exception(e)
            raise
        finally:
            conn.close()

    def _init_db(self) -> None:
        if not self.db_path.parent.exists():
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        is_new_file = not self.db_path.exists()

        # Enable WAL mode once on initialisation
        try:
            init_conn = sqlite3.connect(str(self.db_path), timeout=self.busy_timeout)
            init_conn.execute("PRAGMA journal_mode = WAL;")
            init_conn.execute("PRAGMA busy_timeout = 30000;")
            init_conn.commit()
            init_conn.close()
        except Exception as e:
            print(f"[DB WARNING] Could not switch the database to WAL mode: {e}", file=sys.stderr)

        with self.get_connection() as conn:
            # 1. Create any missing tables
            for ddl in DDL_STATEMENTS:
                conn.execute(ddl)

            # 2. Add columns that older database files lack
            for table_name, req_cols in REQUIRED_TABLE_COLUMNS.items():
                cursor = conn.execute(f"PRAGMA table_info({table_name});")
                existing_cols = {row[1] for row in cursor.fetchall()}
                for col_name, col_def in req_cols.items():
                    if col_name not in existing_cols:
                        try:
                            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {col_name} {col_def};")
                        except sqlite3.OperationalError:
                            pass

            # 3. Diagnostic probe
            probe_val = conn.execute("SELECT 1;").fetchone()[0]
            if probe_val != 1:
                raise RuntimeError("Database diagnostic probe failed: SELECT 1 did not return 1")

            # 4. Remember the layout version, then passive WAL checkpoint
            conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION};")
            conn.execute("PRAGMA wal_checkpoint(PASSIVE);")

        if is_new_file:
            print(f"[DB] Created new database: {self.db_path}")

    def backup_database_snapshot(
        self, backup_dir: Optional[Union[str, Path]] = None
    ) -> str:
        if backup_dir is None:
            target_backup_dir = BACKUPS_DIR / "db_snapshots"
        else:
            target_backup_dir = Path(backup_dir)

        target_backup_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
        snapshot_filename = f"conductor_control_backup_{timestamp}.db"
        snapshot_path = target_backup_dir / snapshot_filename

        with self.get_connection() as src_conn:
            src_conn.execute("PRAGMA wal_checkpoint(PASSIVE);")

            dest_conn = sqlite3.connect(str(snapshot_path))
            try:
                src_conn.backup(dest_conn)
            finally:
                dest_conn.close()

        self._apply_snapshot_retention(target_backup_dir, max_keep=10)

        return str(snapshot_path)

    @staticmethod
    def _apply_snapshot_retention(backup_dir: Path, max_keep: int = 10) -> None:
        snapshots = sorted(
            [f for f in backup_dir.glob("conductor_control_backup_*.db") if f.is_file()],
            key=lambda p: p.stat().st_mtime
        )
        if len(snapshots) > max_keep:
            files_to_remove = snapshots[:-max_keep]
            for file_path in files_to_remove:
                try:
                    file_path.unlink()
                except OSError:
                    pass

    @staticmethod
    def to_bool(val: Any) -> bool:
        if isinstance(val, bool):
            return val
        if isinstance(val, int):
            if val in (0, 1):
                return bool(val)
            raise ValueError(f"Integer value {val} cannot be cast to bool (expected 0 or 1).")
        if isinstance(val, str):
            clean = val.strip().lower()
            if clean in ("true", "1", "yes"):
                return True
            if clean in ("false", "0", "no"):
                return False
        raise ValueError(f"Cannot cast value {val} of type {type(val)} to boolean.")

    @staticmethod
    def from_bool(val: bool) -> int:
        if not isinstance(val, bool):
            raise TypeError(f"Expected bool, got {type(val)}")
        return 1 if val else 0

    def _log_exception(self, exc: Exception) -> None:
        tb_str = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
        print(f"[DAL ERROR] Database Transaction Failed: {exc}\n{tb_str}", file=sys.stderr)

    @staticmethod
    def _json_text(value: Any, default: str, what: str) -> str:
        """Turn a dict/list/JSON-string/None into JSON text, with a clear error if it is wrong."""
        if value is None:
            return default
        if isinstance(value, (dict, list)):
            return json.dumps(value)
        if isinstance(value, str):
            try:
                json.loads(value)
            except ValueError as e:
                raise ValueError(f"{what} is not valid JSON: {e}") from e
            return value
        raise TypeError(f"{what} must be a list/dictionary or a JSON string.")
