r"""try_model.py - which Gemini models can my API key use? (helper, ZenBook)

VERSION 1.0.2  (harness -> orchestrator, CR 48; 1.0.1 help text for the new folder layout, CR 22)

Usage (from C:\AI\Orchestrator\code):
    python try_model.py list                     lists the Gemini text models your key can see (no quota used)
    python try_model.py gemini-3.8-flash         sends ONE tiny test call to that model and says if it works
                                                 (uses 1 request of that model's free quota)

A model can be visible in the list but still have no free quota: the test call then fails with QUOTA
(often "limit: 0"). Only the test call proves a model is usable on your free tier.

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
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from gemini_client import GeminiClient, GeminiError


def list_models() -> int:
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        print("GEMINI_API_KEY is not set.")
        return 1
    try:
        from google import genai
    except ImportError:
        print("The google-genai package is not installed.")
        return 1
    client = genai.Client(api_key=key)
    rows = []
    for m in client.models.list():
        name = str(getattr(m, "name", "")).replace("models/", "")
        actions = getattr(m, "supported_actions", None) or getattr(m, "supported_generation_methods", None) or []
        if "gemini" not in name.lower():
            continue
        if actions and "generateContent" not in actions:
            continue
        rows.append((name, str(getattr(m, "display_name", "") or "")))
    print(f"{len(rows)} Gemini text models visible to your key:")
    for name, display in sorted(rows):
        print(f"  {name:<45} {display}")
    print("\nVisible does not mean free. Test one with:  python try_model.py <model name>")
    return 0


def test_model(model: str) -> int:
    try:
        c = GeminiClient(model=model, say=lambda s: None, retry_waits=())
        t0 = time.monotonic()
        data = c.generate_json("You answer with one JSON object and nothing else.",
                               'Reply with exactly this JSON: {"reply": "pong"}', purpose="try_model",
                               max_tokens=256)
        print(f"{model}: WORKS  (reply {data}, {time.monotonic() - t0:.1f} s)")
        return 0
    except GeminiError as e:
        print(f"{model}: DOES NOT WORK  [{e.kind}] {e.message[:300]}")
        if e.kind == "QUOTA":
            print("  -> no free quota for this model on your key (or this minute's/day's quota is used up).")
        elif e.kind == "MODEL_NOT_FOUND":
            print("  -> the name is wrong or the model is retired. Check the spelling with:  python try_model.py list")
        return 1


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(2)
    sys.exit(list_models() if sys.argv[1] == "list" else test_model(sys.argv[1]))
