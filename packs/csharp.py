r"""packs/csharp.py - part of work_order.py: the C# LANGUAGE PACK: everything C#-specific (signatures, reading public members, rules, tests, the model texts).

VERSION 1.0.0  (2026-11-28: split out of work_order.py 1.4.4 word for word; no behaviour change)
"""

import re
import sys
import json
from typing import Any, Dict, List, Optional, Tuple

from orders.basics import _IDENT, WorkOrderError, _norm_space  # noqa: F401


def _strip_comments_and_strings(code: str) -> str:
    """Remove comments; blank out the inside of string and char literals (keeps braces/parens honest)."""
    out = []
    i, n = 0, len(code)
    while i < n:
        c = code[i]
        nxt = code[i + 1] if i + 1 < n else ""
        if c == "/" and nxt == "/":
            j = code.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "/" and nxt == "*":
            j = code.find("*/", i + 2)
            i = n if j < 0 else j + 2
            out.append(" ")
            continue
        if c == "@" and nxt == '"' or (c == "$" and nxt == "@" and i + 2 < n and code[i + 2] == '"') \
                or (c == "@" and nxt == "$" and i + 2 < n and code[i + 2] == '"'):
            # verbatim string: "" is an escaped quote
            start = code.find('"', i)
            j = start + 1
            while j < n:
                if code[j] == '"':
                    if j + 1 < n and code[j + 1] == '"':
                        j += 2
                        continue
                    break
                j += 1
            out.append('""')
            i = j + 1
            continue
        if c == '"' and code[i:i + 3] == '"""':
            j = code.find('"""', i + 3)
            i = n if j < 0 else j + 3
            out.append('""')
            continue
        if c == '"' or (c == "$" and nxt == '"'):
            j = code.find('"', i) + 1
            while j < n and code[j] != '"':
                if code[j] == "\\":
                    j += 1
                j += 1
            out.append('""')
            i = j + 1
            continue
        if c == "'":
            j = i + 1
            while j < n and code[j] != "'":
                if code[j] == "\\":
                    j += 1
                j += 1
            if j - i <= 8:                     # a char literal such as 'a' or '\n'
                out.append("' '")
                i = j + 1
                continue
        out.append(c)
        i += 1
    return "".join(out)

def _skip_block(text: str, i: int, open_ch: str = "{", close_ch: str = "}") -> int:
    """text[i] is open_ch; return the index just after its matching close_ch."""
    depth = 0
    n = len(text)
    while i < n:
        if text[i] == open_ch:
            depth += 1
        elif text[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n

def _drop_attributes(chunk: str) -> str:
    s = chunk.strip()
    while s.startswith("["):
        end = _skip_block(s, 0, "[", "]")
        s = s[end:].strip()
    return s

def _cut_after_params(header: str) -> str:
    """'public X(int a) : base(a)' -> 'public X(int a)'; generic constraints are dropped too."""
    p = header.find("(")
    if p < 0:
        return header
    end = _skip_block(header, p, "(", ")")
    return header[:end]

class CSharpPack:
    name = "csharp"
    file_extension = ".cs"
    _KINDS = r"(?:class|interface|enum|struct|record(?:\s+(?:class|struct))?)"

    # ---- signatures -------------------------------------------------------------------------------------
    @staticmethod
    def normalize(sig: str) -> str:
        s = re.sub(r"^[-*\d.)\s]+(?=public|internal|protected|static|\w)", "", str(sig).strip())
        s = s.rstrip(";").strip()
        s = _norm_space(s)
        s = re.sub(r"\s*([(),<>\[\]{};?])\s*", r"\1", s)
        s = s.replace(",", ", ").replace("{", " { ").replace("}", " } ").replace(";", "; ")
        return _norm_space(s)

    @staticmethod
    def member_kind(sig: str, class_name: str) -> str:
        """constructor | method | property | field | event | other"""
        s = _norm_space(sig)
        if re.search(r"\bevent\b", s):
            return "event"
        if "(" in s and (not "{" in s or s.find("(") < s.find("{")):
            head = s[:s.find("(")].strip()
            last = head.split()[-1] if head.split() else ""
            last = re.sub(r"<.*$", "", last)
            words = [w for w in head.split() if w not in ("public", "internal", "protected", "private", "static",
                                                          "virtual", "override", "abstract", "sealed", "async",
                                                          "new", "extern", "unsafe", "partial", "readonly")]
            if last == class_name and len(words) == 1:
                return "constructor"
            return "method"
        if "{" in s and re.search(r"\b(get|set|init)\b", s):
            return "property"
        if re.search(r"\b(const|readonly)\b", s):
            return "field"
        return "other"

    @staticmethod
    def member_name(sig: str) -> str:
        s = _norm_space(sig)
        if "(" in s and (not "{" in s or s.find("(") < s.find("{")):
            head = s[:s.find("(")].strip()
        elif "{" in s:
            head = s[:s.find("{")].strip()
        else:
            head = re.sub(r"\s*=.*$", "", s).strip()
        last = head.split()[-1] if head.split() else ""
        return re.sub(r"<.*$", "", last)

    @staticmethod
    def parameter_names(sig: str) -> List[str]:
        m = re.search(r"\(([^)]*)\)", sig)
        if not m or not m.group(1).strip():
            return []
        names = []
        for part in m.group(1).split(","):
            part = re.sub(r"=.*$", "", part).strip()
            if part.split():
                names.append(part.split()[-1])
        return names

    def signature_problems(self, sig: str, class_name: str) -> List[str]:
        s = _norm_space(sig)
        if not s:
            return ["an empty signature"]
        problems = []
        if not re.match(r"^(public|internal|protected)\b", s):
            problems.append(f"'{s}' must start with 'public'.")
        if s.count("(") != s.count(")") or s.count("{") != s.count("}") or s.count("<") != s.count(">"):
            problems.append(f"'{s}' has unbalanced brackets.")
        kind = self.member_kind(s, class_name)
        if kind == "other":
            problems.append(f"'{s}' is neither a method nor a property with accessors; write a property as "
                            f"'{s} {{ get; }}'.")
        if kind in ("method", "constructor") and re.search(r"\)\s*\{|=>", s):
            problems.append(f"'{s}' contains a body; give only the signature.")
        name = self.member_name(s)
        if not _IDENT.match(name or ""):
            problems.append(f"'{s}': cannot read a valid member name.")
        return problems

    # ---- reading finished code --------------------------------------------------------------------------
    def extract_public_members(self, code: str, class_name: str) -> Tuple[str, List[str]]:
        """Read the type declaration and its public members from finished, compiled code (text reading).

        Returns (header, members), e.g. ('public class HelloLogic', ['public string GetLineText(int lineIndex)', ...]).
        Raises WorkOrderError(SIGNATURES_UNREADABLE) when the type cannot be found."""
        text = _strip_comments_and_strings(code)
        m = re.search(rf"((?:\[[^\]]*\]\s*)*)((?:(?:public|internal|static|sealed|abstract|partial|readonly)\s+)*)"
                      rf"({self._KINDS})\s+{re.escape(class_name)}\b([^{{;]*)\{{", text)
        if not m:
            raise WorkOrderError("SIGNATURES_UNREADABLE", f"the type '{class_name}' was not found in its file.")
        kind_word = _norm_space(m.group(3))
        mods = _norm_space(m.group(2))
        rest = _norm_space(m.group(4))
        header = _norm_space(f"{mods} {kind_word} {class_name} {rest}")
        body_start = m.end()
        body_end = _skip_block(text, body_start - 1) - 1
        body = text[body_start:body_end]
        is_interface = kind_word == "interface"
        is_enum = kind_word == "enum"
        if is_enum:
            names = [re.sub(r"=.*$", "", v).strip() for v in body.split(",")]
            return header, [n for n in names if n]

        members: List[str] = []
        i, n = 0, len(body)
        chunk_start = 0
        while i < n:
            c = body[i]
            if c in "{;" or (c == "=" and i + 1 < n and body[i + 1] == ">"):
                chunk = _drop_attributes(body[chunk_start:i])
                if c == "=":                                   # expression body: '=> ...;'
                    j = body.find(";", i)
                    j = n if j < 0 else j
                    self._add_member(members, chunk, None, is_interface, expression=True)
                    i = j + 1
                elif c == "{":
                    end = _skip_block(body, i)
                    block = body[i + 1:end - 1]
                    self._add_member(members, chunk, block, is_interface)
                    i = end
                    k = i
                    while k < n and body[k] in " \t\r\n":
                        k += 1
                    if k < n and body[k] == "=" and not (k + 1 < n and body[k + 1] == ">"):   # '{ get; } = 10;'
                        j = body.find(";", k)
                        i = n if j < 0 else j + 1
                    elif k < n and body[k] == ";":
                        i = k + 1
                else:                                          # ';' ends a field / abstract or interface member
                    self._add_member(members, chunk, None, is_interface, ends_with_semicolon=True)
                    i += 1
                chunk_start = i
                continue
            i += 1
        return header, members

    def _add_member(self, members: List[str], chunk: str, block: Optional[str], is_interface: bool,
                    expression: bool = False, ends_with_semicolon: bool = False) -> None:
        s = _norm_space(chunk)
        if not s:
            return
        if not is_interface and not re.match(r"^public\b", s):
            return
        if re.search(r"\b(class|struct|interface|enum|record|delegate)\b", s.split("(")[0]) and "(" not in s:
            members.append(s)                                  # a nested public type: name only
            return
        if is_interface and not s.startswith("public"):
            s = "public " + s
        has_params = "(" in s and not re.search(r"^[^(]*\b(get|set|init)\b", s)
        if has_params:
            s = _cut_after_params(s)
            members.append(_norm_space(s))
            return
        s = re.sub(r"\s*=\s*.*$", "", s) if not block else s   # field initializer
        if expression:
            members.append(f"{s} {{ get; }}")
            return
        if block is not None:
            acc = []
            flat = re.sub(r"\{[^{}]*\}", "", block)            # drop accessor bodies
            for word in ("get", "set", "init"):
                mm = re.search(rf"((?:private|protected|internal)\s+)?\b{word}\b", flat)
                if mm and not mm.group(1):
                    acc.append(f"{word};")
            members.append(f"{s} {{ {' '.join(acc)} }}" if acc else s)
            return
        members.append(s)                                      # a field or event

    # ---- standard prohibitions --------------------------------------------------------------------------
    # winforms rules (milestone 8): HOW window code is written in C#, so they live in the pack
    WINFORMS_WINDOW_RULES = (
        "Do not start the timer in the constructor: start it when the window is first shown (its Shown event).",
        "Write System.Windows.Forms.Timer in full (the short name Timer is ambiguous with System.Threading.Timer).",
        "Every Label that shows text sets AutoSize = true (with the default size longer text is cut off).",
        # 1.3.0 (milestone 9)
        "Place every control exactly at the position and size listed under CONTROLS AND POSITIONS.",
        "Do not count timer ticks to measure time: read the System.Diagnostics.Stopwatch (started on Shown), then "
        "do all that is due.",
        "On Enter in a TextBox set e.SuppressKeyPress = true and e.Handled = true (no beep).",
    )
    # window controls a work order may place (1.3.0); a field of one of these types must be listed under "controls"
    CONTROL_TYPES = ("Label", "LinkLabel", "TextBox", "MaskedTextBox", "RichTextBox", "Button", "CheckBox",
                     "RadioButton", "ComboBox", "ListBox", "ListView", "TreeView", "PictureBox", "ProgressBar",
                     "TrackBar", "NumericUpDown", "DateTimePicker", "Panel", "GroupBox", "FlowLayoutPanel",
                     "TableLayoutPanel", "DataGridView")
    _STARTS_TIMER = re.compile(r"\bstart(s|ed|ing)?\b[^.;]*\btimer\b|\btimer\w*\s*\.\s*Start\s*\(|"
                               r"\btimer\b[^.;]*\bstart(s|ed)?\b", re.IGNORECASE)
    _TIMER_START_OK = re.compile(r"\b(not|never|n't)\b[^.;]*\bstart|\b(in|from|by) the Shown\b|"
                                 r"when the window is (first )?shown|\bShown\b[^.;]*\bstart", re.IGNORECASE)

    def constructor_starts_timer(self, rule: str) -> bool:
        """True when a rule of a window's constructor starts a timer (winforms: the timer must start on Shown)."""
        return bool(self._STARTS_TIMER.search(rule)) and not self._TIMER_START_OK.search(rule)

    def standard_prohibitions(self, unit_type: str, class_name: str, used: List[str],
                              app_kind: str = "", role: str = "") -> List[str]:
        out = []
        if unit_type == "ENTRY_POINT":
            out.append(f"No Main method anywhere except in {class_name}; exactly one Main here.")
        else:
            out.append("No Main method and no top-level statements.")
        out += ["No Console.ReadLine or Console.ReadKey (the program never reads from the console).",
                "No public members other than those listed under PUBLIC MEMBERS.",
                "Do not change the namespace, the type name or the file name."]
        for u in used:
            out.append(f"Do not write or redefine {u}: it already exists; call it exactly as listed under "
                       "EXISTING TYPES YOU MAY USE.")
        if (app_kind or "").lower() == "winforms" and (role or "").lower() == "window":
            out += list(self.WINFORMS_WINDOW_RULES)
        return out

    # ---- tests ------------------------------------------------------------------------------------------
    def make_test_file(self, class_name: str, namespace: str, test_cases: List[Dict[str, Any]]) -> str:
        import test_generator as TG
        return TG.generate_test_file(class_name, namespace, test_cases)

    def test_case_format(self) -> str:
        import test_generator as TG
        doc = TG.__doc__ or ""
        start = doc.find("TEST CASE FORMAT")
        end = doc.find("Command line")
        return doc[start:end].strip() if start >= 0 and end > start else "(see test_generator.py)"

    def unit_word(self, unit_type: str) -> str:
        return "class" if unit_type in ("CLASS", "ENTRY_POINT") else unit_type.lower()

    # ---- the model's complete instructions (1.3.0; until R1.2.1-m8 these lived on Pinky) ------------------------
    # Rule 1 is also the contract with Pinky's machinery: Pinky takes the code from the FIRST fenced block.
    def model_system_text(self, unit_type: str, ui_framework: str = "") -> str:
        rules = [
            "You are pinky-coder, a careful C# programmer. You write exactly ONE C# source file, for the type the user describes.",
            "",
            "RULES",
            "1. Reply with exactly one fenced code block (```csharp ... ```) containing the complete file, and nothing else. No explanations before or after.",
            "2. Target .NET 8 and C# 12. Implicit usings are enabled; add an explicit 'using' for anything else you need.",
            "3. Use exactly the namespace, type name and member signatures given. Do not rename members and do not add public members that were not asked for.",
            "4. Never redefine a type that already exists in the project; the existing types are listed in the request.",
            "5. Write complete, working code. No TODO comments, no placeholders, no 'implement here'.",
        ]
        if (unit_type or "").upper() == "ENTRY_POINT":
            rules.append("6. This file is the program's entry point. It must contain exactly one static Main method, and the program must exit normally when it finishes.")
        else:
            rules.append("6. This file belongs to a library. Do NOT write a Main method, top-level statements, or Console.ReadLine / Console.ReadKey calls.")
        if (ui_framework or "").lower() == "winforms":
            rules.append("7. This file is part of a Windows Forms program (.NET 8, System.Windows.Forms and System.Drawing "
                         "are available). Write System.Windows.Forms.Timer in full: the short name Timer is ambiguous.")
        rules.append(f"{len([r for r in rules if r[:1].isdigit()]) + 1}. Carry out EVERY instruction of the SPECIFICATION "
                     "exactly and completely, including every position, size and text it gives. Leave nothing out and "
                     "add nothing it does not ask for: an instruction that is not carried out makes the attempt fail.")
        return "\n".join(rules)

    def model_user_text(self, req: Dict[str, Any]) -> str:
        def f(key: str) -> str:
            return str(req.get(key) or "")
        ns = f("namespace").strip() or "(global namespace)"
        parts = [
            "## TYPE TO WRITE",
            f"Unit type: {f('unit_type').strip().upper()}",
            f"Name: {f('class_name').strip()}",
            f"Namespace: {ns}",
            f"File: {f('filename').strip()}",
            "",
            "## SPECIFICATION",
            f("prompt").strip(),
        ]
        if f("dependency_signatures").strip():
            parts += ["", "## EXISTING TYPES YOU MAY USE (do not redefine them)", f("dependency_signatures").strip()]
        if f("previous_code").strip():
            parts += ["", "## YOUR PREVIOUS ATTEMPT (it failed)", "```csharp", f("previous_code").strip("\n"), "```"]
        if f("last_error").strip():
            parts += ["", "## ERROR FROM THAT ATTEMPT", f("last_error").strip()]
        if f("guidance").strip():
            parts += ["", "## ADVICE FROM A SENIOR REVIEWER (follow it)", f("guidance").strip()]
        if f("previous_code").strip():
            parts += ["", "Now write the complete corrected file."]
        else:
            parts += ["", "Now write the complete file."]
        return "\n".join(parts)
