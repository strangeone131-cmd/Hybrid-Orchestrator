"""pinky_settings.py - Pinky (Ubuntu host): the ONE place for the worker's settings.

VERSION R1.5.0   (rebuild line; model settings from the conductor, CR 53)

Put this file in the same folder as pinky_worker.py:
    /mnt/DA2E70C32E709A69/ubuntu_host_data/services/pinky_worker/

CHANGELOG
---------
R1.5.0  2026-12-04
  * THE CONDUCTOR CHOOSES THE MODEL (CR 53, backlog A2; the user's rule: the LLM is a selection, never hard-coded).
    A request may now carry the model and its settings (pinky_engine R1.5.0). MODEL_NAME, NUM_CTX, NUM_PREDICT,
    THINK and TEMPERATURE_* below are only the FALLBACK for a request that carries none (an older conductor).
  * NEW APPROVED_MODELS_FILE: approved_models.json next to this file, e.g.
        {"approved_models": ["qwen3.6:35b", "gemma:latest"]}
    Only a model on this list may be used; anything else = BAD_REQUEST (nothing is loaded). The file is read for
    every request, so adding a model needs no worker restart. No file = only MODEL_NAME is approved.
  * NEW limits for the settings a request may carry: MIN_NUM_CTX / MAX_NUM_CTX, MAX_TEMPERATURE.
  * OLLAMA_TIMEOUT stays the ceiling for one reply: a request may ask for less, never for more.
R1.4.0-moe  2026-11-28
  * TEST OF THE LOCAL MoE AS CODER (user's decision 22:12-22:26; CR 8). Only the coder changes; outline, work orders,
    review and advice stay with Gemini.
    MODEL_NAME "pinky-coder" -> "qwen3.6:35b" (Qwen 3.6 35B-A3B, about 46% on the GPU, the rest in RAM; 34-40
    tokens/s measured at 8K-64K, 2026-11-28 22:02).
    NUM_CTX 8192 -> 32768 (cheap on this model: 32K moved only 2% more of it to the CPU).
    NUM_PREDICT 2048 -> 4096 (room for a longer file).
    NEW THINK = False: thinking off for coding. A request field 'think' (true/false), when the conductor sends it,
    wins over this setting (pinky_engine R1.4.0-moe); the conductor does not send it yet.
  * TEMPORARY: model, context and thinking are meant to be sent by the conductor later (user: "eventually all the
    changes need to come from the conductor"). Undo = the backups in _backups/2026-11-28_before_moe/.
  * To go back to pinky-coder by hand: MODEL_NAME "pinky-coder", NUM_CTX 8192, NUM_PREDICT 2048, THINK None.
R1.3.1-m9  2026-11-28
  * CHARS_PER_TOKEN_ESTIMATE 2.5 -> 3.0 (user's decision 01:38). Measured on this machine (greeter, R1.3.0-m9): 1,649
    characters = 399 tokens, about 4.1 characters per token; 3.0 stays cautious. With 2.5, a retry of a window class
    (work order + previous code + error) would have been refused as PROMPT_TOO_LARGE although it fits. The check after
    the call (the window really filled = PROMPT_TOO_LARGE, not counted) is unchanged.
R1.2.1-m8  2026-11-26
  * WINDOWS_DOTNET_COMMAND: window parts are built with Microsoft's own .NET 8 SDK, installed by the user in its own
    folder (ubuntu_host_data/dotnet_ms). Ubuntu's dotnet package (/usr/lib/dotnet, 8.0.134) leaves out
    Microsoft.NET.Sdk.WindowsDesktop, so it cannot build Windows Forms code (error MSB4019, first real try 23:15).
    Everything else (console and logic classes, tests) still uses the system dotnet (DOTNET_COMMAND).
R1.2.0-m8  2026-11-26
  * Window programs (milestone 8): UI_FRAMEWORKS lists the window kinds Pinky can BUILD ("winforms" only).
    A window class or the entry point of a winforms program is built with the target framework plus
    WINDOWS_TFM_SUFFIX (net8.0 -> net8.0-windows), UseWindowsForms and EnableWindowsTargeting. Pinky can build
    such code on Linux but cannot open a window, so these classes are BUILD-ONLY here; the ZenBook runs them.
    Logic classes of a window program are unchanged: plain net8.0, with their xUnit tests.
R1.1.0-m3  2026-11-24
  * Test stage: TEST_TIMEOUT, TEST_PACKAGES (xUnit), TEST_PROJECT_FOLDER.
  * Time budget re-split so that generation + build + test stay under the conductor's 300 s wait:
    OLLAMA_TIMEOUT 170 -> 130, BUILD_TIMEOUT 100 -> 60 (measured builds take 2-4 s), TEST_TIMEOUT 90.
  * FEEDBACK_MAX_TEST_LINES for failed-test feedback.
R1.0.0-m2  2026-11-24
  * New file. Replaces the settings that were scattered through the old worker
    (environment-variable defaults) and core/pinky_config.py (which the new worker
    does not use; it stays where it is for the old tool code).
  * Attempt folders live under  .../ubuntu_host_data/staging/attempts/  (a fresh
    folder per attempt; the old shared staging files are never touched).
  * dotnet cache folders are set here and handed to every dotnet command.
  * Ollama context window fixed at 8192 (must match what was measured on this
    machine: all 49 layers on the GPU). Output is capped so a runaway reply cannot
    push the window over.
  * Time limits: Ollama + build must finish inside the conductor's 300 s wait.
"""

from pathlib import Path

SETTINGS_VERSION = "R1.5.0"

# ------------------------------------------------------------------ folders
BASE_DRIVE = Path("/mnt/DA2E70C32E709A69/ubuntu_host_data")
ATTEMPTS_ROOT = BASE_DRIVE / "staging" / "attempts"     # one fresh sub-folder per attempt
KEEP_ATTEMPT_FOLDERS = 15                               # newest N are kept for inspection

DOTNET_CACHE_DIR = BASE_DRIVE / "dotnet_cache"          # becomes DOTNET_CLI_HOME
NUGET_PACKAGES_DIR = DOTNET_CACHE_DIR / ".nuget" / "packages"

# ------------------------------------------------------------------ dotnet
DOTNET_COMMAND = "dotnet"
WINDOWS_DOTNET_ROOT = BASE_DRIVE / "dotnet_ms"                  # Microsoft's SDK (has the WindowsDesktop part)
WINDOWS_DOTNET_COMMAND = str(WINDOWS_DOTNET_ROOT / "dotnet")    # used ONLY for window parts (ui_framework set)
TARGET_FRAMEWORK = "net8.0"       # same as the ZenBook
IMPLICIT_USINGS = "enable"        # same as the ZenBook's project file
NULLABLE = "enable"               # same as the ZenBook's project file
BUILD_TIMEOUT = 60.0              # seconds; a build that takes longer is reported as a
                                  # machinery problem (INFRA_ERROR), not as bad code
TEST_TIMEOUT = 90.0               # seconds for restore + build + run of the test project. A test run
                                  # that hangs AFTER the code built is blamed on the code (TEST_TIMEOUT,
                                  # e.g. an endless loop), because the machinery already proved itself.
UI_FRAMEWORKS = ("winforms",)     # window kinds Pinky can build (build only; it cannot open a window)
WINDOWS_TFM_SUFFIX = "-windows"   # net8.0 -> net8.0-windows for window classes and their entry point
TEST_PROJECT_FOLDER = "tests"     # sub-folder of the attempt folder that holds the test project
TEST_PACKAGES = (                 # (name, version) pairs, written into the test project
    ("Microsoft.NET.Test.Sdk", "17.11.1"),
    ("xunit", "2.9.2"),
    ("xunit.runner.visualstudio", "2.8.2"),
)

# ------------------------------------------------------------------ Ollama
OLLAMA_URL = "http://localhost:11434/api/generate"
OLLAMA_TAGS_URL = "http://localhost:11434/api/tags"
MODEL_NAME = "qwen3.6:35b"        # R1.4.0-moe test; was "pinky-coder"
NUM_CTX = 32768                   # context window. NEVER vary it: a different value makes Ollama reload the model.
                                  # (was 8192 for pinky-coder)
NUM_PREDICT = 4096                # most tokens one reply may contain (was 2048)
THINK = False                     # thinking for models that can think: False = off, True = on, None = do not send
                                  # the field at all (use None for a model that cannot think, e.g. pinky-coder).
                                  # A 'think' field in the request (true/false) wins over this setting.
CHARS_PER_TOKEN_ESTIMATE = 3.0    # cautious (measured 4.1), used only for the "prompt too big" pre-check
TEMPERATURE_BASE = 0.1
TEMPERATURE_STEP = 0.1            # added per earlier round/try, so a retry does not repeat the same code
TEMPERATURE_MAX = 0.4
OLLAMA_TIMEOUT = 130.0            # seconds to wait for one reply (a request may ask for less, never for more)

# (R1.5.0) the conductor sends the model and its settings; only APPROVED models may be used
APPROVED_MODELS_FILE = Path(__file__).resolve().parent / "approved_models.json"   # {"approved_models": [...]}
MIN_NUM_CTX = 2048                # smallest window a request may ask for
MAX_NUM_CTX = 131072              # largest window a request may ask for
MAX_TEMPERATURE = 2.0

# ------------------------------------------------------------------ feedback
FEEDBACK_MAX_LINES = 20           # error lines handed back for the next attempt (full text is returned too)
FEEDBACK_MAX_TEST_LINES = 24      # lines of failed-test feedback (names, expected/actual)
FEEDBACK_MAX_LINES_PER_TEST = 5   # lines kept per failed test

# ------------------------------------------------------------------ network
BIND_HOST = "0.0.0.0"
PORT = 5000

# ------------------------------------------------------------------ request limits
MAX_PROMPT_CHARS = 60000
MAX_CONTEXT_FILES = 60
MAX_FILE_CHARS = 100000

# ------------------------------------------------------------------ sanity checks
if OLLAMA_TIMEOUT + BUILD_TIMEOUT + TEST_TIMEOUT > 285.0:
    raise RuntimeError(
        "OLLAMA_TIMEOUT + BUILD_TIMEOUT + TEST_TIMEOUT must stay under 285 s so the answer reaches the "
        "conductor before its 300 s wait runs out."
    )
if NUM_PREDICT >= NUM_CTX:
    raise RuntimeError("NUM_PREDICT must be smaller than NUM_CTX.")
if THINK not in (True, False, None):
    raise RuntimeError("THINK must be True, False or None.")
