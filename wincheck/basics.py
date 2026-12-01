r"""wincheck/basics.py - part of the Windows check (windows_verify.py): settings (the same as Pinky's), time limits, the dotnet command and the error class VerifyInfra.

VERSION 1.0.0  (2026-11-28: split out of windows_verify.py 1.3.1 word for word; no behaviour change)
"""

import os
import re
import sys
import time
import shutil
import signal
import datetime
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

import conductor_config as cfg

# ---- settings that MUST match Pinky (pinky_settings.py R1.1.0-m3) ---------------------------------------------
IMPLICIT_USINGS = "enable"
NULLABLE = "enable"
TEST_PACKAGES = (
    ("Microsoft.NET.Test.Sdk", "17.11.1"),
    ("xunit", "2.9.2"),
    ("xunit.runner.visualstudio", "2.8.2"),
)
PROJECT_FILE = "VerifyBuild.csproj"
TEST_FOLDER = "tests"
TEST_PROJECT_FILE = "VerifyTests.csproj"
TRX_FOLDER = "trx"
TRX_FILE = "results.trx"

# ---- time limits (seconds) ---------------------------------------------------------------------------------------
BUILD_TIMEOUT = cfg.WINDOWS_BUILD_TIMEOUT       # 300: the first build may download packages
TEST_TIMEOUT = cfg.WINDOWS_BUILD_TIMEOUT        # restore + build + run of the test project
RUN_TIMEOUT = cfg.WINDOWS_RUN_TIMEOUT           # 120 (config 2.6.0): one run of the finished program
KEEP_VERIFY_FOLDERS = 15                        # newest N verify folders are kept for inspection
FEEDBACK_MAX_LINES = cfg.ERROR_FEEDBACK_MAX_LINES
FEEDBACK_MAX_LINES_PER_TEST = 5
RUN_OUTPUT_MAX_CHARS = 20000
TIMING_TOLERANCE = cfg.PROGRAM_TIMING_TOLERANCE  # 0.3 s
UI_KINDS = ("winforms",)

DOTNET = [cfg.DOTNET_COMMAND]        # a list, so the self-check can put a stand-in program here
_ERROR_LINE = re.compile(r"\berror\s+[A-Za-z]{2,}\d+", re.IGNORECASE)
_FOLDER_NAME = re.compile(r"^.+__\d{8}_\d{6}_\d{6}$")


class VerifyInfra(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message
