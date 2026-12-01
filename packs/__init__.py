r"""packs/__init__.py - part of work_order.py: the list of language packs, and the model's complete texts for a request to Pinky.

VERSION 1.0.0  (2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple

from orders.basics import DEFAULT_LANGUAGE, WorkOrderError  # noqa: F401
from packs.csharp import CSharpPack  # noqa: F401


PACKS = {"csharp": CSharpPack()}

def get_pack(language: Optional[str]):
    lang = (language or DEFAULT_LANGUAGE).strip().lower()
    if lang not in PACKS:
        raise WorkOrderError("NO_LANGUAGE_PACK", f"there is no language pack for '{lang}' yet "
                                                 f"(available: {', '.join(sorted(PACKS))}).")
    return PACKS[lang]

def add_model_texts(payload: Dict[str, Any]) -> Dict[str, Any]:
    """Fill 'system_text' and 'user_text' of a request to Pinky from its other fields, with the language's pack.
    These are the COMPLETE texts the model reads (Pinky adds nothing). Returns the same dictionary."""
    pack = get_pack(payload.get("language"))
    payload["system_text"] = pack.model_system_text(payload.get("unit_type", ""), payload.get("ui_framework", ""))
    payload["user_text"] = pack.model_user_text(payload)
    return payload

def model_texts_record(payload: Dict[str, Any]) -> str:
    """One text for the database: exactly what the model received (system part, then user part)."""
    return ("=== SYSTEM (instructions) ===\n" + str(payload.get("system_text") or "")
            + "\n\n=== USER (the request) ===\n" + str(payload.get("user_text") or ""))
