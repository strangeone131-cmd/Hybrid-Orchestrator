r"""try_all_models.py - test every Gemini text model your key can see, newest version first. (helper, ZenBook)

VERSION 1.0.2  (harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22)

Usage (from C:\AI\Orchestrator\code):
    python try_all_models.py              list the models, sort them (highest version number first; inside one
                                          version: pro, then flash, then flash-lite, then the rest), and send ONE
                                          tiny test call to each. Calls are spaced 4.5 s apart (send to send).
    python try_all_models.py --limit 10   test only the first 10 of the sorted list

Each test uses 1 request of that model's own free quota. Nothing else is changed.
The result table is printed and saved to  tools\model_survey.txt .

CHANGELOG
---------
1.0.2  2026-12-03  text only (CR 48, the project is renamed from "harness" to "orchestrator"): help
                   text, comments and messages say "orchestrator" and the folder C:\AI\Orchestrator (CR 44). Older
                   entries keep the words of their time. Internal names (HARNESS_..., HarnessLayoutProbe) follow in
                   CR 49, texts sent to the models in CR 50. No change in what the program does.
1.0.1  2026-11-29  text only (CR 22): the help text names the new folder layout C:\AI\Harness\code + C:\AI\Harness\data.
                   From this version on all locations follow that layout; folder names in older entries describe the
                   layout of their time. No change in what the program does.
1.0.0  2026-11-24  new.
"""

import os
import re
import sys
import time
import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import conductor_config as cfg
from gemini_client import GeminiClient, GeminiError

SKIP_WORDS = ("image", "tts", "audio", "live", "embedding", "robotics", "computer-use", "native", "transcribe",
              "banana", "customtools")
TIER_ORDER = {"pro": 0, "flash": 1, "flash-lite": 2}


def version_of(name: str):
    m = re.search(r"gemini-(\d+(?:\.\d+)?)", name)
    return float(m.group(1)) if m else -1.0


def tier_of(name: str) -> int:
    n = name.lower()
    if "flash-lite" in n or "flash_lite" in n:
        return TIER_ORDER["flash-lite"]
    if "flash" in n:
        return TIER_ORDER["flash"]
    if "pro" in n:
        return TIER_ORDER["pro"]
    return 9


def visible_models():
    from google import genai
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    names = []
    for m in client.models.list():
        name = str(getattr(m, "name", "")).replace("models/", "")
        actions = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
        if "gemini" not in name.lower() or any(w in name.lower() for w in SKIP_WORDS):
            continue
        if actions and "generateContent" not in actions:
            continue
        names.append(name)
    return sorted(set(names), key=lambda n: (-version_of(n), tier_of(n), n))


def main(argv) -> int:
    if not os.environ.get("GEMINI_API_KEY", "").strip():
        print("GEMINI_API_KEY is not set.")
        return 1
    limit = 0
    if "--limit" in argv:
        try:
            limit = int(argv[argv.index("--limit") + 1])
        except (IndexError, ValueError):
            print("--limit needs a number")
            return 2
    try:
        models = visible_models()
    except Exception as e:
        print(f"Could not list the models: {type(e).__name__}: {e}")
        return 1
    if limit:
        models = models[:limit]
    print(f"Testing {len(models)} models, newest version first, about {len(models) * 4.5 / 60:.1f} minutes at "
          f"4.5 s per call. Ctrl+C stops (results so far are kept).\n")

    client = GeminiClient(say=lambda s: None, retry_waits=(),
                          log_path=cfg.TOOLS_DIR / "model_survey_log.jsonl")
    rows = []
    try:
        for i, name in enumerate(models, start=1):
            client.model = name
            t0 = time.monotonic()
            try:
                data = client.generate_json("You answer with one JSON object and nothing else.",
                                            'Reply with exactly this JSON: {"reply": "pong"}',
                                            purpose="model survey", max_tokens=256)
                ok = isinstance(data, dict) and data.get("reply") == "pong"
                result = "WORKS" if ok else "ANSWERS (unexpected content)"
                detail = ""
            except GeminiError as e:
                result = f"no ({e.kind})"
                detail = e.message[:120].replace("\n", " ")
            secs = time.monotonic() - t0
            rows.append((name, result, secs, detail))
            print(f"  {i:>3}/{len(models)}  {name:<42} {result:<28} {secs:5.1f} s")
    except KeyboardInterrupt:
        print("\nStopped by Ctrl+C.")

    works = [r for r in rows if r[1] == "WORKS"]
    lines = [f"Model survey {datetime.datetime.now():%Y-%m-%d %H:%M}  ({len(rows)} tested, {len(works)} work)", "",
             "WORKS on this key (newest first):"]
    lines += [f"  {r[0]}" for r in works] or ["  (none)"]
    lines += ["", "All results:"]
    lines += [f"  {r[0]:<42} {r[1]:<28} {r[3]}" for r in rows]
    report = "\n".join(lines)
    out = cfg.TOOLS_DIR / "model_survey.txt"
    out.write_text(report + "\n", encoding="utf-8")
    print("\n" + report)
    print(f"\nSaved to {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
