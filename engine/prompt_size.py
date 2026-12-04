r"""engine/prompt_size.py - the PROMPT-SIZE ALARM: is a prompt small enough before it is sent to a model?

VERSION 1.0.0  (2026-12-04, CR 55; roadmap.md section 39.8)

Why
  Small models drop key words from long prompts (the user has seen "monthly" vanish). The tree redesign keeps every
  prompt FAR below the model's window (Qwen 3.6: 32K for coding). This alarm estimates a prompt's size BEFORE it is
  sent and answers one of three levels:
    OK     below the warning size
    WARN   at or above PROMPT_ALARM_WARN_TOKENS: it may be sent, but the alarm says so on screen and in the log
    STOP   at or above PROMPT_ALARM_STOP_TOKENS: it must NOT be sent; the reason code is PROMPT_TOO_LARGE and the
           piece goes back to be split smaller (engine/reason_codes.py)
  The size is an ESTIMATE: characters / PROMPT_ALARM_CHARS_PER_TOKEN (cautious, like the local planner's pre-check).
  Nothing here calls a model.

CHANGELOG
---------
1.0.0  2026-12-04  new (CR 55): phase 2 groundwork of the tree redesign. local_planner_client 1.1.0 shows its WARN
                   line; the tree stations (phase 4) will also refuse at STOP.
"""

from typing import NamedTuple, Optional

import conductor_config as cfg

LEVEL_OK = "OK"
LEVEL_WARN = "WARN"
LEVEL_STOP = "STOP"


class PromptSize(NamedTuple):
    level: str          # OK / WARN / STOP
    tokens: int         # the estimate
    message: str        # one plain line for the screen and the log ("" when OK)


def estimate_tokens(text: str, chars_per_token: Optional[float] = None) -> int:
    per = float(chars_per_token or cfg.PROMPT_ALARM_CHARS_PER_TOKEN)
    return int(len(text or "") / per + 0.999)


def check_prompt(system: str, prompt: str, purpose: str = "", warn_tokens: Optional[int] = None,
                 stop_tokens: Optional[int] = None) -> PromptSize:
    """The alarm for one request (system text + prompt together)."""
    warn = int(warn_tokens if warn_tokens is not None else cfg.PROMPT_ALARM_WARN_TOKENS)
    stop = int(stop_tokens if stop_tokens is not None else cfg.PROMPT_ALARM_STOP_TOKENS)
    tokens = estimate_tokens((system or "") + (prompt or ""))
    what = purpose or "request"
    if tokens >= stop:
        return PromptSize(LEVEL_STOP, tokens, f"PROMPT ALARM - STOP: {what} is about {tokens} tokens, at or over the "
                                              f"stop size {stop}. Nothing may be sent; split the piece smaller.")
    if tokens >= warn:
        return PromptSize(LEVEL_WARN, tokens, f"PROMPT ALARM - WARNING: {what} is about {tokens} tokens, at or over "
                                              f"the warning size {warn} (stop size {stop}).")
    return PromptSize(LEVEL_OK, tokens, "")
