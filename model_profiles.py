r"""model_profiles.py - ZenBook Conductor: the MODEL PROFILE CATALOGUE (which LLM does which job, with which settings).

VERSION 1.0.1  (text only, CR 63: what think null means; 1.0.0 new in CR 53: backlog A2 "model profiles")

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

CHANGELOG
---------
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
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Union

PROFILES_VERSION = "1.0.1"
FILE_FORMAT = "orchestrator model profiles 1"
FILE_NAME = "model_profiles.json"
PROVIDERS = ("ollama", "gemini")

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


class Profile:
    """One profile: a model and its settings. Read-only after loading."""

    def __init__(self, name: str, raw: Dict[str, Any]):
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

    @property
    def is_local(self) -> bool:
        return self.provider == "ollama"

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
        extra = "".join([f", temperature {self.temperature}" if self.temperature is not None else "",
                         f", reply up to {self.max_tokens}" if self.max_tokens is not None else ""])
        return f"{self.name}: gemini {self.model}, up to {self.timeout:.0f} s, {self.spacing} s apart{extra}"


Selection = Union[Profile, List[Profile]]


class Catalogue:
    """The whole list: profiles by name and the default profile of each role."""

    def __init__(self, path: Path, profiles: Dict[str, Profile], roles: Dict[str, List[str]]):
        self.path = path
        self.profiles = profiles
        self.roles = roles            # role -> list of profile names (one name unless a chain)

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

    def describe(self) -> List[str]:
        lines = [f"Model profiles ({len(self.profiles)}) from {self.path}:"]
        for name in sorted(self.profiles):
            lines.append("  " + self.profiles[name].one_line())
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


def _check_profile(name: str, raw: Any) -> None:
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
    else:
        allowed = {"provider", "model", "label", "notes", "timeout", "spacing", "temperature", "max_tokens"}
        _num(raw, "spacing", where, 4.0, 600)
        _num(raw, "max_tokens", where, 16, 1_000_000, whole=True, required=False)
    unknown = sorted(set(raw) - allowed)
    if unknown:
        raise ProfileError(f"{where}: unknown setting(s) {', '.join(unknown)} for a {raw['provider']} profile "
                           f"(allowed: {', '.join(sorted(allowed))}).")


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
    unknown = sorted(set(data) - {"format", "profiles", "roles", "notes"})
    if unknown:
        raise ProfileError(f"Unknown top-level entr{'ies' if len(unknown) > 1 else 'y'}: {', '.join(unknown)}.")
    for name, raw in raw_profiles.items():
        _check_profile(name, raw)
    profiles = {name: Profile(name, raw) for name, raw in raw_profiles.items()}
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
    return Catalogue(path, profiles, roles)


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


def main() -> int:
    try:
        cat = load()
    except ProfileError as e:
        print(f"PROBLEM: {e}")
        return 1
    print(f"model_profiles {PROFILES_VERSION}")
    for line in cat.describe():
        print(line)
    print("\nThe list is in order.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
