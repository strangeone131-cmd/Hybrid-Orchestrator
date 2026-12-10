r"""model_profiles.py - ZenBook Conductor: the MODEL PROFILE CATALOGUE (which LLM does which job, with which settings).

VERSION 1.2.0  (CR 113: llama.cpp MODELS apart from profiles; 1.1.0 CR 97: llama.cpp profiles; 1.0.1 text only, CR 63:
                what think null means; 1.0.0 new in CR 53: backlog A2 "model profiles")

Why this file exists
  No program file names a model any more. The models are a SELECTION, written in ONE list in the data folder:
      C:\AI\Orchestrator\data\model_profiles.json
  (the user's decision 2026-12-04: the list is the user's own data, so it lives in the data folder and never goes to
  GitHub). ORCHESTRATOR_MODEL_PROFILES names another file (the checks use it for a made-up test list).

Two words
  PROFILE  one LLM plus its settings, under a name you choose. The same LLM with other settings is another profile
           (for example Qwen 3.6 with a 32K window for coding and with a 64K window for planning). Several versions
           of one LLM are several profiles with different model tags (for example qwen3.6:35b-q4 and qwen3.6:35b-q8).
  ROLE     a job in the orchestrator. Each role names its default profile (a cloud role may name a CHAIN: the
           first that works is used). One run can choose another profile with  --use ROLE=PROFILE .

The roles
  coder          writes one class on Pinky                                   ollama, one profile
  local_planner  makes the outline and work orders with --planner local      ollama, one profile
  planner        makes the outline and work orders with --planner gemini     gemini, a chain
  reviewer       reviews a plan made by the local planner                    gemini, a chain
  advisor        gives advice in words between rounds                        gemini, one profile
  checker        (for the tree redesign, not used yet) checks another model's piece; optional   ollama, one profile

The file's form (JSON; "notes" fields are free text for you and are not used by the programs)
  {
    "format": "orchestrator model profiles 1",
    "profiles": {
      "qwen36-code-32k": {"provider": "ollama", "model": "qwen3.6:35b", "label": "Qwen 3.6 35B-A3B",
                          "num_ctx": 32768, "num_predict": 4096, "think": false,
                          "temperature": 0.1, "temperature_step": 0.1, "temperature_max": 0.4,
                          "timeout": 130, "notes": "..."},
      "gemini-3.5-flash-lite": {"provider": "gemini", "model": "gemini-3.5-flash-lite", "label": "...",
                                "timeout": 120, "spacing": 4.5, "notes": "..."}
    },
    "roles": {"coder": "qwen36-code-32k", "planner": ["gemini-3.6-flash", "gemini-3.5-flash-lite"], ...}
  }
  ollama profile: num_ctx, num_predict, think (true / false / null = not sent: the model's own default), temperature, timeout
                  are required; temperature_step and temperature_max (a retry gets a slightly higher temperature;
                  the coder uses them), top_p, top_k and chars_per_token are optional.
  gemini profile: timeout and spacing (seconds between two sends; at least 4.0) are required; temperature and
                  max_tokens are optional (the advisor uses them). Profiles with the same Gemini model must agree on
                  timeout and spacing (the free quota belongs to the model, not to the profile).
  llamacpp profile (1.1.0, roadmap 40: llama.cpp beside Ollama on Pinky; TRIAL ONLY for now - checker_trial.py
                  takes it with --checker / --maker; no role takes it yet, so the tree, run_engine, ingest and Pinky's
                  worker cannot use it by accident). (1.2.0, CR 113) A llamacpp profile holds ONLY what is sent with
                  each request; what is fixed when the model is loaded lives in its MODEL entry (below):
                  "model"   the name of its entry in "models". Profiles of the same model share one entry, one
                            preset and one load (no reload between them), and "a model never checks its own work"
                            holds (two entries may not name the same file).
                  num_predict (the ANSWER's cap, thinking not counted), think (true or false - said explicitly),
                  temperature and timeout are required. With think true, think_budget is required: the thinking cap
                  in tokens (0 = end thinking at once); a request may then hold up to think_budget + num_predict
                  tokens, and that must stay below the MODEL's window. think_budget_message (optional) is put in when
                  the cap ends the thinking; effort (optional: minimal, low, medium, high, xhigh, max) is handed to
                  the model's chat template. top_p, top_k, min_p and chars_per_token are optional.
  llamacpp MODEL (1.2.0, CR 113; the top-level "models" part of the file, one entry per model FILE):
                  "gguf"    the model file on Pinky (an absolute Linux path; Ollama's own files in ollama_storage/blobs
                            work too). "ple" (optional) an extra file of the model (Qwen4's n-gram table).
                  num_ctx   the window (required), fixed when the model is loaded.
                  "server"  (optional) other load settings (llama-server's own names without the dashes, e.g.
                            {"n-cpu-moe": 20, "cache-type-k": "q8_0", "spec-type": "draft-mtp"}).
                  card_mib + card_stamp (optional, always together): what this model, loaded with exactly these
                            settings, puts on the graphics card (MiB above the desktop share) and the stamp of the
                            settings it was measured with. The llama.cpp door shows both after a load when they are
                            missing or out of date; the user copies them in. A changed load setting (or a changed
                            router service file on Pinky) makes the stamp out of date: the figure then counts as
                            unknown until it is measured again (the user, 2026-12-09).
                  label, notes (optional text).
                  The entry's name is the name of its PRESET on Pinky's llama.cpp server: the server's preset file
                  is MADE from the model entries (python model_profiles.py --llama-presets) and copied to Pinky.
                  What is sent with each request (sampling, thinking cap, effort, answer cap, seed) can be changed
                  for one trial with checker_trial's --setting; what is used at load time (the model's file, window
                  and server settings) is changed only in the model entry, followed by a new preset file and a server
                  restart.

How to add a new model or a new version (no program change)
  1. On Pinky: ollama pull <tag>          (Gemini: python try_model.py <name> checks that your key may use it)
  2. On Pinky: add the tag to the worker's approved list  approved_models.json  (ollama models only)
  3. Here: add a profile to data\model_profiles.json
  4. python model_profiles.py             checks the whole list and shows it
  5. python switch_model.py <profile>     loads it on Pinky (one model at a time) and times the load
  6. python local_planner_client.py ping <profile>    one small call with that profile's settings
  Then use it for one run (--use coder=<profile>) or make it a role's default in the file.

Usage (from C:\AI\Orchestrator\code):
    python model_profiles.py              check the list and show the profiles and the roles
    python model_profiles.py --llama-presets
                                          (1.1.0) also write the llama.cpp server's preset file, made from every
                                          llamacpp MODEL entry (1.2.0: one preset per model), to
                                          data\pinky_setup\llama_presets.ini (copy it to Pinky and restart the
                                          server; the file says where it came from)

CHANGELOG
---------
1.2.0  2026-12-09  CR 113 (roadmap 40 "NEXT, IN ORDER" step 1, the profile redesign A32 + A31; design note OKed by the
                   user 23:22): llama.cpp MODELS apart from profiles. NEW top-level "models": one entry per model file
                   with everything fixed at load time (gguf, ple, num_ctx, server) and the measured card figure
                   (card_mib + card_stamp). A llamacpp profile names its model and holds only per-request settings;
                   gguf, ple, num_ctx and server in a llamacpp profile are refused with a plain message ("they belong
                   in the model entry"). The preset file has one section per MODEL (named like the entry), so
                   profiles of one model share a load. Two entries may not name the same file. Every llamacpp profile
                   still shows and records its preset, file, window and load settings (taken from its model), plus
                   the model's load stamp. Ollama and Gemini profiles are read and shown exactly as before; a list
                   without "models" (no llamacpp profile) reads as before.
1.1.0  2026-12-08  CR 97 (roadmap 40 step L2; the user, 11:25-11:30): a third provider, "llamacpp" (Pinky's llama.cpp
                   server in router mode, one model loaded at a time). Its profiles name the model file (gguf, ple),
                   the window, the answer cap, thinking on or off said explicitly, the THINKING CAP (think_budget,
                   required with thinking on), an optional effort and cap message, sampling (top_p, top_k, min_p) and
                   load settings ("server"). Checked like the other kinds (a plain message for every wrong form).
                   No role takes a llamacpp profile (the roles are unchanged), so only checker_trial.py can use one.
                   NEW: --llama-presets writes the server's preset file from the profiles (one section per profile,
                   [*] parallel = 1). Ollama and Gemini profiles are read and shown exactly as before.
1.0.1  2026-12-04  text only (CR 63, backlog A13): think null was described as "the model cannot think" (help text and
                   the error message) and shown as "thinking n/a". It means the field is NOT SENT, and a model that
                   can think (Qwen 3.6, Gemma 4) then thinks (Ollama's default). The texts now say so; what is
                   accepted and what is sent do not change.
1.0.0  2026-12-04  new (CR 53).
"""

import os
import re
import sys
import json
import hashlib
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

PROFILES_VERSION = "1.2.0"
FILE_FORMAT = "orchestrator model profiles 1"
FILE_NAME = "model_profiles.json"
PROVIDERS = ("ollama", "gemini", "llamacpp")
PRESETS_NAME = "llama_presets.ini"                 # (1.1.0) data\pinky_setup\llama_presets.ini
EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max")      # (1.1.0) llama-server's --reasoning-effort levels
# (1.1.0) load settings a profile may NOT put in "server": they are set from the profile's own fields, by the router,
# or per request (llama-server's preset file takes the option names without the dashes, short forms too)
SERVER_KEYS_FORBIDDEN = {"model", "m", "ctx-size", "c", "port", "host", "alias", "a", "api-key", "models-preset",
                         "models-dir", "models-max", "ple", "shard", "reasoning-budget", "reasoning-budget-message",
                         "reasoning-effort", "parallel", "np", "hf", "hf-repo", "model-url", "mu",
                         "load-on-startup", "seed", "s", "temp", "top-p", "top-k", "min-p", "n-predict", "n"}
_SERVER_KEY = re.compile(r"^[a-z][a-z0-9-]{0,40}$")
_STAMP = re.compile(r"^[0-9a-f]{12}/[0-9a-f]{12}$")   # (1.2.0) card_stamp: <load settings>/<router service file>
MODEL_KEYS = {"label", "notes", "gguf", "ple", "num_ctx", "server", "card_mib", "card_stamp"}   # (1.2.0)
LOAD_KEYS_OF_MODEL = ("gguf", "ple", "num_ctx", "server")   # (1.2.0) refused in a llamacpp profile
_PATH = re.compile(r"^/[A-Za-z0-9._/+-]{1,400}$")

# role -> (provider, chain allowed, required)
ROLES: Dict[str, tuple] = {
    "coder":         ("ollama", False, True),
    "local_planner": ("ollama", False, True),
    "planner":       ("gemini", True,  True),
    "reviewer":      ("gemini", True,  True),
    "advisor":       ("gemini", False, True),
    "checker":       ("ollama", False, False),
}

_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")
_TAG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,127}$")


class ProfileError(Exception):
    """A plain-language problem with the profile list or a selection."""


def default_path() -> Path:
    env = os.getenv("ORCHESTRATOR_MODEL_PROFILES", "").strip()
    if env:
        return Path(env).resolve()
    return (Path(__file__).resolve().parent.parent / "data" / FILE_NAME).resolve()


class LlamaModel:
    """(1.2.0) One llama.cpp model entry: a model file with its load settings = one preset on Pinky."""

    def __init__(self, name: str, raw: Dict[str, Any]):
        self.name = name                              # = the preset's name on Pinky's llama.cpp server
        self.label: str = str(raw.get("label") or name)
        self.notes: str = str(raw.get("notes") or "")
        self.gguf: str = str(raw["gguf"])
        self.ple: str = str(raw.get("ple") or "")
        self.num_ctx: int = int(raw["num_ctx"])
        self.server: Dict[str, Any] = dict(raw.get("server") or {})
        self.card_mib: Optional[float] = None if raw.get("card_mib") is None else float(raw["card_mib"])
        self.card_stamp: str = str(raw.get("card_stamp") or "")

    def load_stamp(self) -> str:
        """12 hex digits that change whenever a setting that decides what is LOADED changes (the file, the extra
        file, the window, the server settings)."""
        text = json.dumps({"gguf": self.gguf, "ple": self.ple, "num_ctx": self.num_ctx, "server": self.server},
                          sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]

    def stamp_for(self, service_sha256: str) -> str:
        """The card_stamp this model must carry when the router's service file has this SHA-256."""
        return f"{self.load_stamp()}/{str(service_sha256 or '')[:12]}"

    def expected_mib(self, service_sha256: str) -> Optional[float]:
        """The measured card figure when it still describes today's setup; None = unknown (never measured, or
        measured with other load settings or another router service file)."""
        if self.card_mib is None or self.card_stamp != self.stamp_for(service_sha256):
            return None
        return self.card_mib

    def one_line(self) -> str:
        card = (f"{self.card_mib:.0f} MiB on the card (stamp {self.card_stamp})" if self.card_mib is not None
                else "card figure not measured yet")
        return (f"{self.name}: {self.gguf}" + (f" + {self.ple}" if self.ple else "") + f", window {self.num_ctx}"
                + (f", load settings {json.dumps(self.server, sort_keys=True)}" if self.server else "")
                + f"; {card}; load stamp {self.load_stamp()}")


class Profile:
    """One profile: a model and its settings. Read-only after loading."""

    def __init__(self, name: str, raw: Dict[str, Any], models: Optional[Dict[str, "LlamaModel"]] = None):
        self.name = name
        self.provider: str = raw["provider"]
        self.model: str = raw["model"]
        self.label: str = str(raw.get("label") or raw["model"])
        self.notes: str = str(raw.get("notes") or "")
        self.timeout: float = float(raw["timeout"])
        self.temperature: Optional[float] = None if raw.get("temperature") is None else float(raw["temperature"])
        # ollama
        self.num_ctx: Optional[int] = int(raw["num_ctx"]) if "num_ctx" in raw else None
        self.num_predict: Optional[int] = int(raw["num_predict"]) if "num_predict" in raw else None
        self.think: Optional[bool] = raw.get("think")
        self.temperature_step: float = float(raw.get("temperature_step") or 0.0)
        self.temperature_max: Optional[float] = (None if raw.get("temperature_max") is None
                                                 else float(raw["temperature_max"]))
        self.top_p: Optional[float] = None if raw.get("top_p") is None else float(raw["top_p"])
        self.top_k: Optional[int] = None if raw.get("top_k") is None else int(raw["top_k"])
        self.chars_per_token: float = float(raw.get("chars_per_token") or 3.0)
        # gemini
        self.spacing: Optional[float] = None if raw.get("spacing") is None else float(raw["spacing"])
        self.max_tokens: Optional[int] = None if raw.get("max_tokens") is None else int(raw["max_tokens"])
        # llamacpp (1.1.0; 1.2.0: the load settings come from the profile's MODEL entry)
        self.llama_model: Optional[LlamaModel] = None
        self.preset: str = name
        self.gguf: str = str(raw.get("gguf") or "")
        self.ple: str = str(raw.get("ple") or "")
        if self.provider == "llamacpp":
            if not models or raw["model"] not in models:
                raise ProfileError(f"profile '{name}': there is no model entry '{raw['model']}' in \"models\".")
            m = models[raw["model"]]
            self.llama_model = m
            self.preset = m.name                      # the preset's name on Pinky's llama.cpp server = the model's
            self.gguf, self.ple, self.num_ctx = m.gguf, m.ple, m.num_ctx
        self.min_p: Optional[float] = None if raw.get("min_p") is None else float(raw["min_p"])
        self.think_budget: Optional[int] = None if raw.get("think_budget") is None else int(raw["think_budget"])
        self.think_budget_message: str = str(raw.get("think_budget_message") or "")
        self.effort: str = str(raw.get("effort") or "")
        self.server: Dict[str, Any] = (dict(self.llama_model.server) if self.llama_model
                                       else dict(raw.get("server") or {}))

    @property
    def is_local(self) -> bool:
        """An OLLAMA profile on Pinky (the coder, the planner and the checker roles; Pinky's worker)."""
        return self.provider == "ollama"

    @property
    def is_llamacpp(self) -> bool:
        """(1.1.0) A profile for Pinky's llama.cpp server (trial only for now)."""
        return self.provider == "llamacpp"

    @property
    def reply_cap(self) -> int:
        """(1.1.0) The most tokens one request may produce: the answer cap, plus the thinking cap with thinking on."""
        return int(self.num_predict or 0) + (int(self.think_budget or 0) if self.think else 0)

    def settings(self) -> Dict[str, Any]:
        """Every setting that decides how the model answers (for the records and the log)."""
        out: Dict[str, Any] = {"profile": self.name, "provider": self.provider, "model": self.model,
                               "timeout": self.timeout}
        if self.is_local:
            out.update({"num_ctx": self.num_ctx, "num_predict": self.num_predict, "think": self.think,
                        "temperature": self.temperature})
            if self.temperature_step:
                out["temperature_step"] = self.temperature_step
            if self.temperature_max is not None:
                out["temperature_max"] = self.temperature_max
            if self.top_p is not None:
                out["top_p"] = self.top_p
            if self.top_k is not None:
                out["top_k"] = self.top_k
        elif self.is_llamacpp:                      # (1.1.0)
            out.update({"preset": self.preset, "gguf": self.gguf, "num_ctx": self.num_ctx,
                        "num_predict": self.num_predict, "think": self.think, "temperature": self.temperature})
            for key in ("think_budget", "top_p", "top_k", "min_p"):
                if getattr(self, key) is not None:
                    out[key] = getattr(self, key)
            for key in ("think_budget_message", "effort", "ple"):
                if getattr(self, key):
                    out[key] = getattr(self, key)
            if self.server:
                out["server"] = dict(self.server)
            if self.llama_model:                      # (1.2.0)
                out["load_stamp"] = self.llama_model.load_stamp()
        else:
            out["spacing"] = self.spacing
            if self.temperature is not None:
                out["temperature"] = self.temperature
            if self.max_tokens is not None:
                out["max_tokens"] = self.max_tokens
        return out

    def ollama_options(self) -> Dict[str, Any]:
        """The 'options' part of an Ollama request (without the per-try temperature rise)."""
        opts: Dict[str, Any] = {"num_ctx": self.num_ctx, "num_predict": self.num_predict}
        if self.temperature is not None:
            opts["temperature"] = self.temperature
        if self.top_p is not None:
            opts["top_p"] = self.top_p
        if self.top_k is not None:
            opts["top_k"] = self.top_k
        return opts

    def pinky_fields(self) -> Dict[str, Any]:
        """(Pinky worker R1.5.0) the fields a coding request carries, so Pinky uses exactly this profile."""
        if not self.is_local:
            raise ProfileError(f"Profile '{self.name}' is a {self.provider} profile; Pinky can only use ollama "
                               "profiles.")
        opts = self.ollama_options()
        opts["temperature_step"] = self.temperature_step
        opts["temperature_max"] = self.temperature_max if self.temperature_max is not None else self.temperature
        opts["timeout"] = self.timeout
        return {"profile": self.name, "model": self.model, "think": self.think, "options": opts}

    def one_line(self) -> str:
        if self.is_local:
            think = {True: "on", False: "off", None: "not sent (model's default)"}[self.think]
            temp = f"{self.temperature}"
            if self.temperature_step:
                temp += f" (+{self.temperature_step} per retry, up to {self.temperature_max})"
            extra = "".join([f", top_p {self.top_p}" if self.top_p is not None else "",
                             f", top_k {self.top_k}" if self.top_k is not None else ""])
            return (f"{self.name}: ollama {self.model}, context {self.num_ctx}, reply up to {self.num_predict}, "
                    f"thinking {think}, temperature {temp}{extra}, up to {self.timeout:.0f} s")
        if self.is_llamacpp:                        # (1.1.0)
            think = (f"on, capped at {self.think_budget} tokens" + (f", effort {self.effort}" if self.effort else "")
                     if self.think else "off")
            extra = "".join([f", top_p {self.top_p}" if self.top_p is not None else "",
                             f", top_k {self.top_k}" if self.top_k is not None else "",
                             f", min_p {self.min_p}" if self.min_p is not None else ""])
            return (f"{self.name}: llama.cpp {self.model}, context {self.num_ctx}, answer up to {self.num_predict}, "
                    f"thinking {think}, temperature {self.temperature}{extra}, up to {self.timeout:.0f} s")
        extra ="".join([f", temperature {self.temperature}" if self.temperature is not None else "",
                         f", reply up to {self.max_tokens}" if self.max_tokens is not None else ""])
        return f"{self.name}: gemini {self.model}, up to {self.timeout:.0f} s, {self.spacing} s apart{extra}"


Selection = Union[Profile, List[Profile]]


class Catalogue:
    """The whole list: profiles by name and the default profile of each role."""

    def __init__(self, path: Path, profiles: Dict[str, Profile], roles: Dict[str, List[str]],
                 models: Optional[Dict[str, LlamaModel]] = None):
        self.path = path
        self.profiles = profiles
        self.roles = roles            # role -> list of profile names (one name unless a chain)
        self.models = dict(models or {})      # (1.2.0) llama.cpp model entries (one preset each)

    def profile(self, name: str) -> Profile:
        if name not in self.profiles:
            raise ProfileError(f"There is no profile '{name}' in {self.path}. Profiles: "
                               f"{', '.join(sorted(self.profiles))}.")
        return self.profiles[name]

    def chain(self, role: str, overrides: Optional[Dict[str, List[str]]] = None) -> List[Profile]:
        """The profiles a role uses in this run (an override wins over the file's default)."""
        if role not in ROLES:
            raise ProfileError(f"There is no role '{role}'. Roles: {', '.join(ROLES)}.")
        names = (overrides or {}).get(role) or self.roles.get(role)
        if not names:
            raise ProfileError(f"The role '{role}' has no profile in {self.path}.")
        chosen = [self.profile(n) for n in names]
        _check_role_use(role, chosen, f"the selection for '{role}'")
        return chosen

    def one(self, role: str, overrides: Optional[Dict[str, List[str]]] = None) -> Profile:
        return self.chain(role, overrides)[0]

    def gemini_table(self, field: str) -> Dict[str, float]:
        """model name -> timeout or spacing, from every gemini profile (gemini_client looks these up by model)."""
        table: Dict[str, float] = {}
        for p in self.profiles.values():
            if p.provider == "gemini":
                table[p.model] = float(getattr(p, field))
        return table

    def llama_presets_text(self, made_at: str = "") -> str:
        """(1.1.0) The llama.cpp server's preset file (INI). (1.2.0) One section per MODEL entry, named like the
        entry, holding the model file, the window, the extra file and the load settings. Everything sent per request
        (sampling, thinking cap, effort, answer cap, seed) is NOT in it."""
        lines = ["version = 1",
                 f"; Made by model_profiles.py {PROFILES_VERSION} from {self.path.name}" + (f" at {made_at}" if made_at else ""),
                 "; Do not edit by hand: change the llamacpp model entries and run  python model_profiles.py --llama-presets",
                 "; Pinky's copy must be identical: the llama.cpp door compares the two files' SHA-256 before every load",
                 "; Start the server with:  --models-preset <this file> --models-max 1 --no-models-autoload",
                 "", "[*]", "parallel = 1"]
        for name in sorted(self.models):
            m = self.models[name]
            lines += ["", f"; {m.label}", f"[{name}]", f"model = {m.gguf}", f"ctx-size = {m.num_ctx}"]
            if m.ple:
                lines.append(f"ple = {m.ple}")
            for key in sorted(m.server):
                value = m.server[key]
                lines.append(f"{key} = {str(value).lower() if isinstance(value, bool) else value}")
        return "\n".join(lines) + "\n"

    def describe(self) -> List[str]:
        lines = [f"Model profiles ({len(self.profiles)}) from {self.path}:"]
        for name in sorted(self.profiles):
            lines.append("  " + self.profiles[name].one_line())
        if self.models:                                       # (1.2.0)
            lines.append(f"llama.cpp models ({len(self.models)}; one preset each on Pinky):")
            for name in sorted(self.models):
                users = sorted(p.name for p in self.profiles.values() if p.llama_model is self.models[name])
                lines.append("  " + self.models[name].one_line()
                             + (f"; profiles: {', '.join(users)}" if users else "; no profile uses it"))
        lines.append("Roles (default profile; --use ROLE=PROFILE changes it for one run):")
        for role in ROLES:
            names = self.roles.get(role)
            lines.append(f"  {role:<14}: {' -> '.join(names) if names else '(none)'}")
        return lines


# ======================================================================================
# loading and checking
# ======================================================================================

def _num(raw: Dict[str, Any], key: str, where: str, lo: float, hi: float, whole: bool = False,
         required: bool = True) -> None:
    if key not in raw or raw[key] is None:
        if required:
            raise ProfileError(f"{where}: '{key}' is missing.")
        return
    v = raw[key]
    if isinstance(v, bool) or not isinstance(v, (int, float)) or (whole and not isinstance(v, int)):
        raise ProfileError(f"{where}: '{key}' must be a {'whole ' if whole else ''}number (it is {v!r}).")
    if not lo <= v <= hi:
        raise ProfileError(f"{where}: '{key}' is {v}; it must be between {lo} and {hi}.")


def _check_model(name: str, raw: Any) -> None:
    """(1.2.0) One llama.cpp model entry. Raises ProfileError with a plain message."""
    where = f"model '{name}'"
    if not _NAME.match(name):
        raise ProfileError(f"{where}: a model name may use letters, digits, '.', '_' and '-' only (at most 64 "
                           "characters); it is also the preset's name on Pinky.")
    if not isinstance(raw, dict):
        raise ProfileError(f"{where}: must be an object {{...}}.")
    unknown = sorted(set(raw) - MODEL_KEYS)
    if unknown:
        raise ProfileError(f"{where}: unknown setting(s) {', '.join(unknown)} for a model entry (allowed: "
                           f"{', '.join(sorted(MODEL_KEYS))}; what is sent with each request belongs in a profile).")
    for key in ("label", "notes"):
        if key in raw and not isinstance(raw[key], str):
            raise ProfileError(f"{where}: '{key}' must be text.")
    for key, required in (("gguf", True), ("ple", False)):
        if key not in raw and not required:
            continue
        if not isinstance(raw.get(key), str) or not _PATH.match(raw[key]) or "/../" in raw[key]:
            raise ProfileError(f"{where}: '{key}' must be the file's full path on Pinky, e.g. "
                               "/mnt/.../llama_models/model.gguf (letters, digits and . _ - + / only; it is "
                               f"{raw.get(key)!r}).")
    _num(raw, "num_ctx", where, 512, 1048576, whole=True)
    _check_server(raw.get("server", {}), where)
    has_mib, has_stamp = raw.get("card_mib") is not None, raw.get("card_stamp") is not None
    if has_mib != has_stamp:
        raise ProfileError(f"{where}: 'card_mib' and 'card_stamp' go together (copy both from the llama.cpp door's "
                           "message after a load).")
    if has_mib:
        _num(raw, "card_mib", where, 1, 1048576)
        if not isinstance(raw["card_stamp"], str) or not _STAMP.match(raw["card_stamp"]):
            raise ProfileError(f"{where}: 'card_stamp' must be copied exactly from the llama.cpp door's message "
                               f"(12 hex digits / 12 hex digits; it is {raw['card_stamp']!r}).")


def _check_profile(name: str, raw: Any, models: Optional[Dict[str, Any]] = None) -> None:
    """(1.2.0) models = the raw model entries (needed for a llamacpp profile)."""
    where = f"profile '{name}'"
    if not _NAME.match(name):
        raise ProfileError(f"{where}: a profile name may use letters, digits, '.', '_' and '-' only "
                           "(at most 64 characters).")
    if not isinstance(raw, dict):
        raise ProfileError(f"{where}: must be an object {{...}}.")
    if raw.get("provider") not in PROVIDERS:
        raise ProfileError(f"{where}: 'provider' must be one of {', '.join(PROVIDERS)} (it is "
                           f"{raw.get('provider')!r}).")
    if not isinstance(raw.get("model"), str) or not _TAG.match(raw["model"]):
        raise ProfileError(f"{where}: 'model' must be the model's exact name, e.g. qwen3.6:35b (it is "
                           f"{raw.get('model')!r}).")
    for key in ("label", "notes"):
        if key in raw and not isinstance(raw[key], str):
            raise ProfileError(f"{where}: '{key}' must be text.")
    _num(raw, "timeout", where, 1, 3600)
    _num(raw, "temperature", where, 0, 2, required=False)
    if raw["provider"] == "ollama":
        allowed = {"provider", "model", "label", "notes", "num_ctx", "num_predict", "think", "temperature",
                   "temperature_step", "temperature_max", "top_p", "top_k", "chars_per_token", "timeout"}
        _num(raw, "num_ctx", where, 512, 262144, whole=True)
        _num(raw, "num_predict", where, 16, 262144, whole=True)
        if raw["num_predict"] >= raw["num_ctx"]:
            raise ProfileError(f"{where}: 'num_predict' ({raw['num_predict']}) must be smaller than 'num_ctx' "
                               f"({raw['num_ctx']}).")
        if "think" not in raw or raw["think"] not in (True, False, None):
            raise ProfileError(f"{where}: 'think' must be true, false or null (null = not sent: the model's own default).")
        _num(raw, "temperature", where, 0, 2)
        _num(raw, "temperature_step", where, 0, 1, required=False)
        _num(raw, "temperature_max", where, 0, 2, required=False)
        if raw.get("temperature_max") is not None and raw["temperature_max"] < raw["temperature"]:
            raise ProfileError(f"{where}: 'temperature_max' must not be below 'temperature'.")
        _num(raw, "top_p", where, 0, 1, required=False)
        _num(raw, "top_k", where, 1, 1000, whole=True, required=False)
        _num(raw, "chars_per_token", where, 1, 10, required=False)
    elif raw["provider"] == "llamacpp":                 # (1.1.0; 1.2.0 the load settings in the model entry)
        allowed = {"provider", "model", "label", "notes", "num_predict", "think", "think_budget",
                   "think_budget_message", "effort", "temperature", "top_p", "top_k", "min_p", "chars_per_token",
                   "timeout"}
        _check_llamacpp(raw, where, models or {})
    else:
        allowed = {"provider", "model", "label", "notes", "timeout", "spacing", "temperature", "max_tokens"}
        _num(raw, "spacing", where, 4.0, 600)
        _num(raw, "max_tokens", where, 16, 1_000_000, whole=True, required=False)
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ProfileError(f"{where}: unknown setting(s) {', '.join(unknown)} for a {raw['provider']} profile "
                           f"(allowed: {', '.join(sorted(allowed))}).")


def _check_llamacpp(raw: Dict[str, Any], where: str, models: Dict[str, Any]) -> None:
    """(1.1.0) The settings of a llamacpp profile. Raises ProfileError with a plain message.
    (1.2.0) Its load settings are in its model entry: models = the raw model entries."""
    in_profile = [k for k in LOAD_KEYS_OF_MODEL if k in raw]
    if in_profile:
        raise ProfileError(f"{where}: '{in_profile[0]}' is fixed when the model is LOADED, so it belongs in the model "
                           f"entry '{raw.get('model')}' (\"models\"), not in a profile.")
    if raw.get("model") not in models:
        raise ProfileError(f"{where}: 'model' must name an entry of \"models\" (it is {raw.get('model')!r}; models: "
                           f"{', '.join(sorted(models)) or 'none'}).")
    window = int(models[raw["model"]]["num_ctx"])
    _num(raw, "num_predict", where, 16, 262144, whole=True)
    if raw.get("think") not in (True, False):
        raise ProfileError(f"{where}: 'think' must be true or false (say it explicitly for llama.cpp).")
    if raw["think"]:
        _num(raw, "think_budget", where, 0, 262144, whole=True)
    else:
        for key in ("think_budget", "think_budget_message", "effort"):
            if key in raw:
                raise ProfileError(f"{where}: '{key}' is only used with thinking on (think true).")
    cap = raw["num_predict"] + (raw["think_budget"] if raw["think"] else 0)
    if cap >= window:
        raise ProfileError(f"{where}: the answer cap 'num_predict' ({raw['num_predict']})"
                           + (f" plus the thinking cap 'think_budget' ({raw['think_budget']})" if raw["think"] else "")
                           + f" must be smaller than the window of its model '{raw['model']}' ({window}).")
    if "think_budget_message" in raw and (not isinstance(raw["think_budget_message"], str)
                                          or not 0 < len(raw["think_budget_message"]) <= 200
                                          or "\n" in raw["think_budget_message"]):
        raise ProfileError(f"{where}: 'think_budget_message' must be one line of text (1 to 200 characters).")
    if "effort" in raw and raw["effort"] not in EFFORTS:
        raise ProfileError(f"{where}: 'effort' must be one of {', '.join(EFFORTS)} (it is {raw['effort']!r}).")
    _num(raw, "temperature", where, 0, 2)
    _num(raw, "top_p", where, 0, 1, required=False)
    _num(raw, "top_k", where, 1, 1000, whole=True, required=False)
    _num(raw, "min_p", where, 0, 1, required=False)
    _num(raw, "chars_per_token", where, 1, 10, required=False)


def _check_server(server: Any, where: str) -> None:
    """(1.1.0 in the profile check; 1.2.0 of a model entry) The load settings for llama-server."""
    if not isinstance(server, dict):
        raise ProfileError(f"{where}: 'server' must be an object of load settings, e.g. {{\"n-cpu-moe\": 20}}.")
    for key, value in server.items():
        if not _SERVER_KEY.match(str(key)):
            raise ProfileError(f"{where}: 'server' setting {key!r}: write llama-server's option name without the "
                               "dashes, in small letters (e.g. n-cpu-moe).")
        if key in SERVER_KEYS_FORBIDDEN:
            raise ProfileError(f"{where}: 'server' may not set '{key}': it comes from the profile's own fields, the "
                               "router or each request.")
        if isinstance(value, bool) or isinstance(value, (int, float)):
            continue
        if not isinstance(value, str) or not value.strip() or any(c in value for c in "\n\r;[]#="):
            raise ProfileError(f"{where}: 'server' setting '{key}' must be a number, true/false or a short "
                               f"text without ; [ ] # = or line breaks (it is {value!r}).")


def _check_role_use(role: str, chosen: Sequence[Profile], where: str) -> None:
    provider, chain_ok, _ = ROLES[role]
    if len(chosen) > 1 and not chain_ok:
        raise ProfileError(f"{where}: the role '{role}' takes ONE profile, not a chain.")
    for p in chosen:
        if p.provider != provider:
            raise ProfileError(f"{where}: the role '{role}' needs {'an' if provider == 'ollama' else 'a'} {provider} "
                               f"profile; '{p.name}' is {p.provider}.")


def _names(value: Any, where: str) -> List[str]:
    names = [value] if isinstance(value, str) else value
    if not isinstance(names, list) or not names or not all(isinstance(n, str) and n.strip() for n in names):
        raise ProfileError(f"{where}: must be a profile name or a list of profile names.")
    if len(set(names)) != len(names):
        raise ProfileError(f"{where}: names a profile twice.")
    return [n.strip() for n in names]


def parse(data: Any, path: Path) -> Catalogue:
    """Check the file's content and build the catalogue. Raises ProfileError with a plain message."""
    if not isinstance(data, dict):
        raise ProfileError("The file must hold one JSON object {...}.")
    if data.get("format") != FILE_FORMAT:
        raise ProfileError(f"'format' must be \"{FILE_FORMAT}\" (it is {data.get('format')!r}).")
    raw_profiles, raw_roles = data.get("profiles"), data.get("roles")
    if not isinstance(raw_profiles, dict) or not raw_profiles:
        raise ProfileError("'profiles' must be an object with at least one profile.")
    if not isinstance(raw_roles, dict):
        raise ProfileError("'roles' must be an object: role -> profile name (or a list for a chain).")
    raw_models = data.get("models", {})                  # (1.2.0) llama.cpp model entries
    if not isinstance(raw_models, dict):
        raise ProfileError("'models' must be an object: model name -> its file, window and load settings.")
    unknown = sorted(set(data) - {"format", "profiles", "roles", "notes", "models"})
    if unknown:
        raise ProfileError(f"Unknown top-level entr{'ies' if len(unknown) > 1 else 'y'}: {', '.join(unknown)}.")
    for name, raw in raw_models.items():
        _check_model(name, raw)
    files: Dict[str, str] = {}
    for name, raw in raw_models.items():
        first = files.setdefault(raw["gguf"], name)
        if first != name:
            raise ProfileError(f"Models '{first}' and '{name}' both name the file {raw['gguf']}: one file is one "
                               "model (change that model's window or load settings instead).")
    models = {name: LlamaModel(name, raw) for name, raw in raw_models.items()}
    for name, raw in raw_profiles.items():
        _check_profile(name, raw, raw_models)
    profiles = {name: Profile(name, raw, models) for name, raw in raw_profiles.items()}
    # the free quota belongs to the Gemini model: profiles of the same model must agree on its limits
    seen: Dict[str, Profile] = {}
    for p in profiles.values():
        if p.provider != "gemini":
            continue
        first = seen.setdefault(p.model, p)
        if (first.timeout, first.spacing) != (p.timeout, p.spacing):
            raise ProfileError(f"Profiles '{first.name}' and '{p.name}' both use {p.model} but differ in 'timeout' "
                               "or 'spacing'; give them the same values.")
    roles: Dict[str, List[str]] = {}
    for role, value in raw_roles.items():
        if role not in ROLES:
            raise ProfileError(f"'roles' names an unknown role '{role}'. Roles: {', '.join(ROLES)}.")
        names = _names(value, f"role '{role}'")
        for n in names:
            if n not in profiles:
                raise ProfileError(f"role '{role}' names the profile '{n}', which is not in 'profiles'.")
        _check_role_use(role, [profiles[n] for n in names], f"role '{role}'")
        roles[role] = names
    missing = [r for r, (_, _, required) in ROLES.items() if required and r not in roles]
    if missing:
        raise ProfileError(f"'roles' has no default for: {', '.join(missing)}.")
    return Catalogue(path, profiles, roles, models)


def load(path: Optional[Path] = None) -> Catalogue:
    path = Path(path) if path else default_path()
    if not path.is_file():
        raise ProfileError(f"The model profile list {path} is missing. It belongs in the data folder (CR 53 creates "
                           "it); see the top of model_profiles.py for its form.")
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise ProfileError(f"The model profile list {path} cannot be read as JSON ({e}).") from e
    try:
        return parse(data, path)
    except ProfileError as e:
        raise ProfileError(f"In {path}: {e}") from e


def parse_use(values: Optional[Sequence[str]]) -> Dict[str, List[str]]:
    """--use ROLE=PROFILE (repeatable; a chain as ROLE=A,B). Returns role -> names. Raises ProfileError."""
    out: Dict[str, List[str]] = {}
    for v in values or ():
        role, sep, rest = str(v).partition("=")
        role = role.strip()
        if not sep or not role or not rest.strip():
            raise ProfileError(f"--use {v!r}: write it as ROLE=PROFILE, e.g. --use coder=qwen36-code-32k.")
        if role not in ROLES:
            raise ProfileError(f"--use {v!r}: there is no role '{role}'. Roles: {', '.join(ROLES)}.")
        if role in out:
            raise ProfileError(f"--use names the role '{role}' twice.")
        out[role] = _names([n.strip() for n in rest.split(",")], f"--use {v!r}")
    return out


def check_use(catalogue: Catalogue, overrides: Dict[str, List[str]], allowed_roles: Sequence[str]) -> None:
    """Every --use must name a role this program uses and real profiles of the right kind."""
    for role in overrides:
        if role not in allowed_roles:
            raise ProfileError(f"--use {role}=...: this program does not use the role '{role}' (it uses: "
                               f"{', '.join(allowed_roles)}).")
        catalogue.chain(role, overrides)


def presets_path(catalogue: Catalogue) -> Path:
    """(1.1.0) Where --llama-presets writes: data\\pinky_setup\\llama_presets.ini next to the profile list."""
    return catalogue.path.parent / "pinky_setup" / PRESETS_NAME


def write_llama_presets(catalogue: Catalogue) -> Path:
    """(1.1.0) Write the server's preset file. Raises ProfileError when there is no llamacpp profile."""
    import datetime
    if not catalogue.models:
        raise ProfileError(f"{catalogue.path} has no llama.cpp model, so there is no preset file to make.")
    path = presets_path(catalogue)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = catalogue.llama_presets_text(datetime.datetime.now().isoformat(timespec="minutes"))
    path.write_bytes(text.encode("utf-8"))           # LF line endings: the file goes to Pinky (Linux)
    return path


def main(argv: Optional[Sequence[str]] = None) -> int:
    args = list(sys.argv[1:] if argv is None else argv)
    unknown = [a for a in args if a != "--llama-presets"]
    if unknown:
        print(f"PROBLEM: unknown option(s) {' '.join(unknown)}. Use no option, or --llama-presets.")
        return 1
    try:
        cat = load()
    except ProfileError as e:
        print(f"PROBLEM: {e}")
        return 1
    print(f"model_profiles {PROFILES_VERSION}")
    for line in cat.describe():
        print(line)
    print("\nThe list is in order.")
    if "--llama-presets" in args:
        try:
            path = write_llama_presets(cat)
        except (ProfileError, OSError) as e:
            print(f"PROBLEM: {e}")
            return 1
        count = len(cat.models)
        print(f"\nllama.cpp preset file written ({count} preset(s)): {path}\n"
              "Copy it to Pinky as  ubuntu_host_data/llama_cpp/llama_presets.ini  and restart the llama.cpp server.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
