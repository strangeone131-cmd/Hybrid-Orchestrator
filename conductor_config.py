r"""conductor_config.py - ZenBook Conductor: the ONE place for settings.

VERSION 2.12.0  (tree groundwork: practice mode, prompt alarm, tree caps, the checker role, CR 55; 2.11.0 model profiles, CR 53; 2.10.2 internal names harness -> orchestrator, CR 49; 2.10.1 harness -> orchestrator, CR 48; 2.10.0 model check before a run, CR 45; 2.9.0 Pinky addresses moved to the data folder, CR 38; 2.8.0 new folder layout, CR 21; 2.7.0 local planner door, CR 17; 2.6.0 milestone 9; 2.5.0 milestone 8; 2.3.0 real Gemini limits;
                2.0.0 milestone 1)

Every other conductor file reads its settings from here. Nothing else should
hard-code an address, a folder, a timeout or a retry limit.

CHANGELOG
---------
2.12.0  2026-12-04  THE TREE REDESIGN, PHASE 2 GROUNDWORK (CR 55, after CR 53; roadmap.md section 39). New settings
                    only; nothing that existed changes:
  * PRACTICE_SCRIPT: the practice script's name, from the Windows variable ORCHESTRATOR_PRACTICE ("" = practice mode
    OFF, the normal case). PRACTICE_DIR = data\practice (the scripts are DATA). See engine\practice_link.py.
  * PROMPT_ALARM_WARN_TOKENS 4000, PROMPT_ALARM_STOP_TOKENS 8000, PROMPT_ALARM_CHARS_PER_TOKEN 3.0: the prompt-size
    alarm (engine\prompt_size.py), far below Qwen's 32K window on purpose (small models drop words from long prompts).
  * TREE_RETRY_CAP 5 (tries per piece before the user is asked; plus the early stop on a repeated problem) and
    TREE_REVISION_CAP 3 (rounds one change order may take). Used from phase 4 on.
  * TREE_LEAF_MAX_CLASSES 1 and TREE_LEAF_MAX_ACCEPTANCE 12: the first, simple leaf size measures of the inspection
    (tree\inspection.py); cyclomatic complexity is measured on code from phase 7.
  * CHECKER_PROFILE: the checker role's profile from data\model_profiles.json (the model that checks the maker's
    pieces, never its own). Its model, window, thinking and temperature are PROFILE settings, not code. CHECKER_MODEL
    is filled from it (for the settings list). No checker role in the list = None (only tree_plan.py needs one).
    The tree's MAKER is the local_planner role's profile (LOCAL_PLANNER_PROFILE).
2.11.0  2026-12-04  THE MODELS ARE A SELECTION (CR 53, backlog A2; the user's rule: "the LLM should NOT be hard coded
                    but a selection"). Section 3 no longer names any model or model setting: they come from the list
                    data\model_profiles.json (model_profiles.py 1.0.0 reads and checks it; ORCHESTRATOR_MODEL_PROFILES
                    names another file). NEW MODEL_PROFILES (the catalogue), MODEL_PROFILES_PATH, CODER_PROFILE,
                    LOCAL_PLANNER_PROFILE, ADVISOR_PROFILE, MODEL_UNLOAD_TIMEOUT 60 s (the model-switch step).
                    The older names (CODER_MODEL, CODER_NUM_CTX, LOCAL_PLANNER_*, GEMINI_CLOUD_MODEL,
                    GEMINI_PLANNER_MODELS, GEMINI_REVIEW_MODELS, GEMINI_PLANNER_TIMEOUTS, GEMINI_MODEL_SPACING) are
                    FILLED FROM THE LIST, with the same values as before, so every other file keeps working.
                    REMOVED PINKY_LLM_MODEL "pinky-coder" and PINKY_NUM_CTX 8192 (out of date since 2026-11-28 and
                    only printed). The settings list shows the profile file and each role's profile.
2.10.2  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                    the environment variable for another private settings file is now ORCHESTRATOR_PRIVATE_SETTINGS
                    (was HARNESS_PRIVATE_SETTINGS; only the checks set it).
                    No change in what the program does.
2.10.1  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                    text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                    entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                    CR 49, texts sent to the models in CR 50. No change in what the program does.
2.10.0 2026-12-03 THE MODEL CHECK BEFORE A RUN (CR 45, the user's request): run_engine asks Ollama on Pinky before step 1.
  * NEW CODER_MODEL "qwen3.6:35b" and CODER_NUM_CTX 32768: the coder model and context set on Pinky (pinky_settings
    MODEL_NAME and NUM_CTX). They MUST equal Pinky's values: a different context makes Ollama load the model again.
  * NEW MODEL_CHECK_TIMEOUT 10 s (one question to Ollama) and MODEL_LOAD_TIMEOUT 600 s (a cold load took up to 275 s).
  * PINKY_LLM_MODEL / PINKY_NUM_CTX are left as they were (only printed by the settings list; out of date since the
    switch to Qwen 3.6); the model profiles (backlog A2) will tidy this. Nothing else changed.
2.9.0  2026-12-01 PINKY'S ADDRESSES ARE PRIVATE DATA (CR 38; the user's decision: the code goes to a PUBLIC GitHub
  repository, the addresses stay private).
  * PINKY_HOSTS is no longer written in this file. It is read from the private settings file
    data\private_settings.json (in the data folder beside the code folder, never in the repository):
        {"pinky_hosts": ["<LAN address>", "<Tailscale address>"]}   (tried in this order, first that answers wins)
  * NEW PRIVATE_SETTINGS_PATH (that file) and load_private_settings(). The variable HARNESS_PRIVATE_SETTINGS points
    to another file (the checks use it for made-up test addresses). The file is always the one in the REAL data
    folder: PINKY_WORKSPACE_ROOT does not move it.
  * The file missing, not readable as JSON, or without a list of addresses: importing this file stops with a
    RuntimeError and a plain message naming the file (fail loudly at start-up, like the other settings checks).
  * PINKY_HOSTS keeps its name and form (a tuple, LAN first), so no other file changes how it uses it.
2.8.0  2026-11-29 the NEW FOLDER LAYOUT (CR 21; roadmap.md section 34). From this version on, every location in the
  harness follows the layout C:\AI\Harness\code (the code, the git repository) + C:\AI\Harness\data (everything
  else); folder names in older changelog entries below describe the layout of their time.
  * The default workspace is now the folder "data" BESIDE the code folder (code\..\data), no longer the folder this
    file sits in. PINKY_WORKSPACE_ROOT still overrides it (the checks use it for their temporary workspaces).
  * NEW guard: if the workspace would be the code folder itself or a folder inside it, importing this file stops
    with a RuntimeError and a plain message - data must never land in the folder that goes to GitHub.
  * NEW CODE_ROOT (the code folder) for the files that need to know it. Nothing else changes.
2.7.0  2026-11-29 the LOCAL PLANNER door (CR 17; design.md "Two seats on Pinky"; the user's decisions 00:52).
  New settings only; nothing that existed changes:
  * PLANNER_DOOR = "gemini": which door ingest.py plans with. "local" = Qwen 3.6 on Pinky through
    local_planner_client.py. ingest.py --planner local|gemini overrides it for one run. Stays "gemini" until the
    user has seen the comparison runs (decision 2); the switch to "local" is its own change request.
  * LOCAL_PLANNER_MODEL qwen3.6:35b, OLLAMA_PORT 11434 (the door talks to Ollama on Pinky directly, decision 1),
    LOCAL_PLANNER_NUM_CTX 65536 and LOCAL_PLANNER_THINK True (agreed 2026-11-28: planning 64K, thinking on),
    LOCAL_PLANNER_NUM_PREDICT 16384 (a ceiling against a runaway reply, the same as GEMINI_PLANNER_MAX_TOKENS),
    LOCAL_PLANNER_TIMEOUT 900 s per call (decision 4; a ceiling, the call ends when the answer arrives),
    LOCAL_PLANNER_TEMPERATURE 0.6 / TOP_P 0.95 / TOP_K 20 (Qwen's advice for thinking mode, decision 3),
    LOCAL_PLANNER_CHARS_PER_TOKEN 3.0 (cautious, for the "prompt too large" pre-check).
  * GEMINI_REVIEW_MODELS: the Gemini models that REVIEW a plan made by the local planner (the planner does not
    mark its own work). The same chain as GEMINI_PLANNER_MODELS. With PLANNER_DOOR "gemini" nothing changes: the
    planning chain reviews as before.
2.6.0  2026-11-28 milestone 9 (user's decision): WINDOWS_RUN_TIMEOUT 60 -> 120 s. A program that waits for typing
  (alphabet_adder) took 25 s with quick typing; 60 s was tight. A program that never ends now costs 2 minutes.
2.5.0  2026-11-27 the user keeps control of when a program runs (his decision, 00:14):
  * NEW PROGRAM_RUN_MODE = "ask": before the entry point's check run (the only moment a program or window is
    started) run_engine asks: Enter = run it now, S = stop (nothing counted, the step waits). "auto" = run without
    asking (for later, when wanted).
  * NEW APP_FOLDER_NAME = "app": after the entry point is committed, the checked program is copied to
    projects\<name>\app\ with run_program.bat, so the user can start it himself whenever he chooses.
2.4.0  2026-11-26 milestone 8 (window programs), the user's decisions B and D:
  * NEW SUPPORTED_APP_KINDS = ("console", "winforms"): program kinds the harness can build. A step of any other kind
    (e.g. monogame) stops before anything is sent (UNSUPPORTED_APP_KIND, not counted).
  * NEW WINDOWS_TFM_SUFFIX = "-windows": the window class and the entry point of a winforms program are built as
    net8.0-windows (on Pinky build-only; on the ZenBook built and run). Logic classes stay plain net8.0 with tests.
  * NEW PROGRAM_TIMING_TOLERANCE = 0.3 s: when the finished program runs once, each console line must arrive at its
    timeline time (measured from the first line), give or take this much.
2.3.0  2026-11-26 the REAL free-tier limits (shown on ai.dev/rate-limit for this key, 2026-11-26) and the user's
  decision for the proof of concept:
  * GEMINI_PLANNER_MODELS = gemini-3.6-flash -> gemini-3.5-flash-lite. 3.6 Flash plans; 3.5 Flash Lite takes over
    only if 3.6 fails (e.g. its 20-per-day limit is used up). "gemini-3.5-flash" is dropped: it is not listed on the
    limits page and its calls were counted against 3.6 Flash. 3.8 Flash is dropped from the chain (user's choice).
  * NEW GEMINI_MODEL_SPACING: seconds between two sends per model. Flash models allow 5 requests per minute
    (12 s apart), Flash Lite models 15 per minute (4.5 s). The 4.5 s for everything caused the "too many requests"
    errors of 2026-11-26 19:17.
  * Limits seen on 2026-11-26 (free plans change; edit here): 3.8 / 3.6 Flash 5 per minute, 20 per day;
    3.5 / 3.1 Flash Lite 15 per minute, 500 per day; all 250,000 tokens per minute.
2.2.0  2026-11-26 planner time limits (the user's decision)
  * GEMINI_PLANNER_MODELS gets a third model: gemini-3.8-flash -> gemini-3.6-flash -> gemini-3.5-flash.
  * NEW GEMINI_PLANNER_TIMEOUTS: how long ONE call to each model may take before the harness gives up on it:
    3.8 Flash 30 s (it was overloaded twice and failed only after about 119 s), 3.6 Flash 120 s (measured
    55-115 s per call on 2026-11-26), 3.5 Flash 120 s. A model not listed gets GEMINI_DEFAULT_TIMEOUT (120 s).
    The limit is a maximum, not a wait: a call ends as soon as the answer arrives.
2.1.0  2026-11-24 milestone 6
  * New GEMINI_PLANNER_MODELS for ingestion (outline, class prompts and their review): a chain, best first.
    gemini-3.8-flash is tried first; if it is overloaded / out of quota / not found, gemini-3.6-flash takes over
    for the rest of that run (the user's idea). GEMINI_CLOUD_MODEL (gemini-3.5-flash-lite) stays the model for
    advice between rounds. Free-tier survey 2026-11-24: 3.6 Flash was the most capable model that answered
    (it "thinks" first, about 16 s per call); 3.8/3.7 Flash were overloaded (503) at the time; Gemini 4,
    3.1 Pro and Pro Latest are paid-only on this key (limit 0).
  * New GEMINI_PLANNER_MAX_TOKENS (16384): a thinking model's reasoning counts against its reply size.
2.0.0  2026-11-24 rebuild, milestone 1
  * Workspace folder is now the folder THIS FILE lives in (was a fixed
    C:\pinky_conductor). Override with the PINKY_WORKSPACE_ROOT variable.
  * New folders: DD (design documents) and verify (Windows check area).
  * Pinky addresses added: LAN first, Tailscale as the fallback, plus port.
  * Retry rule made explicit and renamed. Old names MAX_PINKY_LOCAL_RETRIES and
    MAX_CLOUD_ESCALATIONS are gone (nothing imported them; the database used a
    hard-coded 3). New: PINKY_TRIES_PER_ROUND, MAX_ROUNDS, GEMINI_FIXES_ALLOWED.
  * Gemini call spacing (4.5 s) added.
  * Pinky context size (8192) recorded here for prompt-size checks.
  * Build settings added: target framework, dotnet command, Windows timeouts.
  * Removed the unused FAILOVER_LATENCY_THRESHOLD.
  * Folders that get created on first import are announced on screen.
  * WHITELISTED_PACKAGES left exactly as it was (nothing uses it yet; it still
    contradicts the master record on subprocess/shutil - decide when the code
    scanner is reviewed).
1.0.0  Phase 2.1 original.

The names WORKSPACE_ROOT, PROJECTS_DIR, BACKUPS_DIR, STAGING_DIR, TOOLS_DIR,
DATABASE_PATH, GEMINI_CLOUD_MODEL, DEFAULT_TEMPERATURE, MAX_RESPONSE_TOKENS and
LOG_TRUNCATION_LIMIT are unchanged, so the older files still import cleanly.
"""

import os
import json
from pathlib import Path

CONFIG_VERSION = "2.12.0"

# ==============================================================================
# 1. WORKSPACE & FILE SYSTEM PATHS
# Layout: C:\AI\Orchestrator\code (this file; goes to GitHub) and C:\AI\Orchestrator\data (the workspace: everything else).
# Default workspace = the folder "data" beside the code folder. PINKY_WORKSPACE_ROOT overrides it.
# Pathlib handles Windows backslashes for us; never build paths by joining strings.
# ==============================================================================
_SCRIPT_FOLDER = Path(__file__).resolve().parent
CODE_ROOT = _SCRIPT_FOLDER                                # C:\AI\Orchestrator\code
_ENV_ROOT = os.getenv("PINKY_WORKSPACE_ROOT", "").strip()
WORKSPACE_ROOT = Path(_ENV_ROOT).resolve() if _ENV_ROOT else (CODE_ROOT.parent / "data").resolve()

# Guard (CR 21): data must never be written into the code folder (the GitHub repository).
if WORKSPACE_ROOT == CODE_ROOT or CODE_ROOT in WORKSPACE_ROOT.parents:
    raise RuntimeError(
        f"The workspace {WORKSPACE_ROOT} is the code folder {CODE_ROOT} or inside it. "
        "Data must stay out of the code folder. Use the data folder beside it, or set PINKY_WORKSPACE_ROOT "
        "to a folder outside the code folder.")

DD_DIR = WORKSPACE_ROOT / "DD"                 # design documents go here
PROJECTS_DIR = WORKSPACE_ROOT / "projects"     # projects/<name>/{src,staging,prompts}
BACKUPS_DIR = WORKSPACE_ROOT / "backups"
STAGING_DIR = WORKSPACE_ROOT / "staging"
TOOLS_DIR = WORKSPACE_ROOT / "tools"
VERIFY_DIR = WORKSPACE_ROOT / "verify"         # temporary Windows build/test area

DATABASE_PATH = WORKSPACE_ROOT / "conductor_control.db"

REQUIRED_DIRECTORIES = [
    WORKSPACE_ROOT,
    DD_DIR,
    PROJECTS_DIR,
    BACKUPS_DIR,
    STAGING_DIR,
    TOOLS_DIR,
    VERIFY_DIR,
]


def ensure_directories_exist(verbose: bool = False) -> list:
    """Create any missing workspace folders. Returns the list of folders it created.

    Raises RuntimeError with a plain message if a folder cannot be created.
    """
    created_dirs = []
    for folder in REQUIRED_DIRECTORIES:
        if folder.exists():
            if verbose:
                print(f"[CONFIG] Folder already exists: {folder}")
            continue
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except Exception as e:
            raise RuntimeError(f"Cannot create the folder {folder}: {e}") from e
        created_dirs.append(folder)
        print(f"[CONFIG] Created folder: {folder}")
    return created_dirs


# ==============================================================================
# 2. PINKY: NETWORK ADDRESSES & TIMEOUTS
# The addresses are PRIVATE DATA (2.9.0, CR 38): they live in the data folder, file private_settings.json, never
# in the code (the code goes to a public GitHub repository). ORCHESTRATOR_PRIVATE_SETTINGS points to another file (the
# checks use it for made-up test addresses). The conductor tries the hosts in the file's order and uses the first
# that answers.
# ==============================================================================
_ENV_PRIVATE = os.getenv("ORCHESTRATOR_PRIVATE_SETTINGS", "").strip()
PRIVATE_SETTINGS_PATH = (Path(_ENV_PRIVATE) if _ENV_PRIVATE
                         else CODE_ROOT.parent / "data" / "private_settings.json").resolve()


def load_private_settings(path=None) -> dict:
    """Read the private settings file. Raises RuntimeError with a plain message if it is missing or not usable."""
    path = Path(path) if path else PRIVATE_SETTINGS_PATH
    how = ('Create it in the data folder with this content (your own addresses, LAN first): '
           '{"pinky_hosts": ["<LAN address>", "<Tailscale address>"]}')
    if not path.is_file():
        raise RuntimeError(f"The private settings file {path} is missing. {how}")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise RuntimeError(f"The private settings file {path} cannot be read as JSON ({e}). {how}") from e
    hosts = data.get("pinky_hosts") if isinstance(data, dict) else None
    if (not isinstance(hosts, list) or not hosts
            or not all(isinstance(h, str) and h.strip() and h == h.strip() for h in hosts)):
        raise RuntimeError(f"In {path}, 'pinky_hosts' must be a list of one or more addresses (text). {how}")
    return data


PINKY_HOSTS = tuple(load_private_settings()["pinky_hosts"])   # LAN first, then Tailscale (from the data folder)
PINKY_PORT = 5000
HEARTBEAT_PING_TIMEOUT: float = 2.0          # seconds to wait when probing a host
LONG_READ_SOCKET_TIMEOUT: float = 300.0      # seconds to wait for one full Pinky attempt


# ==============================================================================
# 3. AI MODELS  (2.11.0, CR 53: THE MODELS ARE A SELECTION, NOT PART OF THE CODE)
# Which LLM does which job, and with which settings, is written in ONE list in the data folder:
#     data\model_profiles.json   (read and checked by model_profiles.py; ORCHESTRATOR_MODEL_PROFILES names another)
# Each ROLE (coder, local_planner, planner, reviewer, advisor, checker) names its default PROFILE there; one run can
# choose another with --use ROLE=PROFILE. The names below are FILLED FROM THAT LIST so the older files keep working:
# do not type model names or model settings here - change the list instead.
# ==============================================================================
import model_profiles as _MP

try:
    MODEL_PROFILES = _MP.load()                  # the catalogue: profiles + the default profile of each role
except _MP.ProfileError as _e:
    raise RuntimeError(str(_e)) from None
MODEL_PROFILES_PATH = MODEL_PROFILES.path

CODER_PROFILE = MODEL_PROFILES.one("coder")                     # writes one class on Pinky
LOCAL_PLANNER_PROFILE = MODEL_PROFILES.one("local_planner")     # plans with --planner local
ADVISOR_PROFILE = MODEL_PROFILES.one("advisor")                 # advice in words between rounds

GEMINI_CLOUD_MODEL: str = ADVISOR_PROFILE.model                 # advice between rounds
GEMINI_PLANNER_MODELS: tuple = tuple(p.model for p in MODEL_PROFILES.chain("planner"))   # ingestion: first that works
GEMINI_REVIEW_MODELS: tuple = tuple(p.model for p in MODEL_PROFILES.chain("reviewer"))   # review of a local plan
GEMINI_PLANNER_TIMEOUTS: dict = MODEL_PROFILES.gemini_table("timeout")   # seconds one call may take, per model
GEMINI_MODEL_SPACING: dict = MODEL_PROFILES.gemini_table("spacing")      # seconds between two sends, per model
GEMINI_DEFAULT_TIMEOUT: float = 120.0            # a Gemini model that is in no profile (only try_model.py tests those)
GEMINI_PLANNER_MAX_TOKENS: int = 16384
GEMINI_MIN_SECONDS_BETWEEN_CALLS: float = 4.5    # spacing for a model in no profile; retries too
DEFAULT_TEMPERATURE: float = 0.2
MAX_RESPONSE_TOKENS: int = 8192                  # Gemini reply size limit per request
LOG_TRUNCATION_LIMIT: int = 50                   # line tail kept for log storage

# The coder (from the coder profile). The conductor sends these settings with every request (Pinky worker R1.5.0).
CODER_MODEL: str = CODER_PROFILE.model
CODER_NUM_CTX: int = int(CODER_PROFILE.num_ctx)
MODEL_CHECK_TIMEOUT: float = 10.0                # seconds for one question to Ollama
MODEL_LOAD_TIMEOUT: float = 600.0                # seconds a load may take (cold after an update: 275 s measured)
MODEL_UNLOAD_TIMEOUT: float = 60.0               # (2.11.0) seconds an unload may take (the model-switch step)

# The local planner (from the local_planner profile), reached directly in Ollama on Pinky (local_planner_client.py)
PLANNER_DOOR: str = "gemini"                     # "gemini" or "local"; ingest.py --planner overrides it for one run
OLLAMA_PORT: int = 11434                         # Ollama on Pinky (OLLAMA_HOST=0.0.0.0); addresses = PINKY_HOSTS
LOCAL_PLANNER_MODEL: str = LOCAL_PLANNER_PROFILE.model
LOCAL_PLANNER_NUM_CTX: int = int(LOCAL_PLANNER_PROFILE.num_ctx)
LOCAL_PLANNER_THINK: bool = bool(LOCAL_PLANNER_PROFILE.think)
LOCAL_PLANNER_NUM_PREDICT: int = int(LOCAL_PLANNER_PROFILE.num_predict)
LOCAL_PLANNER_TIMEOUT: float = float(LOCAL_PLANNER_PROFILE.timeout)
LOCAL_PLANNER_TEMPERATURE: float = float(LOCAL_PLANNER_PROFILE.temperature)
LOCAL_PLANNER_TOP_P = LOCAL_PLANNER_PROFILE.top_p
LOCAL_PLANNER_TOP_K = LOCAL_PLANNER_PROFILE.top_k
LOCAL_PLANNER_CHARS_PER_TOKEN: float = LOCAL_PLANNER_PROFILE.chars_per_token

# (2.12.0) THE TREE REDESIGN - groundwork (CR 55; roadmap.md section 39)
PRACTICE_SCRIPT: str = os.getenv("ORCHESTRATOR_PRACTICE", "").strip()   # "" = practice mode OFF (normal)
PRACTICE_DIR = WORKSPACE_ROOT / "practice"       # data\practice\<name>.json - practice scripts are DATA
PROMPT_ALARM_WARN_TOKENS: int = 4000             # prompt-size alarm: warn at or above (estimate)
PROMPT_ALARM_STOP_TOKENS: int = 8000             # prompt-size alarm: never send at or above (tree stations)
PROMPT_ALARM_CHARS_PER_TOKEN: float = 3.0        # cautious estimate, the same as the local planner's
TREE_RETRY_CAP: int = 5                          # tries per piece before the user is asked (plus early stop)
TREE_REVISION_CAP: int = 3                       # rounds one change order may take before the user is asked
TREE_LEAF_MAX_CLASSES: int = 1                   # a leaf owns at most this many classes (first size measure)
TREE_LEAF_MAX_ACCEPTANCE: int = 12               # a leaf has at most this many acceptance items (first measure)
CHECKER_PROFILE = MODEL_PROFILES.one("checker") if MODEL_PROFILES.roles.get("checker") else None
                                                 # the tree's checker (never checks its own work); its settings are
                                                 # in its profile. The tree's maker = LOCAL_PLANNER_PROFILE.
CHECKER_MODEL: str = CHECKER_PROFILE.model if CHECKER_PROFILE else ""


# ==============================================================================
# 4. RETRY RULE  (decided by the conductor; Pinky never counts retries)
#
#   Pinky tries 3 times -> Gemini fix 1 -> Pinky 3 more -> Gemini fix 2 ->
#   Pinky 3 more -> stop and wait for the user.   9 attempts, 2 Gemini calls.
# ==============================================================================
PINKY_TRIES_PER_ROUND: int = 3
MAX_ROUNDS: int = 3
GEMINI_FIXES_ALLOWED: int = MAX_ROUNDS - 1
MAX_ATTEMPTS_PER_STEP: int = PINKY_TRIES_PER_ROUND * MAX_ROUNDS

# How much of a failure message is fed back to the next attempt (the full text
# is always kept in the database).
ERROR_FEEDBACK_MAX_LINES: int = 20
ERROR_FEEDBACK_MAX_BYTES: int = 2000


# ==============================================================================
# 5. BUILD SETTINGS (same on the ZenBook and on Pinky)
# ==============================================================================
TARGET_FRAMEWORK: str = "net8.0"
DOTNET_COMMAND: str = "dotnet"
WINDOWS_BUILD_TIMEOUT: float = 300.0     # seconds; the first build downloads packages
WINDOWS_RUN_TIMEOUT: float = 120.0       # seconds for the one-time run of a finished program
SUPPORTED_APP_KINDS: tuple = ("console", "winforms")   # program kinds the orchestrator can build (milestone 8)
WINDOWS_TFM_SUFFIX: str = "-windows"     # net8.0 -> net8.0-windows for a window class and a window program's entry
PROGRAM_TIMING_TOLERANCE: float = 0.3    # seconds; each console line at its timeline time (from the first line) +/-
PROGRAM_RUN_MODE: str = "ask"            # "ask" = Enter before the program's check run; "auto" = run without asking
APP_FOLDER_NAME: str = "app"             # projects\<name>\app\ = the checked program + run_program.bat


# ==============================================================================
# 6. SAFETY CONTROLS
# ==============================================================================
SINGLE_PROJECT_ACTIVE_LOCK: bool = True

# Left exactly as in version 1.0.0 (unused so far; see CHANGELOG).
WHITELISTED_PACKAGES: list = [
    "os", "sys", "pathlib", "json", "sqlite3", "hashlib", "datetime",
    "typing", "requests", "flask", "pydantic", "pytest", "ast",
    "subprocess", "shutil", "zipfile", "time", "urllib"
]


# ==============================================================================
# Sanity checks: fail loudly at start-up rather than misbehave later.
# ==============================================================================
if PROGRAM_RUN_MODE not in ("ask", "auto"):
    raise RuntimeError("PROGRAM_RUN_MODE must be 'ask' or 'auto'.")
if PINKY_TRIES_PER_ROUND < 1 or MAX_ROUNDS < 1:
    raise RuntimeError("PINKY_TRIES_PER_ROUND and MAX_ROUNDS must both be at least 1.")
if PLANNER_DOOR not in ("gemini", "local"):
    raise RuntimeError("PLANNER_DOOR must be 'gemini' or 'local'.")
if not (0 < PROMPT_ALARM_WARN_TOKENS < PROMPT_ALARM_STOP_TOKENS):
    raise RuntimeError("PROMPT_ALARM_WARN_TOKENS must be above 0 and below PROMPT_ALARM_STOP_TOKENS.")
if TREE_RETRY_CAP < 1 or TREE_REVISION_CAP < 1:
    raise RuntimeError("TREE_RETRY_CAP and TREE_REVISION_CAP must both be at least 1.")
if GEMINI_MIN_SECONDS_BETWEEN_CALLS < 4.0:
    raise RuntimeError("GEMINI_MIN_SECONDS_BETWEEN_CALLS below 4.0 would break the 15-per-minute limit.")

# Make sure the folders exist whenever this file is imported.
ensure_directories_exist(verbose=False)


if __name__ == "__main__":
    print("=" * 70)
    print(f"  Conductor settings, version {CONFIG_VERSION}")
    print("=" * 70)
    print(f"  Workspace folder : {WORKSPACE_ROOT}")
    for label, p in [("DD", DD_DIR), ("projects", PROJECTS_DIR), ("backups", BACKUPS_DIR),
                     ("staging", STAGING_DIR), ("tools", TOOLS_DIR), ("verify", VERIFY_DIR)]:
        print(f"    {label:<9}: {p}")
    print(f"  Database         : {DATABASE_PATH}")
    print(f"  Private settings : {PRIVATE_SETTINGS_PATH}")
    print(f"  Pinky addresses  : {', '.join(PINKY_HOSTS)} port {PINKY_PORT} (first that answers wins)")
    print(f"  Timeouts         : probe {HEARTBEAT_PING_TIMEOUT}s, one Pinky attempt {LONG_READ_SOCKET_TIMEOUT}s")
    print(f"  Model profiles   : {MODEL_PROFILES_PATH}  (python model_profiles.py shows and checks the list)")
    for _role in _MP.ROLES:
        _names = MODEL_PROFILES.roles.get(_role)
        print(f"    {_role:<14}: {' -> '.join(_names) if _names else '(none)'}")
    print(f"  Planner door     : {PLANNER_DOOR} (ingest.py --planner local|gemini for one run)")
    print(f"  Ollama on Pinky  : port {OLLAMA_PORT}; model check {MODEL_CHECK_TIMEOUT:.0f} s, load up to "
          f"{MODEL_LOAD_TIMEOUT:.0f} s, unload up to {MODEL_UNLOAD_TIMEOUT:.0f} s")
    print(f"  Tree (CR 55)     : prompt alarm {PROMPT_ALARM_WARN_TOKENS} / {PROMPT_ALARM_STOP_TOKENS} tokens (warn / stop), "
          f"retry cap {TREE_RETRY_CAP}, revision cap {TREE_REVISION_CAP}, maker {LOCAL_PLANNER_PROFILE.name}, "
          f"checker {CHECKER_PROFILE.name if CHECKER_PROFILE else '(none)'}")
    print(f"  Practice mode    : {('ON - script ' + str(PRACTICE_DIR / (PRACTICE_SCRIPT + '.json'))) if PRACTICE_SCRIPT else 'off'}")
    print(f"  Retry rule       : {PINKY_TRIES_PER_ROUND} tries per round x {MAX_ROUNDS} rounds "
          f"= {MAX_ATTEMPTS_PER_STEP} attempts, {GEMINI_FIXES_ALLOWED} Gemini fixes")
    print(f"  Build            : {TARGET_FRAMEWORK}, command '{DOTNET_COMMAND}'")
    print(f"  Program kinds    : {', '.join(SUPPORTED_APP_KINDS)} (window classes: {TARGET_FRAMEWORK}{WINDOWS_TFM_SUFFIX}); "
          f"timing check +/- {PROGRAM_TIMING_TOLERANCE} s")
    print(f"  Program runs     : {PROGRAM_RUN_MODE} (ask = you press Enter first); finished program in "
          f"projects\\<name>\\{APP_FOLDER_NAME}\\run_program.bat")
    print("=" * 70)
