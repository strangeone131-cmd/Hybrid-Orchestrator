"""pinky_engine.py - Pinky: the logic of ONE attempt (no web server in here).

VERSION R1.5.0   (rebuild line; model settings from the conductor, CR 53)

One attempt = write one C# class with the local LLM, put it in a FRESH folder together
with the project's already-committed classes, build it with dotnet, report back.
Pinky never counts retries and never decides what happens next: the conductor does.

Stages:  GENERATION -> BUILD -> TEST (TEST runs only when the conductor sends a test file).

Result status the conductor will see:
  SUCCESS      the class was written, built and (if tests were sent) every test passed
  FAILED       the code is the problem (no code found, reply cut off, build errors, tests that do not
               compile against the class, failing tests, a test run that never ends)
  INFRA_ERROR  the machinery is the problem (bad request, Ollama down or too slow, dotnet
               missing or hung, NuGet unreachable). The conductor must stop and tell the
               user, and must NOT count it as a code attempt.

CHANGELOG
---------
R1.5.0  2026-12-04
  * THE CONDUCTOR CHOOSES THE MODEL AND ITS SETTINGS (CR 53, backlog A2; roadmap section 36 item 2). New optional
    request fields:
        'model'    the Ollama model name; it MUST be on the approved list (pinky_settings.APPROVED_MODELS_FILE,
                   read for every request); anything else = BAD_REQUEST and nothing is loaded
        'options'  num_ctx, num_predict, temperature, temperature_step, temperature_max, top_p, top_k, timeout
                   (each checked; an unknown name = BAD_REQUEST)
        'profile'  the conductor's name for these settings (only echoed back, for the records)
    With 'model', 'think' is used exactly as sent (null/left out = not sent to Ollama: a model that cannot think).
    Without 'model' (an older conductor) everything is as before: pinky_settings' values.
  * The prompt-size checks, the temperature rise per try and the reply time limit use the request's settings
    (the time limit never above OLLAMA_TIMEOUT). The answer reports the model, window, reply limit and profile used.
  * approved_models() for the worker's /health.
R1.4.0-moe  2026-11-28
  * THINKING CONTROL (CR 8; needed for the Qwen 3.6 coder test, pinky_settings R1.4.0-moe). New optional request
    field 'think' (true/false). It is sent to Ollama per request (no model reload). When the request has no 'think'
    field (or null), pinky_settings.THINK is used; THINK None = the field is not sent at all (models that cannot
    think). Any other value = BAD_REQUEST. The value used is returned as 'think' in the answer.
  * Purpose: the conductor decides when the model thinks (e.g. on for planning, off for coding); until the
    conductor sends it, the setting applies (False for the test). Nothing else changed.
R1.3.0-m9  2026-11-28
  * NO AI INSTRUCTIONS ON PINKY ANY MORE (user's principle: Pinky is a tool; the conductor is the controller, so a
    new kind of task never needs a Pinky update). The standing instructions ("You are pinky-coder ...", rules 1-7)
    and the wrapping headings around the prompt (TYPE TO WRITE, SPECIFICATION, EXISTING TYPES, YOUR PREVIOUS
    ATTEMPT, ERROR FROM THAT ATTEMPT, ADVICE ...) moved to the conductor's language pack (work_order.py).
  * New request fields 'system_text' and 'user_text': the COMPLETE texts the model reads. Pinky passes them to
    Ollama unchanged (system field and prompt). Both are required unless 'code_override' is set (no model call);
    a request without them is BAD_REQUEST, so nothing can run on hidden Pinky rules.
  * The older text fields (prompt, previous_code, last_error, guidance, dependency_signatures) are no longer read.
    Limits: system_text up to MAX_PROMPT_CHARS / 3, user_text up to MAX_PROMPT_CHARS (pinky_settings unchanged).
  * Unchanged machinery: the 8192-token window and the size check before and after the call, the code taken from
    the first fenced block, fresh-folder build and tests, time limits, all result kinds.
R1.2.1-m8  2026-11-26
  * Window parts (ui_framework set) are built with S.WINDOWS_DOTNET_COMMAND (Microsoft's SDK in dotnet_ms, with
    DOTNET_ROOT pointing at it); Ubuntu's dotnet cannot build Windows Forms (MSB4019). If that SDK is missing the
    attempt is INFRA_ERROR / DOTNET_MISSING (not counted). Console and logic classes: unchanged (system dotnet).
  * deep health also reports the window SDK's version (windows_dotnet_version).
R1.2.0-m8  2026-11-26
  * WINDOW PROGRAMS (milestone 8). New request field 'ui_framework': "" (default: a console / library class,
    exactly as before) or "winforms" (a window class, or the entry point of a Windows Forms program).
    With "winforms" the project file gets TargetFramework <framework>-windows (net8.0-windows), UseWindowsForms
    and EnableWindowsTargeting (the last one lets Linux build Windows-only code). The entry point is built as
    WinExe, every other class as a Library; RootNamespace = the class's namespace (ApplicationConfiguration,
    which a winforms Main calls, is generated into the root namespace); UseAppHost false (no .exe launcher is
    needed for a build check). Pinky cannot OPEN a window, so these attempts are BUILD-ONLY:
    test_code with ui_framework "winforms" is refused (BAD_REQUEST). The ZenBook builds, runs and checks them.
    Logic classes of a window program are sent without ui_framework and stay plain net8.0 with xUnit tests.
  * The model's instructions get one extra line for winforms ("part of a Windows Forms program ...").
  * A build that fails because NuGet cannot deliver a package (NU1101/NU1102/NU1103, e.g. the Windows Desktop
    targeting pack) is now RESTORE_FAILED (machinery, not counted), like NU1301 before.
  * The answer carries 'ui_framework' and the real target framework used ('target_framework_used').
R1.1.0-m3  2026-11-24
  * TEST stage. The request may carry 'test_code' (a complete xUnit test file written by the conductor from
    Gemini's test cases) and 'test_filename'. After a good build, Pinky creates a test project in the
    sub-folder 'tests' of the attempt folder (xunit, referencing the class project) and runs 'dotnet test'.
    Results are read from a .trx file, not from console text. New FAILED kinds: TESTS_FAILED (feedback names
    each failed test with expected/actual), TEST_BUILD_FAILED (tests do not compile against the class),
    TEST_TIMEOUT (tests hang after a good build: blamed on the code). New INFRA_ERROR kinds:
    NO_TESTS_FOUND, TEST_RUNNER_ERROR; RESTORE_FAILED also covers missing test packages.
  * Testing hook 'code_override': when present, no model call is made and this code is built and tested
    instead (lets the harness itself be checked with known-good and known-bad code).
  * ENTRY_POINT classes cannot be tested yet (BAD_REQUEST if test_code is sent).
  * The class project ignores the 'tests' folder; time limits re-split (see pinky_settings.py).
R1.0.0-m2  2026-11-24
  * New. Replaces the generation/build code in the old pinky_worker.py (v24), whose faults were:
    one shared staging folder never cleaned (stale files compiled into every build), 60 s
    Ollama and 30 s build limits (first builds always timed out), no context size set
    (long prompts silently cut), instructions glued into the prompt, dotnet cache folders not
    passed, and every failure reported the same way.
  * Instructions go in Ollama's 'system' field; the code is taken from the FIRST fenced block.
  * Prompt-size pre-check, and a check afterwards that the model really saw the whole prompt.
  * Library build for every type except ENTRY_POINT (built as an Exe so a missing Main is
    caught here). The non-entry rule "no Main" is enforced by the conductor.
  * Timeouts, a missing dotnet and an unreachable NuGet are INFRA_ERROR, not code failures.
  * Build runs in its own process group; on a timeout the whole group is killed.
"""

import os
import re
import json
import time
import shutil
import signal
import socket
import datetime
import subprocess
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

import pinky_settings as S

WORKER_VERSION = "R1.5.0"

# Types the local model is asked to write. (MANIFEST is a project file, not written by the model.)
LLM_UNIT_TYPES = {"CLASS", "INTERFACE", "ENUM", "STRUCT", "RECORD", "ENTRY_POINT"}

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_NAMESPACE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(\.[A-Za-z_][A-Za-z0-9_]*)*$")
_PATH_OK = re.compile(r"^[A-Za-z0-9_\-. /]+$")
_PKG_NAME = re.compile(r"^[A-Za-z0-9_.\-]+$")
_PKG_VER = re.compile(r"^[0-9A-Za-z_.\-*\[\],()]+$")
_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+#.\-]*)[ \t]*\r?\n(.*?)```", re.DOTALL)
_ERROR_LINE = re.compile(r"\berror\s+[A-Za-z]{2,}\d+", re.IGNORECASE)
_PROJECT_FILE = "AttemptBuild.csproj"
_TEST_PROJECT_FILE = "AttemptTests.csproj"
_TRX_FOLDER = "trx"
_TRX_FILE = "results.trx"


class EngineError(Exception):
    """A machinery problem (not a code problem). 'kind' is a short capital-letter code."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind
        self.message = message


# ======================================================================================
# request checking
# ======================================================================================

def _safe_relative_cs_path(value: Any, what: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EngineError("BAD_REQUEST", f"{what} is missing.")
    text = value.strip().replace("\\", "/")
    if text.startswith("/") or ":" in text:
        raise EngineError("BAD_REQUEST", f"{what} '{value}' must be a relative path.")
    parts = [p for p in text.split("/") if p not in ("", ".")]
    if not parts or any(p == ".." for p in parts):
        raise EngineError("BAD_REQUEST", f"{what} '{value}' is not a valid relative path.")
    clean = "/".join(parts)
    if not _PATH_OK.match(clean):
        raise EngineError("BAD_REQUEST", f"{what} '{value}' contains characters that are not allowed.")
    if not clean.lower().endswith(".cs"):
        raise EngineError("BAD_REQUEST", f"{what} '{value}' must end in .cs")
    return clean


def _text_field(req: Dict[str, Any], key: str, limit: int) -> str:
    val = req.get(key, "")
    if val is None:
        return ""
    if not isinstance(val, str):
        raise EngineError("BAD_REQUEST", f"'{key}' must be text.")
    if len(val) > limit:
        raise EngineError("BAD_REQUEST", f"'{key}' is too long ({len(val)} characters, limit {limit}).")
    return val


def approved_models() -> List[str]:
    """(R1.5.0) The models a request may use: approved_models.json next to pinky_settings.py; no file = MODEL_NAME."""
    path = Path(S.APPROVED_MODELS_FILE)
    if not path.is_file():
        return [S.MODEL_NAME]
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise EngineError("SETTINGS_ERROR", f"The approved model list {path} cannot be read as JSON: {e}")
    names = data.get("approved_models") if isinstance(data, dict) else None
    if not isinstance(names, list) or not all(isinstance(n, str) and n.strip() for n in names):
        raise EngineError("SETTINGS_ERROR", f"In {path}, 'approved_models' must be a list of model names.")
    return [n.strip() for n in names]


def _is_approved(model: str, approved: List[str]) -> bool:
    wanted = {model, model if ":" in model else model + ":latest"}
    return any(a in wanted or (":" not in a and a + ":latest" in wanted) for a in approved)


_OPTION_NAMES = ("num_ctx", "num_predict", "temperature", "temperature_step", "temperature_max", "top_p", "top_k",
                 "timeout")


def llm_settings(req: Dict[str, Any], will_generate: bool) -> Dict[str, Any]:
    """(R1.5.0) The model and settings for this attempt: from the request when it names a model, else Pinky's own."""
    model = req.get("model")
    if model is None or (isinstance(model, str) and not model.strip()):
        return {"from_request": False, "profile": "", "model": S.MODEL_NAME, "num_ctx": S.NUM_CTX,
                "num_predict": S.NUM_PREDICT, "temperature": S.TEMPERATURE_BASE, "temperature_step": S.TEMPERATURE_STEP,
                "temperature_max": S.TEMPERATURE_MAX, "top_p": None, "top_k": None, "timeout": S.OLLAMA_TIMEOUT}
    if not isinstance(model, str) or len(model) > 128 or not re.match(r"^[A-Za-z0-9][A-Za-z0-9._:/-]*$", model):
        raise EngineError("BAD_REQUEST", "'model' must be a model name such as qwen3.6:35b.")
    model = model.strip()
    if will_generate:
        approved = approved_models()
        if not _is_approved(model, approved):
            raise EngineError("BAD_REQUEST", f"The model '{model}' is not on Pinky's approved list "
                                             f"({', '.join(approved) or 'empty'}). Nothing was loaded. Add it to "
                                             f"{S.APPROVED_MODELS_FILE.name} on Pinky first.")
    opts = req.get("options") or {}
    if not isinstance(opts, dict):
        raise EngineError("BAD_REQUEST", "'options' must be an object.")
    unknown = sorted(set(opts) - set(_OPTION_NAMES))
    if unknown:
        raise EngineError("BAD_REQUEST", f"unknown option(s): {', '.join(unknown)} (allowed: {', '.join(_OPTION_NAMES)}).")

    def num(key: str, default, lo, hi, whole: bool = False):
        v = opts.get(key, default)
        if v is None:
            return None
        if isinstance(v, bool) or not isinstance(v, (int, float)) or (whole and not isinstance(v, int)):
            raise EngineError("BAD_REQUEST", f"option '{key}' must be a {'whole ' if whole else ''}number.")
        if not lo <= v <= hi:
            raise EngineError("BAD_REQUEST", f"option '{key}' is {v}; it must be between {lo} and {hi}.")
        return v

    num_ctx = num("num_ctx", S.NUM_CTX, S.MIN_NUM_CTX, S.MAX_NUM_CTX, whole=True)
    num_predict = num("num_predict", S.NUM_PREDICT, 16, num_ctx - 1, whole=True)
    temperature = num("temperature", S.TEMPERATURE_BASE, 0, S.MAX_TEMPERATURE)
    step = num("temperature_step", 0.0, 0, 1) or 0.0
    t_max = num("temperature_max", temperature, temperature, S.MAX_TEMPERATURE)
    return {"from_request": True, "profile": str(req.get("profile") or "")[:64], "model": model,
            "num_ctx": num_ctx, "num_predict": num_predict, "temperature": temperature, "temperature_step": step,
            "temperature_max": t_max, "top_p": num("top_p", None, 0, 1), "top_k": num("top_k", None, 1, 1000, True),
            "timeout": min(float(num("timeout", S.OLLAMA_TIMEOUT, 1, 3600)), float(S.OLLAMA_TIMEOUT))}


def validate_request(req: Any) -> Dict[str, Any]:
    """Check the conductor's request. Returns a cleaned copy or raises EngineError(BAD_REQUEST/UNSUPPORTED_LANGUAGE)."""
    if not isinstance(req, dict):
        raise EngineError("BAD_REQUEST", "The request body must be a JSON object.")

    attempt_id = str(req.get("attempt_id", "")).strip()
    if not attempt_id or len(attempt_id) > 80:
        raise EngineError("BAD_REQUEST", "attempt_id is required (1 to 80 characters).")

    language = str(req.get("language", "csharp")).strip().lower()
    if language not in ("csharp", "cs", "c#"):
        raise EngineError("UNSUPPORTED_LANGUAGE", f"language '{language}' is not supported yet (only C#).")

    unit_type = str(req.get("unit_type", "CLASS")).strip().upper()
    if unit_type not in LLM_UNIT_TYPES:
        raise EngineError("BAD_REQUEST", f"unit_type '{unit_type}' is not one of {sorted(LLM_UNIT_TYPES)}.")

    class_name = str(req.get("class_name", "")).strip()
    if not _IDENT.match(class_name):
        raise EngineError("BAD_REQUEST", f"class_name '{class_name}' is not a valid C# name.")

    namespace = str(req.get("namespace", "") or "").strip()
    if namespace and not _NAMESPACE.match(namespace):
        raise EngineError("BAD_REQUEST", f"namespace '{namespace}' is not a valid C# namespace.")

    filename = _safe_relative_cs_path(req.get("filename"), "filename")

    # the model's complete instructions come from the conductor (R1.3.0-m9); Pinky adds nothing to them
    system_text = _text_field(req, "system_text", S.MAX_PROMPT_CHARS // 3)
    user_text = _text_field(req, "user_text", S.MAX_PROMPT_CHARS)

    context_files: List[Dict[str, str]] = []
    raw_ctx = req.get("context_files") or []
    if not isinstance(raw_ctx, list):
        raise EngineError("BAD_REQUEST", "context_files must be a list.")
    if len(raw_ctx) > S.MAX_CONTEXT_FILES:
        raise EngineError("BAD_REQUEST", f"too many context_files (limit {S.MAX_CONTEXT_FILES}).")
    seen = {filename.lower()}
    for item in raw_ctx:
        if not isinstance(item, dict):
            raise EngineError("BAD_REQUEST", "each context file must be an object with filename and code.")
        cf_name = _safe_relative_cs_path(item.get("filename"), "context file name")
        if cf_name.lower() in seen:
            raise EngineError("BAD_REQUEST", f"context file '{cf_name}' clashes with another file in this attempt.")
        seen.add(cf_name.lower())
        code = item.get("code", "")
        if not isinstance(code, str) or len(code) > S.MAX_FILE_CHARS:
            raise EngineError("BAD_REQUEST", f"context file '{cf_name}' has no text or is too long.")
        context_files.append({"filename": cf_name, "code": code})

    packages: List[Dict[str, str]] = []
    raw_pk = req.get("packages") or []
    if not isinstance(raw_pk, list):
        raise EngineError("BAD_REQUEST", "packages must be a list.")
    for pk in raw_pk:
        if not isinstance(pk, dict):
            raise EngineError("BAD_REQUEST", "each package must be an object with name and version.")
        name, ver = str(pk.get("name", "")).strip(), str(pk.get("version", "")).strip()
        if not _PKG_NAME.match(name) or not _PKG_VER.match(ver):
            raise EngineError("BAD_REQUEST", f"package '{name}' version '{ver}' is not valid.")
        packages.append({"name": name, "version": ver})

    framework = str(req.get("target_framework", S.TARGET_FRAMEWORK)).strip()
    if not re.match(r"^net\d+\.\d+$", framework):
        raise EngineError("BAD_REQUEST", f"target_framework '{framework}' is not valid (example: net8.0).")

    ui_framework = str(req.get("ui_framework", "") or "").strip().lower()
    if ui_framework and ui_framework not in S.UI_FRAMEWORKS:
        raise EngineError("BAD_REQUEST", f"ui_framework '{ui_framework}' is not supported "
                                         f"(Pinky can build: {', '.join(S.UI_FRAMEWORKS)}).")

    test_code = _text_field(req, "test_code", S.MAX_FILE_CHARS)
    test_filename = ""
    if test_code.strip():
        if unit_type == "ENTRY_POINT":
            raise EngineError("BAD_REQUEST", "Tests for an ENTRY_POINT are not supported yet.")
        if ui_framework:
            raise EngineError("BAD_REQUEST", "A window class is build-only on Pinky (it cannot open a window); "
                                             "do not send tests with ui_framework set.")
        test_filename = _safe_relative_cs_path(req.get("test_filename") or f"{class_name}Tests.cs", "test_filename")
    code_override = _text_field(req, "code_override", S.MAX_FILE_CHARS)
    if not code_override.strip() and not (system_text.strip() and user_text.strip()):
        raise EngineError("BAD_REQUEST", "system_text and user_text are required: Pinky has no instructions of its "
                                         "own; the conductor sends the complete text the model reads.")

    think = req.get("think", None)
    if think is not None and not isinstance(think, bool):
        raise EngineError("BAD_REQUEST", "'think' must be true, false or left out.")
    llm = llm_settings(req, will_generate=not code_override.strip())       # (R1.5.0)

    def _int(key: str, default: int) -> int:
        try:
            return max(1, int(req.get(key, default)))
        except (TypeError, ValueError):
            raise EngineError("BAD_REQUEST", f"'{key}' must be a whole number.")

    return {
        "attempt_id": attempt_id,
        "language": "csharp",
        "unit_type": unit_type,
        "class_name": class_name,
        "namespace": namespace,
        "filename": filename,
        "system_text": system_text,
        "user_text": user_text,
        "context_files": context_files,
        "packages": packages,
        "test_code": test_code,
        "test_filename": test_filename,
        "code_override": code_override,
        "target_framework": framework,
        "ui_framework": ui_framework,
        "think": think,
        "llm": llm,
        "round_no": _int("round_no", 1),
        "try_no": _int("try_no", 1),
    }


# ======================================================================================
# prompt size and temperature (the texts themselves come from the conductor)
# ======================================================================================

def estimate_tokens(text: str) -> int:
    return int(len(text) / S.CHARS_PER_TOKEN_ESTIMATE) + 1


def temperature_for(req: Dict[str, Any]) -> float:
    bump = (req["round_no"] - 1) + (req["try_no"] - 1)
    llm = req.get("llm")
    if llm:                                   # (R1.5.0) the request's settings (or Pinky's own, see llm_settings)
        return round(min(llm["temperature_max"], llm["temperature"] + llm["temperature_step"] * bump), 2)
    return round(min(S.TEMPERATURE_MAX, S.TEMPERATURE_BASE + S.TEMPERATURE_STEP * bump), 2)


# ======================================================================================
# Ollama
# ======================================================================================

def call_ollama(system: str, prompt: str, temperature: float, timeout: float,
                think: Optional[bool] = None, llm: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    llm = llm or {}
    payload: Dict[str, Any] = {
        "model": llm.get("model") or S.MODEL_NAME,
        "system": system,
        "prompt": prompt,
        "stream": False,
        "keep_alive": -1,
        "options": {
            "num_ctx": llm.get("num_ctx") or S.NUM_CTX,
            "num_predict": llm.get("num_predict") or S.NUM_PREDICT,
            "temperature": temperature,
        },
    }
    for key in ("top_p", "top_k"):           # (R1.5.0) only when the request's settings name them
        if llm.get(key) is not None:
            payload["options"][key] = llm[key]
    if think is not None:
        payload["think"] = think            # per request; no model reload (R1.4.0-moe)
    request = urllib.request.Request(
        S.OLLAMA_URL,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            body = json.loads(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as e:
        detail = ""
        try:
            detail = e.read().decode("utf-8", errors="replace")[:300]
        except Exception:
            pass
        raise EngineError("OLLAMA_ERROR", f"Ollama answered HTTP {e.code}. {detail}".strip())
    except urllib.error.URLError as e:
        if isinstance(e.reason, (socket.timeout, TimeoutError)):
            raise EngineError("GENERATION_TIMEOUT", f"Ollama did not answer within {timeout:.0f} s.")
        raise EngineError("OLLAMA_UNREACHABLE", f"Cannot reach Ollama at {S.OLLAMA_URL}: {e.reason}")
    except (socket.timeout, TimeoutError):
        raise EngineError("GENERATION_TIMEOUT", f"Ollama did not answer within {timeout:.0f} s.")
    except json.JSONDecodeError as e:
        raise EngineError("OLLAMA_ERROR", f"Ollama sent a reply that is not valid JSON: {e}")
    except OSError as e:
        raise EngineError("OLLAMA_UNREACHABLE", f"Cannot reach Ollama at {S.OLLAMA_URL}: {e}")
    if not isinstance(body, dict):
        raise EngineError("OLLAMA_ERROR", "Ollama sent an unexpected reply.")
    if body.get("error"):
        raise EngineError("OLLAMA_ERROR", f"Ollama reported: {str(body['error'])[:300]}")
    return body


def extract_code(raw: str) -> Optional[str]:
    """The code from the FIRST fenced block; or, if the reply has no fence but looks like code, the whole reply."""
    if not raw or not raw.strip():
        return None
    match = _FENCE.search(raw)
    if match:
        code = match.group(2)
    else:
        text = raw.strip()
        text = re.sub(r"^```[^\n]*\n?", "", text)          # an opening fence whose closing fence never came
        text = re.sub(r"\n?```\s*$", "", text)
        if not re.search(r"\b(class|interface|enum|struct|record|namespace)\b", text):
            return None
        code = text
    code = code.replace("\r\n", "\n").strip("\n")
    return code if code.strip() else None


# ======================================================================================
# fresh folder + project file
# ======================================================================================

def framework_for(req: Dict[str, Any]) -> str:
    """The target framework really used: net8.0, or net8.0-windows for a window class / window program."""
    fw = req["target_framework"]
    return fw + S.WINDOWS_TFM_SUFFIX if req.get("ui_framework") else fw


def make_csproj(req: Dict[str, Any]) -> str:
    winforms = req.get("ui_framework") == "winforms"
    entry = req["unit_type"] == "ENTRY_POINT"
    output = ("WinExe" if winforms else "Exe") if entry else "Library"
    lines = [
        '<Project Sdk="Microsoft.NET.Sdk">',
        "  <PropertyGroup>",
        f"    <OutputType>{output}</OutputType>",
        f"    <TargetFramework>{_xml_escape(framework_for(req))}</TargetFramework>",
        f"    <ImplicitUsings>{S.IMPLICIT_USINGS}</ImplicitUsings>",
        f"    <Nullable>{S.NULLABLE}</Nullable>",
        "    <NuGetAudit>false</NuGetAudit>",
        "    <TreatWarningsAsErrors>false</TreatWarningsAsErrors>",
    ]
    if winforms:
        lines += ["    <UseWindowsForms>true</UseWindowsForms>",
                  "    <EnableWindowsTargeting>true</EnableWindowsTargeting>",
                  "    <UseAppHost>false</UseAppHost>"]   # Pinky only checks the build; no Windows .exe launcher needed
        if req.get("namespace"):
            # ApplicationConfiguration.Initialize() is generated into the project's root namespace; it must be the
            # program's own namespace, or Main cannot find it.
            lines.append(f"    <RootNamespace>{_xml_escape(req['namespace'])}</RootNamespace>")
    lines += ["  </PropertyGroup>"]
    lines += ["  <ItemGroup>", f'    <Compile Remove="{S.TEST_PROJECT_FOLDER}/**" />', "  </ItemGroup>"]
    if req["packages"]:
        lines.append("  <ItemGroup>")
        for pk in req["packages"]:
            lines.append(f'    <PackageReference Include="{_xml_escape(pk["name"])}" Version="{_xml_escape(pk["version"])}" />')
        lines.append("  </ItemGroup>")
    lines.append("</Project>")
    return "\n".join(lines) + "\n"


def _write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def prepare_attempt_folder(req: Dict[str, Any], code: str) -> Path:
    """Create a brand-new folder for this attempt and put the project, context files and new class in it."""
    S.ATTEMPTS_ROOT.mkdir(parents=True, exist_ok=True)
    safe_id = re.sub(r"[^A-Za-z0-9_.\-]", "_", req["attempt_id"])[:60]
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = S.ATTEMPTS_ROOT / f"{safe_id}__{stamp}"
    folder.mkdir()
    root = folder.resolve()

    _write_text(folder / _PROJECT_FILE, make_csproj(req))
    for item in req["context_files"] + [{"filename": req["filename"], "code": code}]:
        target = (folder / item["filename"]).resolve()
        if not target.is_relative_to(root):
            raise EngineError("BAD_REQUEST", f"file '{item['filename']}' would land outside the attempt folder.")
        _write_text(target, item["code"].replace("\r\n", "\n"))
    return folder


def cleanup_old_attempt_folders(keep: Optional[int] = None) -> int:
    """Delete all but the newest 'keep' attempt folders. Only touches folders this worker created."""
    keep = S.KEEP_ATTEMPT_FOLDERS if keep is None else keep
    if not S.ATTEMPTS_ROOT.is_dir():
        return 0
    pattern = re.compile(r"^.+__\d{8}_\d{6}_\d{6}$")
    folders = sorted(
        [p for p in S.ATTEMPTS_ROOT.iterdir() if p.is_dir() and pattern.match(p.name)],
        key=lambda p: p.name.rsplit("__", 1)[1],
    )
    removed = 0
    for old in folders[:-keep] if keep > 0 else folders:
        shutil.rmtree(old, ignore_errors=True)
        removed += 1
    return removed


# ======================================================================================
# dotnet
# ======================================================================================

def dotnet_for(req: Dict[str, Any]) -> str:
    """Which dotnet builds this attempt: Microsoft's SDK for window parts, the system one for everything else."""
    return S.WINDOWS_DOTNET_COMMAND if req.get("ui_framework") else S.DOTNET_COMMAND


def dotnet_env(command: str = "") -> Dict[str, str]:
    env = os.environ.copy()
    if command and command == S.WINDOWS_DOTNET_COMMAND:
        env["DOTNET_ROOT"] = str(S.WINDOWS_DOTNET_ROOT)
        env["PATH"] = str(S.WINDOWS_DOTNET_ROOT) + os.pathsep + env.get("PATH", "")
    env["DOTNET_CLI_HOME"] = str(S.DOTNET_CACHE_DIR)
    env["NUGET_PACKAGES"] = str(S.NUGET_PACKAGES_DIR)
    env["DOTNET_NOLOGO"] = "1"
    env["DOTNET_CLI_TELEMETRY_OPTOUT"] = "1"
    env["DOTNET_SKIP_FIRST_TIME_EXPERIENCE"] = "1"
    env["MSBUILDDISABLENODEREUSE"] = "1"
    return env


def run_command(args: List[str], cwd: Path, timeout: float, kind_on_timeout: str, label: str) -> Tuple[int, str]:
    """Run a command in its own process group; on a timeout kill the whole group."""
    try:
        S.DOTNET_CACHE_DIR.mkdir(parents=True, exist_ok=True)
        S.NUGET_PACKAGES_DIR.mkdir(parents=True, exist_ok=True)
        proc = subprocess.Popen(
            args, cwd=str(cwd), env=dotnet_env(args[0]),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding="utf-8", errors="replace", start_new_session=True,
        )
    except FileNotFoundError:
        if args[0] == S.WINDOWS_DOTNET_COMMAND:
            raise EngineError("DOTNET_MISSING", f"The window SDK '{args[0]}' was not found on Pinky (install Microsoft's "
                                                ".NET 8 SDK into dotnet_ms; see pinky_commands_m8_sdk.txt).")
        raise EngineError("DOTNET_MISSING", f"The command '{args[0]}' was not found on Pinky.")
    except OSError as e:
        raise EngineError("DOTNET_MISSING", f"Could not start '{args[0]}': {e}")
    try:
        output, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
        try:
            proc.communicate(timeout=5)
        except Exception:
            pass
        raise EngineError(kind_on_timeout, f"{label} did not finish within {timeout:.0f} s and was stopped.")
    return proc.returncode, output or ""


def run_build(folder: Path, command: str = "") -> Tuple[int, str]:
    args = [
        command or S.DOTNET_COMMAND, "build", _PROJECT_FILE, "-c", "Debug", "--nologo", "-v", "minimal",
        "--no-incremental", "-nodeReuse:false", "-p:UseSharedCompilation=false",
    ]
    code, output = run_command(args, folder, S.BUILD_TIMEOUT, "BUILD_TIMEOUT", "The build")
    if code != 0 and "NU1301" in output:
        raise EngineError("RESTORE_FAILED", "NuGet could not reach its package source (error NU1301). Check Pinky's internet access.")
    if code != 0 and re.search(r"\bNU110[123]\b", output):
        raise EngineError("RESTORE_FAILED",
                          "NuGet could not deliver a package the build needs (error NU1101/NU1102/NU1103; for a window "
                          "program this is usually the Windows Desktop targeting pack - run warm_window_pack.py once). "
                          "This is not a code problem.")
    return code, output


def summarize_build_output(output: str, folder: Path, max_lines: int) -> str:
    """A short, path-free version of a failed build: the distinct error lines (or the last few lines)."""
    prefix = str(folder) + os.sep
    cleaned = []
    for line in output.splitlines():
        line = line.replace(prefix, "")
        line = re.sub(r"\s*\[[^\]]*\.csproj\]\s*$", "", line).rstrip()
        cleaned.append(line)
    errors, seen = [], set()
    for line in cleaned:
        if _ERROR_LINE.search(line) and line not in seen:
            seen.add(line)
            errors.append(line)
    chosen = errors if errors else [l for l in cleaned if l.strip()][-max_lines:]
    return "\n".join(chosen[:max_lines])


# ======================================================================================
# test stage (milestone 3)
# ======================================================================================

def make_test_csproj(req: Dict[str, Any]) -> str:
    lines = [
        '<Project Sdk="Microsoft.NET.Sdk">',
        "  <PropertyGroup>",
        f"    <TargetFramework>{_xml_escape(req['target_framework'])}</TargetFramework>",
        f"    <ImplicitUsings>{S.IMPLICIT_USINGS}</ImplicitUsings>",
        f"    <Nullable>{S.NULLABLE}</Nullable>",
        "    <IsPackable>false</IsPackable>",
        "    <IsTestProject>true</IsTestProject>",
        "    <NuGetAudit>false</NuGetAudit>",
        "  </PropertyGroup>",
        "  <ItemGroup>",
    ]
    for name, version in S.TEST_PACKAGES:
        lines.append(f'    <PackageReference Include="{_xml_escape(name)}" Version="{_xml_escape(version)}" />')
    lines += [
        "  </ItemGroup>",
        "  <ItemGroup>",
        f'    <ProjectReference Include="../{_PROJECT_FILE}" />',
        "  </ItemGroup>",
        "</Project>",
    ]
    return "\n".join(lines) + "\n"


def prepare_test_project(req: Dict[str, Any], folder: Path) -> Path:
    tdir = folder / S.TEST_PROJECT_FOLDER
    _write_text(tdir / _TEST_PROJECT_FILE, make_test_csproj(req))
    target = (tdir / req["test_filename"]).resolve()
    if not target.is_relative_to(tdir.resolve()):
        raise EngineError("BAD_REQUEST", f"test file '{req['test_filename']}' would land outside the test folder.")
    _write_text(target, req["test_code"].replace("\r\n", "\n"))
    return tdir


def run_tests(folder: Path) -> Tuple[int, str]:
    tdir = folder / S.TEST_PROJECT_FOLDER
    args = [
        S.DOTNET_COMMAND, "test", _TEST_PROJECT_FILE, "-c", "Debug", "--nologo", "-v", "minimal",
        "-nodeReuse:false", "-p:UseSharedCompilation=false",
        "--logger", f"trx;LogFileName={_TRX_FILE}", "--results-directory", str(folder / _TRX_FOLDER),
    ]
    code, output = run_command(args, tdir, S.TEST_TIMEOUT, "TEST_TIMEOUT", "The test run")
    return code, output


def parse_trx(path: Path) -> Optional[List[Dict[str, str]]]:
    """Read the test results file. Returns a list of {name, outcome, message}, or None if unreadable."""
    try:
        tree = ET.parse(str(path))
    except Exception:
        return None
    results: List[Dict[str, str]] = []
    for el in tree.iter():
        if el.tag.split("}")[-1] != "UnitTestResult":
            continue
        message = ""
        for sub in el.iter():
            if sub.tag.split("}")[-1] == "Message" and sub.text and sub.text.strip():
                message = sub.text.strip()
                break
        results.append({"name": el.get("testName", ""), "outcome": el.get("outcome", ""), "message": message})
    return results


def _short_test_name(name: str) -> str:
    return name if "(" in name else name.rsplit(".", 1)[-1]


def summarize_test_failures(results: List[Dict[str, str]]) -> str:
    """Short feedback for the next attempt: which tests failed and what they expected vs got."""
    failed = [r for r in results if r["outcome"] not in ("Passed", "NotExecuted")]
    lines = [f"{len(failed)} of {len(results)} tests failed."]
    shown = 0
    for r in failed:
        if len(lines) >= S.FEEDBACK_MAX_TEST_LINES:
            break
        lines.append(f"FAILED {_short_test_name(r['name'])}")
        msg_lines = [ln.strip()[:200] for ln in r["message"].splitlines() if ln.strip()]
        for ln in msg_lines[:S.FEEDBACK_MAX_LINES_PER_TEST]:
            if len(lines) >= S.FEEDBACK_MAX_TEST_LINES:
                break
            lines.append("  " + ln)
        shown += 1
    if shown < len(failed):
        lines.append(f"... and {len(failed) - shown} more failed tests not shown.")
    return "\n".join(lines)


def run_test_stage(req: Dict[str, Any], folder: Path, resp: Dict[str, Any]) -> None:
    """Build and run the test project. Fills 'resp' with SUCCESS / FAILED, or raises EngineError (INFRA)."""
    prepare_test_project(req, folder)
    t2 = time.monotonic()
    try:
        returncode, output = run_tests(folder)
    except EngineError as e:
        resp["timings_ms"]["test"] = _ms(t2)
        if e.kind == "TEST_TIMEOUT":
            # The code already built, so the machinery works; a run that never ends is most likely the code
            # (an endless loop). Reported as a code failure with a clear message.
            resp.update({
                "status": "FAILED", "error_kind": "TEST_TIMEOUT", "message": e.message,
                "feedback_text": (f"The tests did not finish within {S.TEST_TIMEOUT:.0f} seconds and were stopped. "
                                  "Look for an endless loop, a wait that never ends, or code that is far too slow."),
            })
            return
        raise
    resp["timings_ms"]["test"] = _ms(t2)
    resp["test_output"] = output
    resp["tests_run"] = True

    if returncode != 0 and re.search(r"\bNU1(?:301|101|102|103)\b", output):
        raise EngineError("RESTORE_FAILED",
                          "NuGet could not fetch the test packages (xunit etc.). Check Pinky's internet access or the "
                          "package cache; this is not a code problem.")

    results = parse_trx(folder / _TRX_FOLDER / _TRX_FILE)

    if results is None:
        # No results file: the test project did not get as far as running tests.
        if _ERROR_LINE.search(output):
            summary = summarize_build_output(output, folder, S.FEEDBACK_MAX_LINES)
            resp.update({
                "status": "FAILED", "error_kind": "TEST_BUILD_FAILED",
                "message": "The class built, but the tests do not compile against it.",
                "feedback_text": ("Your class compiled, but the tests could not be compiled against it. Make the "
                                  "public names, parameters and return types match the specification exactly.\n" + summary),
            })
            return
        tail = "\n".join([l for l in output.splitlines() if l.strip()][-8:])
        raise EngineError("TEST_RUNNER_ERROR", f"The test runner stopped without producing results (exit code {returncode}).\n{tail}")

    total = len(results)
    passed = sum(1 for r in results if r["outcome"] == "Passed")
    failed = sum(1 for r in results if r["outcome"] not in ("Passed", "NotExecuted"))
    resp["tests_passed"], resp["tests_failed"] = passed, failed

    if total == 0:
        raise EngineError("NO_TESTS_FOUND", "The test file contained no runnable tests (no [Fact] methods were found).")

    if failed:
        resp.update({
            "status": "FAILED", "error_kind": "TESTS_FAILED",
            "message": f"{failed} of {total} tests failed.",
            "feedback_text": summarize_test_failures(results),
        })
        return

    if returncode != 0:
        tail = "\n".join([l for l in output.splitlines() if l.strip()][-8:])
        raise EngineError("TEST_RUNNER_ERROR", f"All {total} tests passed but the runner reported exit code {returncode}.\n{tail}")

    resp.update({"status": "SUCCESS", "error_kind": "", "message": f"Written, built, and all {total} tests passed."})


# ======================================================================================
# one attempt
# ======================================================================================

def _ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _base_response(attempt_id: str = "") -> Dict[str, Any]:
    return {
        "attempt_id": attempt_id,
        "status": "INFRA_ERROR",
        "stage_reached": "",
        "error_kind": "",
        "message": "",
        "feedback_text": "",
        "code": "",
        "raw_model_reply": "",
        "build_ok": False,
        "build_output": "",
        "tests_run": False,
        "test_output": "",
        "tests_passed": 0,
        "tests_failed": 0,
        "generation_skipped": False,
        "timings_ms": {"generation": 0, "build": 0, "test": 0},
        "model_name": S.MODEL_NAME,
        "worker_version": WORKER_VERSION,
        "num_ctx": S.NUM_CTX,
        "num_predict": S.NUM_PREDICT,
        "profile": "",
        "temperature": None,
        "think": None,
        "prompt_tokens": None,
        "output_tokens": None,
        "context_warning": "",
        "attempt_folder": "",
        "ui_framework": "",
        "target_framework_used": "",
    }


def infra_response(attempt_id: str, kind: str, message: str, stage: str = "") -> Dict[str, Any]:
    resp = _base_response(attempt_id)
    resp.update({"status": "INFRA_ERROR", "stage_reached": stage, "error_kind": kind, "message": message})
    return resp


def _generate(req: Dict[str, Any], resp: Dict[str, Any]) -> Optional[str]:
    """Steps 1-2: ask the model for the code. Returns the code, or None after filling 'resp' with a FAILED
    answer. Raises EngineError for machinery trouble."""
    # ---- 1. is the prompt small enough? -------------------------------------------------
    system = req["system_text"]
    prompt = req["user_text"]
    llm = req.get("llm") or llm_settings({}, will_generate=False)        # (R1.5.0) the settings for this attempt
    num_ctx, num_predict = llm["num_ctx"], llm["num_predict"]
    resp.update({"model_name": llm["model"], "num_ctx": num_ctx, "num_predict": num_predict,
                 "profile": llm["profile"]})
    est = estimate_tokens(system + prompt)
    if est + num_predict > num_ctx:
        raise EngineError(
            "PROMPT_TOO_LARGE",
            f"The request is about {est} tokens; with room for the reply ({num_predict}) that exceeds the "
            f"{num_ctx}-token window. Shorten the specification, the signatures or the previous code.",
        )

    # ---- 2. generation ------------------------------------------------------------------
    temp = temperature_for(req)
    resp["temperature"] = temp
    if llm["from_request"]:
        think = req.get("think")          # (R1.5.0) exactly as the conductor's profile says (None = not sent)
    else:
        think = req["think"] if req.get("think") is not None else S.THINK
    resp["think"] = think
    t0 = time.monotonic()
    body = call_ollama(system, prompt, temp, llm["timeout"], think, llm)
    resp["timings_ms"]["generation"] = _ms(t0)

    raw = str(body.get("response", ""))
    resp["raw_model_reply"] = raw
    resp["prompt_tokens"] = body.get("prompt_eval_count")
    resp["output_tokens"] = body.get("eval_count")

    pe = body.get("prompt_eval_count")
    if isinstance(pe, int) and pe >= num_ctx - 16:
        raise EngineError(
            "PROMPT_TOO_LARGE",
            f"The model's window filled completely ({pe} of {num_ctx} tokens), so it did not see the whole request.",
        )
    eval_count = body.get("eval_count")
    if isinstance(pe, int) and isinstance(eval_count, int) and pe + eval_count >= num_ctx - 16:
        resp["context_warning"] = (
            f"Prompt ({pe}) plus reply ({eval_count}) nearly filled the {num_ctx}-token window; "
            "the model may have lost the start of the request."
        )

    if body.get("done_reason") == "length":
        resp.update({
            "status": "FAILED", "stage_reached": "GENERATION", "error_kind": "OUTPUT_TOO_LONG",
            "message": f"The model's reply hit the {num_predict}-token output limit, so the file is probably cut off.",
        })
        resp["feedback_text"] = "Your reply was cut off because the file was too long. Write a shorter, simpler version."
        resp["code"] = extract_code(raw) or ""
        return None

    code = extract_code(raw)
    if code is None:
        resp.update({
            "status": "FAILED", "stage_reached": "GENERATION", "error_kind": "NO_CODE",
            "message": "The model's reply contained no code.",
            "feedback_text": "Your reply contained no code. Reply with one fenced code block holding the complete file.",
        })
        return None
    return code


def run_attempt(raw_request: Any) -> Dict[str, Any]:
    """Run one attempt end to end. Never raises: every outcome is a response dictionary."""
    attempt_id = ""
    if isinstance(raw_request, dict):
        attempt_id = str(raw_request.get("attempt_id", ""))[:80]

    try:
        req = validate_request(raw_request)
    except EngineError as e:
        return infra_response(attempt_id, e.kind, e.message)

    resp = _base_response(req["attempt_id"])
    resp["ui_framework"] = req["ui_framework"]
    resp["target_framework_used"] = framework_for(req)
    stage = "GENERATION"
    try:
        # ---- 1+2. the code: from the model, or (testing hook) supplied by the caller ----------
        if req["code_override"].strip():
            code = req["code_override"].replace("\r\n", "\n").strip("\n")
            resp["generation_skipped"] = True
        else:
            code = _generate(req, resp)
            if code is None:
                return resp
        resp["code"] = code

        # ---- 3. build in a fresh folder -------------------------------------------------------
        stage = "BUILD"
        folder = prepare_attempt_folder(req, code)
        resp["attempt_folder"] = folder.name
        t1 = time.monotonic()
        returncode, output = run_build(folder, dotnet_for(req))
        resp["timings_ms"]["build"] = _ms(t1)
        resp["build_output"] = output
        resp["build_ok"] = (returncode == 0)
        resp["stage_reached"] = "BUILD"

        if returncode != 0:
            summary = summarize_build_output(output, folder, S.FEEDBACK_MAX_LINES)
            resp.update({
                "status": "FAILED", "error_kind": "BUILD_FAILED",
                "message": "The build failed.", "feedback_text": summary,
            })
            return resp

        # ---- 4. tests (only when the conductor sent a test file) -----------------------------
        if not req["test_code"].strip():
            if req["ui_framework"]:
                msg = (f"Written and built for {req['ui_framework']} ({framework_for(req)}). Build only: Pinky cannot "
                       "open a window; the ZenBook runs it.")
            else:
                msg = "Written and built successfully (no tests were supplied, so none were run)."
            resp.update({"status": "SUCCESS", "error_kind": "", "message": msg})
            return resp

        stage = "TEST"
        resp["stage_reached"] = "TEST"
        run_test_stage(req, folder, resp)
        return resp

    except EngineError as e:
        failure = infra_response(req["attempt_id"], e.kind, e.message, stage)
        # keep whatever was already known (timings, partial output) for the conductor's records
        for key in ("timings_ms", "raw_model_reply", "code", "build_output", "build_ok", "test_output",
                    "temperature", "prompt_tokens", "output_tokens", "attempt_folder", "generation_skipped",
                    "ui_framework", "target_framework_used", "model_name", "num_ctx", "num_predict", "profile"):
            failure[key] = resp[key]
        return failure
    except Exception as e:  # last resort: never crash the worker
        import traceback
        tail = "\n".join(traceback.format_exc().splitlines()[-8:])
        return infra_response(req["attempt_id"], "INTERNAL_ERROR", f"Unexpected worker error: {e}\n{tail}", stage)
    finally:
        try:
            cleanup_old_attempt_folders()
        except Exception:
            pass


# ======================================================================================
# health
# ======================================================================================

def deep_health() -> Dict[str, Any]:
    """Slow checks (a few seconds): is Ollama answering, is the model there, does dotnet run?"""
    info: Dict[str, Any] = {"ollama_ok": False, "model_present": False, "dotnet_version": ""}
    try:
        with urllib.request.urlopen(S.OLLAMA_TAGS_URL, timeout=3) as resp:
            tags = json.loads(resp.read().decode("utf-8", errors="replace"))
        info["ollama_ok"] = True
        names = [m.get("name", "") for m in tags.get("models", []) if isinstance(m, dict)]
        info["model_present"] = any(n == S.MODEL_NAME or n.startswith(S.MODEL_NAME + ":") for n in names)
    except Exception as e:
        info["ollama_error"] = str(e)[:200]
    try:
        code, out = run_command([S.DOTNET_COMMAND, "--version"], Path("/tmp") if os.name != "nt" else Path("."), 30.0, "BUILD_TIMEOUT", "dotnet --version")
        info["dotnet_version"] = out.strip().splitlines()[-1] if code == 0 and out.strip() else ""
        if code != 0:
            info["dotnet_error"] = out.strip()[-200:]
    except EngineError as e:
        info["dotnet_error"] = e.message
    try:
        code, out = run_command([S.WINDOWS_DOTNET_COMMAND, "--version"], Path("/tmp") if os.name != "nt" else Path("."),
                                30.0, "BUILD_TIMEOUT", "window dotnet --version")
        info["windows_dotnet_version"] = out.strip().splitlines()[-1] if code == 0 and out.strip() else ""
    except EngineError as e:
        info["windows_dotnet_error"] = e.message
    return info
