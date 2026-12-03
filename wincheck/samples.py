r"""wincheck/samples.py - part of the Windows check (windows_verify.py): the known programs the two preflights build and run.

VERSION 1.0.1  (internal names harness -> orchestrator, CR 49; 1.0.0 2026-11-28: split out of windows_verify.py 1.3.1 word for word; no behaviour change)

CHANGELOG
---------
1.0.1  2026-12-03  CR 49 (rename harness -> orchestrator, internal names):
                   the three preflight windows are titled "Orchestrator preflight ..." (was "Harness preflight"). Only the
                   title bar text; the layout check does not look at it.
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
# preflight (command line)
# ======================================================================================

GOOD_GREETER = """namespace HelloApp;

public class Greeter
{
    public string Greet(string? name)
    {
        if (string.IsNullOrWhiteSpace(name)) return "Hello, stranger!";
        return "Hello, " + name.Trim() + "!";
    }
}
"""

BAD_GREETER = """namespace HelloApp;

public class Greeter
{
    public string Greet(string? name) => "Hello, " + name + "!";
}
"""

TINY_PROGRAM = """namespace HelloApp;

public class Program
{
    public static void Main(string[] args)
    {
        var g = new Greeter();
        for (int i = 0; i < 3; i++) System.Console.WriteLine(g.Greet("preflight"));
    }
}
"""


# ---- window preflight (1.1.0): a hand-written window program, the same shape as the hello_window plan ----------
WIN_LOGIC = """namespace PreflightWin;

public class LineLogic
{
    public int TargetLineCount { get; } = 10;
    public string GetLineText(int lineIndex) => "Hello world";
    public string GetLineLogText(int lineNumber) => "LINE " + lineNumber + " shown";
    public bool IsFinished(int linesShown) => linesShown >= TargetLineCount;
}
"""

WIN_WINDOW = """namespace PreflightWin;

public class LineWindow : System.Windows.Forms.Form
{
    private readonly LineLogic _logic;
    private readonly System.Windows.Forms.Timer _timer = new System.Windows.Forms.Timer();
    private int _linesShown;

    public LineWindow(LineLogic logic)
    {
        _logic = logic;
        Text = "Orchestrator preflight (closes by itself)";
        Width = 400;
        Height = 560;
        _timer.Interval = INTERVAL_MS;
        Shown += (s, e) =>
        {
            System.Console.WriteLine("WINDOW OPENED");
            ShowNextLine();
            _timer.Start();
        };
        _timer.Tick += (s, e) =>
        {
            if (_logic.IsFinished(_linesShown))
            {
                _timer.Stop();
                System.Console.WriteLine("WINDOW CLOSED");
                Close();
                return;
            }
            ShowNextLine();
        };
    }

    private void ShowNextLine()
    {
        var label = new System.Windows.Forms.Label
        {
            Text = _logic.GetLineText(_linesShown),
            Left = 10,
            Top = 10 + 40 * _linesShown,
            AutoSize = true,
        };
        Controls.Add(label);
        _linesShown++;
        System.Console.WriteLine(_logic.GetLineLogText(_linesShown));
    }
}
"""

WIN_PROGRAM = """namespace PreflightWin;

public class Program
{
    [STAThread]
    public static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new LineWindow(new LineLogic()));
    }
}
"""

# (1.3.0) a deliberately BADLY laid-out window: the screen check must find all three kinds of fault
WIN_BAD_LAYOUT = """namespace PreflightWin;

public class BadWindow : System.Windows.Forms.Form
{
    private readonly System.Windows.Forms.Timer _timer = new System.Windows.Forms.Timer();
    private readonly System.Windows.Forms.Label longLabel = new System.Windows.Forms.Label();
    private readonly System.Windows.Forms.Label coverLabel = new System.Windows.Forms.Label();
    private readonly System.Windows.Forms.Label edgeLabel = new System.Windows.Forms.Label();

    public BadWindow()
    {
        Text = "Orchestrator preflight: BAD layout on purpose (closes by itself)";
        ClientSize = new System.Drawing.Size(400, 200);
        longLabel.Text = "This text is far too long for a label of the default size";
        longLabel.Location = new System.Drawing.Point(10, 10);
        coverLabel.Text = "";
        coverLabel.Location = new System.Drawing.Point(0, 0);
        edgeLabel.Text = "Edge";
        edgeLabel.AutoSize = true;
        edgeLabel.Location = new System.Drawing.Point(380, 100);
        Controls.Add(longLabel);
        Controls.Add(coverLabel);
        Controls.Add(edgeLabel);
        _timer.Interval = 1000;
        Shown += (s, e) => { System.Console.WriteLine("WINDOW OPENED"); _timer.Start(); };
        _timer.Tick += (s, e) => { _timer.Stop(); System.Console.WriteLine("WINDOW CLOSED"); Close(); };
    }
}
"""

WIN_BAD_PROGRAM = """namespace PreflightWin;

public class Program
{
    [STAThread]
    public static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new BadWindow());
    }
}
"""

# (1.3.0) a window that CRASHES: the error report must end the program and name the window class
WIN_CRASH = """namespace PreflightWin;

public class CrashWindow : System.Windows.Forms.Form
{
    private readonly System.Windows.Forms.Timer _timer = new System.Windows.Forms.Timer();

    public CrashWindow()
    {
        Text = "Orchestrator preflight: crashes on purpose";
        _timer.Interval = 500;
        Shown += (s, e) => { System.Console.WriteLine("WINDOW OPENED"); _timer.Start(); };
        _timer.Tick += OnTick;
    }

    private void OnTick(object? sender, System.EventArgs e)
    {
        _timer.Stop();
        throw new System.InvalidOperationException("preflight crash on purpose");
    }
}
"""

WIN_CRASH_PROGRAM = WIN_BAD_PROGRAM.replace("new BadWindow()", "new CrashWindow()")

WIN_EXPECTED_LINES = ["WINDOW OPENED"] + [f"LINE {n} shown" for n in range(1, 11)] + ["WINDOW CLOSED"]
WIN_EXPECTED_TIMES = ["0 s"] + [f"{n - 1} s" for n in range(1, 11)] + ["10 s"]
