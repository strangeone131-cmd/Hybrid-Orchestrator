"""warm_test_packages.py - one-off helper on Pinky: downloads the xUnit test packages into the NuGet cache.

VERSION R1.0.0-m3
Run once (as ai-admin, in the Pinky worker folder):   python3 warm_test_packages.py
It uses the worker's own settings and project templates, so the cache gets exactly what a test run needs.
It does NOT touch the worker, the service or any of your files; it makes one throw-away folder under
staging/attempts (named warmup__..., removed automatically later) and prints what ended up in the cache.
After this, the first real test run does not have to wait for downloads.
"""
import sys
import time
import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import pinky_settings as S
import pinky_engine as E

req = {"target_framework": S.TARGET_FRAMEWORK, "unit_type": "CLASS", "packages": []}
stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S_%f")
folder = S.ATTEMPTS_ROOT / f"warmup__{stamp}"
(folder / S.TEST_PROJECT_FOLDER).mkdir(parents=True)
(folder / "AttemptBuild.csproj").write_text(E.make_csproj(req), encoding="utf-8", newline="\n")
(folder / "Placeholder.cs").write_text("namespace Warm; public class Placeholder { }\n", encoding="utf-8", newline="\n")
(folder / S.TEST_PROJECT_FOLDER / "AttemptTests.csproj").write_text(E.make_test_csproj(req), encoding="utf-8", newline="\n")
print(f"Downloading test packages into {S.NUGET_PACKAGES_DIR} (can take a minute or two)...")
t0 = time.time()
try:
    code, out = E.run_command([S.DOTNET_COMMAND, "restore", "AttemptTests.csproj", "--nologo"],
                              folder / S.TEST_PROJECT_FOLDER, 600.0, "BUILD_TIMEOUT", "The restore")
except E.EngineError as e:
    print(f"STOPPED: {e.kind}: {e.message}")
    sys.exit(1)
print(out.strip()[-1500:])
print(f"\nrestore exit code {code}, {time.time() - t0:.0f} s")
print("\nPackages now in the cache:")
for p in sorted(S.NUGET_PACKAGES_DIR.iterdir()) if S.NUGET_PACKAGES_DIR.is_dir() else []:
    print("  ", p.name)
sys.exit(0 if code == 0 else 1)
