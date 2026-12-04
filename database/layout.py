r"""database/layout.py - part of the database file (database_manager.py): the table layout (SCHEMA_VERSION, the tables, columns added to older files, forbidden file-name characters).

VERSION 1.1.0  (model profile per attempt, CR 53; 1.0.0 2026-11-28: split out of database_manager.py 2.2.0 word for word)

CHANGELOG
---------
1.1.0  2026-12-04  two new columns in 'attempts': model_profile (the profile's name) and model_settings_json (its
                   settings), CR 53. An existing database file gets them automatically (REQUIRED_TABLE_COLUMNS, empty
                   for older tries). SCHEMA_VERSION unchanged (columns are added, nothing is removed).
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

SCHEMA_VERSION = 2          # stored in the database file (PRAGMA user_version)


# DDL for all tables. Retry limits are written in from the settings file.
DDL_STATEMENTS = [
    f"""
    CREATE TABLE IF NOT EXISTS projects (
        project_id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_name TEXT NOT NULL UNIQUE,
        description TEXT DEFAULT '',
        project_status TEXT NOT NULL DEFAULT 'ACTIVE',
        target_framework TEXT NOT NULL DEFAULT '{TARGET_FRAMEWORK}',
        root_path TEXT NOT NULL,
        config_override_json TEXT DEFAULT '{{}}',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS classes (
        class_id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        class_name TEXT NOT NULL,
        unit_type TEXT NOT NULL DEFAULT 'CLASS',
        description TEXT DEFAULT '',
        namespace TEXT NOT NULL,
        file_path TEXT NOT NULL,
        file_hash TEXT DEFAULT '',
        file_size_bytes INTEGER DEFAULT 0,
        status TEXT NOT NULL DEFAULT 'STAGED',
        dependencies_json TEXT DEFAULT '[]',
        members_json TEXT DEFAULT '{}',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE,
        UNIQUE (project_id, namespace, class_name)
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS pipeline_queue (
        step_id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER NOT NULL,
        step_order INTEGER NOT NULL,
        step_name TEXT NOT NULL,
        description TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'PENDING',
        spec_prompt TEXT NOT NULL,
        prerequisite_step_ids_json TEXT DEFAULT '[]',
        rollback_snapshot_path TEXT DEFAULT '',
        class_name TEXT DEFAULT '',
        filename TEXT DEFAULT '',
        namespace TEXT DEFAULT '',
        unit_type TEXT DEFAULT 'CLASS',
        language TEXT DEFAULT 'csharp',
        test_cases_json TEXT DEFAULT '[]',
        work_order_json TEXT DEFAULT '{}',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (project_id) REFERENCES projects(project_id) ON DELETE CASCADE
    );
    """,
    f"""
    CREATE TABLE IF NOT EXISTS circuit_breakers (
        breaker_id INTEGER PRIMARY KEY AUTOINCREMENT,
        step_id INTEGER NOT NULL UNIQUE,
        cloud_escalations INTEGER DEFAULT 0,
        max_cloud_escalations INTEGER DEFAULT {MAX_ROUNDS},
        pinky_local_retries INTEGER DEFAULT 0,
        max_pinky_retries INTEGER DEFAULT {PINKY_TRIES_PER_ROUND},
        is_tripped INTEGER DEFAULT 0,
        last_failure_reason TEXT DEFAULT '',
        description TEXT DEFAULT '',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (step_id) REFERENCES pipeline_queue(step_id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS execution_audit_log (
        log_id INTEGER PRIMARY KEY AUTOINCREMENT,
        project_id INTEGER DEFAULT 0,
        step_id INTEGER NOT NULL,
        session_id TEXT DEFAULT '',
        actor TEXT DEFAULT '',
        actor_from TEXT DEFAULT '',
        actor_to TEXT DEFAULT '',
        action_type TEXT DEFAULT '',
        payload_sent TEXT DEFAULT '{}',
        payload_json TEXT DEFAULT '{}',
        response_received TEXT DEFAULT '{}',
        error_traceback TEXT DEFAULT '',
        execution_duration_ms INTEGER DEFAULT 0,
        execution_time_ms INTEGER DEFAULT 0,
        token_usage_json TEXT DEFAULT '{}',
        tokens_used INTEGER DEFAULT 0,
        description TEXT DEFAULT '',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (step_id) REFERENCES pipeline_queue(step_id) ON DELETE CASCADE
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS tool_catalog (
        tool_id INTEGER PRIMARY KEY AUTOINCREMENT,
        tool_name TEXT NOT NULL UNIQUE,
        domain TEXT NOT NULL,
        description TEXT DEFAULT '',
        parameters_json TEXT DEFAULT '{}',
        returns_json TEXT DEFAULT '{}',
        status TEXT NOT NULL DEFAULT 'ACTIVE',
        is_active INTEGER DEFAULT 1,
        execution_path TEXT DEFAULT '',
        last_synced DATETIME DEFAULT CURRENT_TIMESTAMP,
        last_synced_at TEXT DEFAULT '',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
    );
    """,
    """
    CREATE TABLE IF NOT EXISTS attempts (
        attempt_id INTEGER PRIMARY KEY AUTOINCREMENT,
        step_id INTEGER NOT NULL,
        round_no INTEGER NOT NULL,
        try_no INTEGER NOT NULL,
        status TEXT NOT NULL DEFAULT 'RUNNING',
        stage_reached TEXT DEFAULT '',
        prompt_text TEXT DEFAULT '',
        previous_code TEXT DEFAULT '',
        previous_error TEXT DEFAULT '',
        guidance_text TEXT DEFAULT '',
        code_returned TEXT DEFAULT '',
        tests_used TEXT DEFAULT '',
        build_output TEXT DEFAULT '',
        test_output TEXT DEFAULT '',
        tests_passed INTEGER DEFAULT 0,
        tests_failed INTEGER DEFAULT 0,
        windows_build_output TEXT DEFAULT '',
        windows_test_output TEXT DEFAULT '',
        failure_summary TEXT DEFAULT '',
        generation_ms INTEGER DEFAULT 0,
        build_ms INTEGER DEFAULT 0,
        test_ms INTEGER DEFAULT 0,
        windows_ms INTEGER DEFAULT 0,
        model_name TEXT DEFAULT '',
        worker_version TEXT DEFAULT '',
        model_profile TEXT DEFAULT '',
        model_settings_json TEXT DEFAULT '{}',
        started_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        finished_at DATETIME,
        FOREIGN KEY (step_id) REFERENCES pipeline_queue(step_id) ON DELETE CASCADE
    );
    """,
    "CREATE INDEX IF NOT EXISTS idx_attempts_step ON attempts(step_id, attempt_id);",
    """
    CREATE TABLE IF NOT EXISTS gemini_guidance (
        guidance_id INTEGER PRIMARY KEY AUTOINCREMENT,
        step_id INTEGER NOT NULL,
        after_round INTEGER NOT NULL,
        guidance_text TEXT NOT NULL,
        root_cause TEXT DEFAULT '',
        target_section TEXT DEFAULT '',
        raw_response TEXT DEFAULT '',
        model_name TEXT DEFAULT '',
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (step_id) REFERENCES pipeline_queue(step_id) ON DELETE CASCADE
    );
    """,
]

# Columns added to older database files automatically.
REQUIRED_TABLE_COLUMNS = {
    'pipeline_queue': {
        'class_name': "TEXT DEFAULT ''",
        'filename': "TEXT DEFAULT ''",
        'namespace': "TEXT DEFAULT ''",
        'unit_type': "TEXT DEFAULT 'CLASS'",
        'language': "TEXT DEFAULT 'csharp'",
        'test_cases_json': "TEXT DEFAULT '[]'",
        'work_order_json': "TEXT DEFAULT '{}'",
    },
    'circuit_breakers': {
        'max_cloud_escalations': f'INTEGER DEFAULT {MAX_ROUNDS}',
        'max_pinky_retries': f'INTEGER DEFAULT {PINKY_TRIES_PER_ROUND}',
        'pinky_local_retries': 'INTEGER DEFAULT 0',
        'is_tripped': 'INTEGER DEFAULT 0',
        'last_failure_reason': "TEXT DEFAULT ''",
        'description': "TEXT DEFAULT ''"
    },
    'execution_audit_log': {
        'project_id': 'INTEGER DEFAULT 0',
        'actor_from': "TEXT DEFAULT ''",
        'actor_to': "TEXT DEFAULT ''",
        'action_type': "TEXT DEFAULT ''",
        'payload_sent': "TEXT DEFAULT '{}'",
        'payload_json': "TEXT DEFAULT '{}'",
        'response_received': "TEXT DEFAULT '{}'",
        'error_traceback': "TEXT DEFAULT ''",
        'execution_duration_ms': 'INTEGER DEFAULT 0',
        'execution_time_ms': 'INTEGER DEFAULT 0',
        'token_usage_json': "TEXT DEFAULT '{}'",
        'tokens_used': 'INTEGER DEFAULT 0',
        'description': "TEXT DEFAULT ''",
        'created_at': 'DATETIME',
        'timestamp': 'DATETIME'
    },
    'attempts': {                                   # (1.1.0, CR 53)
        'model_profile': "TEXT DEFAULT ''",
        'model_settings_json': "TEXT DEFAULT '{}'",
    },
    'tool_catalog': {
        'is_active': 'INTEGER DEFAULT 1',
        'execution_path': "TEXT DEFAULT ''",
        'last_synced_at': "TEXT DEFAULT ''"
    }
}

# Characters Windows/NTFS will not allow in a file or folder name.
_FORBIDDEN_PATH_CHARS = set('<>:"|?*')
