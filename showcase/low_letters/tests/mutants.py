from tool import *; from concurrent.futures import ThreadPoolExecutor
M=[("SafePlace","<= w &&","< w &&"),("SafePlace","Math.Min(tick, way.Length / 2 - 1)","tick % (way.Length / 2)"),("SafePlace","x < w / 2 ||",""),("StepOptions","l.Add(goal)","l.Add(p)"),("StepOptions","p, p - 10","p - 10"),("WayFinder","free &= safe","free |= safe"),("WayFinder","? 0 : 1","? 0 : 0"),("WayFinder","ticks = Need(startX, startY, goalX, goalY)","ticks = 3 + Need(startX, startY, goalX, goalY)"),("WayPlanner","ways.ToArray(), w, h));","new int[0][], w, h));"),("Phase2Run","tick++;","tick += 2;"),("Phase2Run","Math.Min(tick, ways[i].Length / 2 - 1)","tick % (ways[i].Length / 2)")]
def one(i):
    n,a,b=M[i]; s=(B/"ref"/f"{n}.cs").read_text(encoding="utf-8")
    assert a in s,(n,a); ok,t=check(n,{n:s.replace(a,b,1)},f"m{i}"); return ("MISSED " if ok else "caught ")+f"{n}: {b[:45]!r} | "+(t.splitlines()+["",""])[1][:130]
with ThreadPoolExecutor(3) as ex:
    for r in ex.map(one,[i for i in range(len(M)) if not sys.argv[1:] or i in map(int,sys.argv[1:])]): print(r)
