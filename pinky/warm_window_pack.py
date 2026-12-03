"""warm_window_pack.py - one-off helper on Pinky: downloads what a WINDOW program needs to build on Linux.

VERSION R1.0.1-m8
Run once (as ai-admin, in the Pinky worker folder):   venv/bin/python3 warm_window_pack.py
A Windows Forms program targets net8.0-windows. Linux can BUILD it (EnableWindowsTargeting) but needs the
Windows Desktop targeting pack (Microsoft.WindowsDesktop.App.Ref) from NuGet first. This helper builds one tiny
window class and one tiny window program with the worker's OWN project templates, so the cache gets exactly what
an attempt needs and the first real attempt does not wait for downloads.
It does NOT touch the worker, the service or any of your files; it makes throw-away folders under
staging/attempts (named warmwin__..., removed automatically later by the worker's clean-up).
Expected end: "BOTH BUILDS PASSED" and microsoft.windowsdesktop.app.ref listed in the cache.

CHANGELOG
---------
R1.0.1-m8  2026-11-26  builds with the window SDK (pinky_engine.dotnet_for: Microsoft's SDK in dotnet_ms), not the
                       system dotnet, which cannot build Windows Forms.
R1.0.0-m8  2026-11-26  new.
"""
import sys
import time
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinky_settings as S
import pinky_engine as E

WINDOW = """namespace WarmWin;

public class WarmWindow : System.Windows.Forms.Form
{
    private readonly System.Windows.Forms.Timer _timer = new System.Windows.Forms.Timer();

    public WarmWindow()
    {
        Text = "warm";
        _timer.Interval = 1000;
        Shown += (s, e) => _timer.Start();
        _timer.Tick += (s, e) => { _timer.Stop(); Close(); };
    }
}
"""

PROGRAM = """namespace WarmWin;

public class Program
{
    [STAThread]
    public static void Main()
    {
        ApplicationConfiguration.Initialize();
        Application.Run(new WarmWindow());
    }
}
"""


def build(label: str, unit_type: str, files) -> bool:
    req = {"target_framework": S.TARGET_FRAMEWORK, "unit_type": unit_type, "packages": [], "ui_framework": "winforms",
           "namespace": "WarmWin"}
    stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    folder = S.ATTEMPTS_ROOT / f"warmwin_{label}__{stamp}"
    folder.mkdir(parents=True)
    (folder / "AttemptBuild.csproj").write_text(E.make_csproj(req), encoding="utf-8", newline="\n")
    for name, code in files:
        (folder / name).write_text(code, encoding="utf-8", newline="\n")
    print(f"\n--- {label}: building as {E.framework_for(req)} with {E.dotnet_for(req)} (first time: downloads, can take a few minutes) ...")
    t0 = time.time()
    try:
        code, out = E.run_command([E.dotnet_for(req), "build", "AttemptBuild.csproj", "--nologo", "-v", "minimal"],
                                  folder, 600.0, "BUILD_TIMEOUT", "The build")
    except E.EngineError as e:
        print(f"STOPPED: {e.kind}: {e.message}")
        return False
    print(out.strip()[-1500:])
    print(f"{label}: exit code {code}, {time.time() - t0:.0f} s")
    return code == 0


ok = build("window", "CLASS", [("WarmWindow.cs", WINDOW)])
ok = build("program", "ENTRY_POINT", [("WarmWindow.cs", WINDOW), ("Program.cs", PROGRAM)]) and ok
print("\nTargeting packs now in the cache:")
for p in sorted(S.NUGET_PACKAGES_DIR.iterdir()) if S.NUGET_PACKAGES_DIR.is_dir() else []:
    if "windowsdesktop" in p.name.lower() or "ref" in p.name.lower():
        print("  ", p.name, sorted(x.name for x in p.iterdir()) if p.is_dir() else "")
print("\nBOTH BUILDS PASSED" if ok else "\nA BUILD FAILED (see the output above)")
sys.exit(0 if ok else 1)
