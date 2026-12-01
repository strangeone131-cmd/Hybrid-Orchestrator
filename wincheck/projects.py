r"""wincheck/projects.py - part of the Windows check (windows_verify.py): project files (.csproj) and the verify folders.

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
from wincheck.basics import (IMPLICIT_USINGS, KEEP_VERIFY_FOLDERS, NULLABLE, PROJECT_FILE, TEST_FOLDER,
                             TEST_PACKAGES, VerifyInfra, _FOLDER_NAME)

# ======================================================================================
# project files
# ======================================================================================

def framework_for(ui: str = "") -> str:
    """net8.0, or net8.0-windows for a window class / window program (same rule as Pinky R1.2.0-m8)."""
    return cfg.TARGET_FRAMEWORK + (cfg.WINDOWS_TFM_SUFFIX if ui else "")


def make_csproj(entry_point: bool, ui: str = "", root_namespace: str = "") -> str:
    winforms = ui == "winforms"
    output = ("WinExe" if winforms else "Exe") if entry_point else "Library"
    lines = [
        '<Project Sdk="Microsoft.NET.Sdk">',
        "  <PropertyGroup>",
        f"    <OutputType>{output}</OutputType>",
        f"    <TargetFramework>{_xml_escape(framework_for(ui))}</TargetFramework>",
        f"    <ImplicitUsings>{IMPLICIT_USINGS}</ImplicitUsings>",
        f"    <Nullable>{NULLABLE}</Nullable>",
        "    <NuGetAudit>false</NuGetAudit>",
        "    <TreatWarningsAsErrors>false</TreatWarningsAsErrors>",
    ]
    if winforms:
        lines += ["    <UseWindowsForms>true</UseWindowsForms>",
                  "    <EnableWindowsTargeting>true</EnableWindowsTargeting>"]
        if root_namespace:
            lines.append(f"    <RootNamespace>{_xml_escape(root_namespace)}</RootNamespace>")
    lines += [
        "  </PropertyGroup>",
        "  <ItemGroup>",
        f'    <Compile Remove="{TEST_FOLDER}/**" />',
        "  </ItemGroup>",
        "</Project>",
    ]
    return "\n".join(lines) + "\n"


def make_test_csproj() -> str:
    lines = [
        '<Project Sdk="Microsoft.NET.Sdk">',
        "  <PropertyGroup>",
        f"    <TargetFramework>{_xml_escape(cfg.TARGET_FRAMEWORK)}</TargetFramework>",
        f"    <ImplicitUsings>{IMPLICIT_USINGS}</ImplicitUsings>",
        f"    <Nullable>{NULLABLE}</Nullable>",
        "    <IsPackable>false</IsPackable>",
        "    <IsTestProject>true</IsTestProject>",
        "    <NuGetAudit>false</NuGetAudit>",
        "  </PropertyGroup>",
        "  <ItemGroup>",
    ]
    for name, version in TEST_PACKAGES:
        lines.append(f'    <PackageReference Include="{name}" Version="{version}" />')
    lines += ["  </ItemGroup>", "  <ItemGroup>", f'    <ProjectReference Include="../{PROJECT_FILE}" />',
              "  </ItemGroup>", "</Project>"]
    return "\n".join(lines) + "\n"


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text.replace("\r\n", "\n"), encoding="utf-8", newline="\n")


def _safe_rel(name: str) -> str:
    text = (name or "").strip().replace("\\", "/")
    parts = [p for p in text.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts) or text.startswith("/") or ":" in text:
        raise VerifyInfra("VERIFY_ERROR", f"File name '{name}' is not a safe relative path.")
    return "/".join(parts)


def new_folder(label: str, root: Optional[Path] = None) -> Path:
    root = Path(root or cfg.VERIFY_DIR)
    root.mkdir(parents=True, exist_ok=True)
    safe = re.sub(r"[^A-Za-z0-9_.\-]", "_", label)[:60] or "verify"
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = root / f"{safe}__{stamp}"
    folder.mkdir()
    return folder


def cleanup_old_folders(root: Optional[Path] = None, keep: int = KEEP_VERIFY_FOLDERS) -> int:
    """Delete all but the newest 'keep' verify folders. Only touches folders this file created."""
    root = Path(root or cfg.VERIFY_DIR)
    if not root.is_dir():
        return 0
    folders = sorted([p for p in root.iterdir() if p.is_dir() and _FOLDER_NAME.match(p.name)],
                     key=lambda p: p.name.rsplit("__", 1)[1])
    removed = 0
    for old in (folders[:-keep] if keep > 0 else folders):
        shutil.rmtree(old, ignore_errors=True)
        removed += 1
    return removed
