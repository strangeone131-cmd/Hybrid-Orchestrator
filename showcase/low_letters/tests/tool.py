import subprocess, shutil, re, sys, tempfile
from pathlib import Path
B=Path(__file__).resolve().parent
BAD=re.compile(r"System\.(IO|Net|Reflection|Runtime)|\bFile\.|\bProcess\b|\bDirectory\.|\bRegistry|DllImport|\bunsafe\b|\bEnvironment\.(?!TickCount)|\bdynamic\b|Assembly\b|HttpClient|SendKeys|Clipboard")
def check(name, files, work, shots=None):
    """files: {class: code} laid over the reference. -> (ok, text)"""
    for n,c in files.items():
        if BAD.search(c): return False, f"{n}.cs uses something not allowed here: {BAD.search(c).group(0)}"
    d=Path(tempfile.gettempdir())/"low_letters_check"/work
    if d.exists(): shutil.rmtree(d)
    shutil.copytree(B/"ref", d/"src"); (d/"check").mkdir()
    for f in ("check.csproj","Runner.cs"): shutil.copy(B/"check"/f, d/"check"/f)
    for n,c in files.items(): (d/"src"/f"{n}.cs").write_text(c,encoding="utf-8")
    p=subprocess.run(["dotnet","build","-v","q","--nologo","-p:Src=../src"],cwd=d/"check",capture_output=True,text=True,encoding="utf-8",timeout=180)
    if p.returncode:
        e=sorted({re.sub(r"^.*[\\/](\w+\.cs)",r"\1",re.sub(r"\s*\[[^\[]*csproj\]","",l)) for l in p.stdout.splitlines() if ": error" in l})
        return False, "the build failed:\n"+"\n".join(e[:8])
    try: q=subprocess.run([str(d/"check/bin/Debug/net8.0-windows/check.exe"),name]+([str(shots)] if shots else []),capture_output=True,text=True,encoding="utf-8",errors="replace",timeout=120)
    except subprocess.TimeoutExpired: return False,"the check ran out of time (120 s)"
    return q.returncode==0, (q.stdout+q.stderr[-800:]).strip()
