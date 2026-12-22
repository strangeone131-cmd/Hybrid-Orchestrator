import sys; from tool import *
n,arg,work=sys.argv[1:4]; f={p.stem:p.read_text(encoding="utf-8") for p in (B.parent/"program").glob("*.cs")}; assert len(f)==17
ok,t=check(n,f,work,arg if arg!="-" else None); print("OK" if ok else "NOT OK",t)
