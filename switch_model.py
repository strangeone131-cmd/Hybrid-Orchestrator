r"""switch_model.py - load one model profile on Pinky by hand (the model-switch step on its own). (helper, ZenBook)

VERSION 1.0.0  (new in CR 53)

Usage (from C:\AI\Orchestrator\code):
    python switch_model.py                     show the profiles and the roles (nothing is sent)
    python switch_model.py qwen36-code-32k     make Ollama on Pinky hold exactly this profile's model: unload any
                                               other model first, load this one with its window size, time the load,
                                               stop if more than one model is loaded, show the share on the card
    python switch_model.py --host ADDRESS qwen36-code-32k      use only this Pinky address

The runs do this step themselves (run_engine.py before step 1, ingest.py --planner local before planning); this
helper is for setting up a new model, or for checking Pinky after a restart. The result is also written to
data\tools\model_switch_log.jsonl.

CHANGELOG
---------
1.0.0  2026-12-04  new (CR 53).
"""

import sys
import argparse

import conductor_config as cfg
import model_profiles as MP
from engine.model_switch import switch_model, log_switch

TOOL_VERSION = "1.0.0"


def main(argv) -> int:
    ap = argparse.ArgumentParser(description="Load one model profile on Pinky (one model at a time).")
    ap.add_argument("profile", nargs="?", default="", help="the profile name (see python model_profiles.py)")
    ap.add_argument("--host", default="", help="use only this Pinky address")
    args = ap.parse_args(argv[1:])
    cat = cfg.MODEL_PROFILES
    if not args.profile:
        for line in cat.describe():
            print(line)
        print("\nName a profile to load it, e.g.:  python switch_model.py " + cat.one("coder").name)
        return 0
    try:
        profile = cat.profile(args.profile)
    except MP.ProfileError as e:
        print(f"PROBLEM: {e}")
        return 2
    print(f"switch_model {TOOL_VERSION}: {profile.one_line()}")
    result = switch_model(profile, [args.host] if args.host else cfg.PINKY_HOSTS, cfg.OLLAMA_PORT,
                          cfg.MODEL_CHECK_TIMEOUT, cfg.MODEL_LOAD_TIMEOUT, cfg.MODEL_UNLOAD_TIMEOUT)
    log_switch(result.record, result.ok, result.message, "switch_model.py", cfg.TOOLS_DIR)
    print(("SWITCH DONE: " if result.ok else "SWITCH STOPPED: ") + result.message)
    return 0 if result.ok else 1


if __name__ == "__main__":
    import run_log
    sys.exit(run_log.run("switch_model", lambda: main(sys.argv)))
