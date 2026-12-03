r"""wincheck/screen_check.py - part of the Windows check (windows_verify.py): the screen check (milestone 9): the conductor's own probe (C#), reading its file, the layout rules.

VERSION 1.0.1  (internal names harness -> orchestrator, CR 49; 1.0.0 2026-11-28: split out of windows_verify.py 1.3.1 word for word; no behaviour change)

CHANGELOG
---------
1.0.1  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the probe file is now OrchestratorLayoutProbe.cs (namespace OrchestratorProbe) and is switched on by
                   the environment variable ORCHESTRATOR_LAYOUT_FILE (were HarnessLayoutProbe.cs, HarnessProbe and
                   HARNESS_LAYOUT_FILE).
                   No change in what the program does.
1.0.0  2026-11-28  split out (see the VERSION line).
"""

import os
import re
import sys
import time
import shutil
import signal
import datetime
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from xml.sax.saxutils import escape as _xml_escape

import conductor_config as cfg

# ======================================================================================
# the screen check (1.3.0, milestone 9): the conductor's own probe in the window program's check build
# ======================================================================================
PROBE_FILENAME = "OrchestratorLayoutProbe.cs"  # reserved name: never a project file
LAYOUT_FILE = "layout_snapshots.txt"           # written by the probe inside the verify folder
LAYOUT_ENV = "ORCHESTRATOR_LAYOUT_FILE"
LAYOUT_MAX_PROBLEMS = 12                       # problems listed in the feedback (all are kept in the record)
TEXT_CONTROL_TYPES = ("Label", "LinkLabel")    # controls whose text room is checked (others: position only)

PROBE_SOURCE = r'''// OrchestratorLayoutProbe.cs - written by the CONDUCTOR's Windows check (windows_verify.py 1.3.0, milestone 9).
// It is NOT part of the project and is never sent to Pinky. It is added only to the Windows check build of a
// window program, and it does nothing unless the check run sets the environment variable ORCHESTRATOR_LAYOUT_FILE.
// When it is set: every line the program writes to the console is passed on unchanged, and right after each line
// (and once more when a window closes) every control of every open window is written to that file: name, type,
// position, size, visible, the room its text needs, and its text. The conductor checks the file afterwards.
// Also: an error inside the window ends the program with its error report (instead of a dialog box that waits).
#nullable disable
using System;
using System.Collections.Generic;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using System.Text;
using System.Windows.Forms;

namespace OrchestratorProbe
{
    internal static class LayoutProbe
    {
        private static string _file;
        private static int _count;
        private static readonly HashSet<Form> _watched = new HashSet<Form>();

        [ModuleInitializer]
        internal static void Start()
        {
            _file = Environment.GetEnvironmentVariable("ORCHESTRATOR_LAYOUT_FILE");
            if (string.IsNullOrEmpty(_file)) { _file = null; return; }
            try
            {
                File.WriteAllText(_file, "PROBE\t1\n");
                Application.SetUnhandledExceptionMode(UnhandledExceptionMode.ThrowException);
                Console.SetOut(new LineWatcher(Console.Out));
            }
            catch (Exception e)
            {
                Note("PROBE_ERROR\t" + Clean(e.GetType().Name + ": " + e.Message));
            }
        }

        private static void Note(string text)
        {
            try { if (_file != null) File.AppendAllText(_file, text + "\n"); } catch { }
        }

        internal static void AfterLine(string line)
        {
            Snapshot(Clean(line));
        }

        private static void Snapshot(string label)
        {
            if (_file == null) return;
            try
            {
                var sb = new StringBuilder();
                _count++;
                sb.Append("SNAPSHOT\t").Append(_count).Append('\t').Append(label).Append('\n');
                var forms = new List<Form>();
                foreach (Form f in Application.OpenForms) forms.Add(f);
                foreach (Form f in forms)
                {
                    if (f.InvokeRequired) { sb.Append("SKIPPED\tthe line was written outside the window's thread\n"); continue; }
                    if (_watched.Add(f)) f.FormClosing += (s, e) => Snapshot("(window closing)");
                    sb.Append("FORM\t").Append(f.GetType().Name).Append('\t').Append(f.ClientSize.Width)
                      .Append('\t').Append(f.ClientSize.Height).Append('\n');
                    var names = FieldNames(f);
                    int unnamed = 0;
                    Walk(f, "(window)", names, sb, ref unnamed);
                }
                File.AppendAllText(_file, sb.ToString());
            }
            catch (Exception e)
            {
                Note("PROBE_ERROR\t" + Clean(e.GetType().Name + ": " + e.Message));
            }
        }

        private static Dictionary<Control, string> FieldNames(Form f)
        {
            var d = new Dictionary<Control, string>();
            for (Type t = f.GetType(); t != null && t != typeof(Form); t = t.BaseType)
            {
                foreach (FieldInfo fi in t.GetFields(BindingFlags.Instance | BindingFlags.Public | BindingFlags.NonPublic
                                                    | BindingFlags.DeclaredOnly))
                {
                    if (!typeof(Control).IsAssignableFrom(fi.FieldType)) continue;
                    if (fi.GetValue(f) is Control c && !d.ContainsKey(c)) d[c] = fi.Name;
                }
            }
            return d;
        }

        private static void Walk(Control parent, string parentName, Dictionary<Control, string> names,
                                 StringBuilder sb, ref int unnamed)
        {
            foreach (Control c in parent.Controls)
            {
                string name;
                if (!names.TryGetValue(c, out name))
                    name = !string.IsNullOrEmpty(c.Name) ? c.Name : "(" + c.GetType().Name + " #" + (++unnamed) + ")";
                int needW = 0, needH = 0;
                if (c is Label && !string.IsNullOrEmpty(c.Text))
                {
                    // the room the text needs when it may wrap at the label's own width
                    int inner = Math.Max(1, c.ClientSize.Width - c.Padding.Horizontal);
                    Size need = TextRenderer.MeasureText(c.Text, c.Font, new Size(inner, int.MaxValue),
                                                         TextFormatFlags.WordBreak);
                    needW = need.Width + c.Padding.Horizontal;
                    needH = need.Height + c.Padding.Vertical;
                }
                sb.Append("CONTROL\t").Append(name).Append('\t').Append(c.GetType().Name).Append('\t').Append(parentName)
                  .Append('\t').Append(c.Left).Append('\t').Append(c.Top).Append('\t').Append(c.Width)
                  .Append('\t').Append(c.Height).Append('\t').Append(c.Visible ? 1 : 0)
                  .Append('\t').Append(needW).Append('\t').Append(needH)
                  .Append('\t').Append(c.ClientSize.Width).Append('\t').Append(c.ClientSize.Height)
                  .Append('\t').Append(Clean(c.Text)).Append('\n');
                if (c.HasChildren) Walk(c, name, names, sb, ref unnamed);
            }
        }

        internal static string Clean(string text)
        {
            if (text == null) return "";
            return text.Replace("\r\n", "\\n").Replace("\n", "\\n").Replace("\r", "\\n").Replace("\t", " ");
        }
    }

    internal sealed class LineWatcher : TextWriter
    {
        private readonly TextWriter _inner;
        private readonly StringBuilder _line = new StringBuilder();

        public LineWatcher(TextWriter inner) { _inner = inner; }

        public override Encoding Encoding => _inner.Encoding;

        public override void Write(char value)
        {
            _inner.Write(value);
            if (value == '\n')
            {
                _inner.Flush();
                string text = _line.ToString().TrimEnd('\r');
                _line.Clear();
                LayoutProbe.AfterLine(text);
            }
            else
            {
                _line.Append(value);
            }
        }

        public override void Flush() { _inner.Flush(); }
    }
}
'''


def parse_layout_file(text: str) -> Dict[str, Any]:
    """Read the probe's file. Returns {"started": bool, "errors": [...], "skipped": n,
    "snapshots": [{"n", "after", "forms": [{"form", "w", "h", "controls": [...]}]}]}."""
    out: Dict[str, Any] = {"started": False, "errors": [], "skipped": 0, "snapshots": []}
    snap: Optional[Dict[str, Any]] = None
    form: Optional[Dict[str, Any]] = None
    for raw in (text or "").splitlines():
        parts = raw.split("\t")
        tag = parts[0]
        try:
            if tag == "PROBE":
                out["started"] = True
            elif tag == "PROBE_ERROR":
                out["errors"].append("\t".join(parts[1:]))
            elif tag == "SNAPSHOT":
                snap = {"n": int(parts[1]), "after": parts[2] if len(parts) > 2 else "", "forms": []}
                out["snapshots"].append(snap)
                form = None
            elif tag == "SKIPPED":
                out["skipped"] += 1
            elif tag == "FORM" and snap is not None:
                form = {"form": parts[1], "w": int(parts[2]), "h": int(parts[3]), "controls": []}
                snap["forms"].append(form)
            elif tag == "CONTROL" and form is not None:
                form["controls"].append({
                    "name": parts[1], "type": parts[2], "parent": parts[3],
                    "x": int(parts[4]), "y": int(parts[5]), "w": int(parts[6]), "h": int(parts[7]),
                    "visible": parts[8] == "1", "need_w": int(parts[9]), "need_h": int(parts[10]),
                    "client_w": int(parts[11]), "client_h": int(parts[12]),
                    "text": parts[13] if len(parts) > 13 else ""})
        except (IndexError, ValueError):
            out["errors"].append(f"unreadable line in the probe file: {raw[:120]}")
    return out


def _where(c: Dict[str, Any]) -> str:
    return f"{c['name']} ({c['type']}) at {c['x']},{c['y']} size {c['w']}x{c['h']}"


def _short(text: str, n: int = 40) -> str:
    text = text.replace("\\n", " / ")
    return text if len(text) <= n else text[:n - 3] + "..."


def check_layout(parsed: Dict[str, Any]) -> List[Dict[str, Any]]:
    """The layout rules, checked on every snapshot. Returns one entry per distinct problem (first time seen):
    {"key", "kind", "form", "after", "text"}. kinds: TEXT_CUT_OFF, OVERLAP, OUTSIDE."""
    found: List[Dict[str, Any]] = []
    seen = set()

    def add(key, kind, form, after, text):
        if key in seen:
            return
        seen.add(key)
        found.append({"key": key, "kind": kind, "form": form, "after": after, "text": text})

    for snap in parsed.get("snapshots", []):
        for f in snap["forms"]:
            vis = [c for c in f["controls"] if c["visible"]]
            sizes = {"(window)": (f["w"], f["h"])}
            for c in f["controls"]:
                sizes.setdefault(c["name"], (c["client_w"], c["client_h"]))
            for c in vis:
                pw, ph = sizes.get(c["parent"], (f["w"], f["h"]))
                if c["x"] < 0 or c["y"] < 0 or c["x"] + c["w"] > pw + 1 or c["y"] + c["h"] > ph + 1:
                    add(("OUTSIDE", f["form"], c["name"]), "OUTSIDE", f["form"], snap["after"],
                        f"{_where(c)} does not fit inside "
                        + ("the window" if c["parent"] == "(window)" else c["parent"]) + f" ({pw}x{ph}).")
                if c["type"] in TEXT_CONTROL_TYPES and c["text"] and (c["need_w"] > c["w"] + 1 or c["need_h"] > c["h"] + 1):
                    add(("TEXT_CUT_OFF", f["form"], c["name"]), "TEXT_CUT_OFF", f["form"], snap["after"],
                        f"{_where(c)}: its text \"{_short(c['text'])}\" needs {c['need_w']}x{c['need_h']} px, "
                        f"so part of it is cut off (give it AutoSize = true or a size that fits).")
            for i, a in enumerate(vis):
                for b in vis[i + 1:]:
                    if a["parent"] != b["parent"]:
                        continue
                    ix = min(a["x"] + a["w"], b["x"] + b["w"]) - max(a["x"], b["x"])
                    iy = min(a["y"] + a["h"], b["y"] + b["h"]) - max(a["y"], b["y"])
                    if ix > 0 and iy > 0:
                        pair = tuple(sorted((a["name"], b["name"])))
                        add(("OVERLAP", f["form"]) + pair, "OVERLAP", f["form"], snap["after"],
                            f"{_where(a)} overlaps {_where(b)}.")
    return found


def layout_feedback(problems: List[Dict[str, Any]], max_items: int = LAYOUT_MAX_PROBLEMS) -> str:
    lines = [f"The window's LAYOUT is wrong ({len(problems)} problem(s)), measured on the real window while the "
             "program ran. Every control must have its own place, fit inside the window, and show its whole text."]
    for p in problems[:max_items]:
        lines.append(f"  - after the console line '{_short(p['after'], 50)}': {p['text']}")
    if len(problems) > max_items:
        lines.append(f"  ... {len(problems) - max_items} more problem(s) not shown.")
    return "\n".join(lines)
