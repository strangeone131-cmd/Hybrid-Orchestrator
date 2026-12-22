import sys, json, re, time, threading; from pathlib import Path; from concurrent.futures import ThreadPoolExecutor
sys.dont_write_bytecode=True; sys.path.insert(0,r"<project folder>\code")
import branch_trial as BT, stepwise_branch_trial as SW
from packs.csharp import CSharpPack; from tool import *; from spec import *
seed=int(sys.argv[1]); only=sys.argv[2].split(",") if len(sys.argv)>2 else list(SPEC); PACK=CSharpPack(); OUT=B/"runs"/f"seed{seed}"; OUT.mkdir(parents=True,exist_ok=True)
ch=Path(r"<project folder>\data\level_tests\results\chain_2026-12-21_225041"); jobs={}
def walk(o):
    if isinstance(o,dict):
        if "name" in o and "job" in o: jobs[o["name"]]=o["job"]
        for v in o.values(): walk(v)
    elif isinstance(o,list):
        for v in o: walk(v)
for f in (ch/"level2.json", ch/"nodes"/"node_C4_Phase2Mover.json"): walk(json.loads(f.read_text(encoding="utf-8")))
jobs["Program"]=NO_LEAF_JOB
DR=METHOD; jobs.update(NEW_JOBS)
assert set(SPEC)<=set(jobs), set(SPEC)-set(jobs)
test=BT.load_test("chapter_to_branches_low_letters_stepwise_v4")
prof,_=BT._CH.pick_profile("qwen4-llama-32k",["think=true","think_budget=4096","temperature=0.1"]); client=BT._CH.make_client(prof,OUT/"prompts.jsonl",say=lambda *a:None); lock=threading.Lock()
STR={"type":"string"}; FORM={"type":"object","additionalProperties":False,"required":["rules","edge_cases"],"title":"work_order","properties":{"rules":{"type":"array","minItems":1,"items":STR},"edge_cases":{"type":"array","items":STR}}}
SYS="You write work orders for a C# programmer who sees ONLY your work order: not the design document, not the rule numbers. Every value, place, formula and count he needs must stand in your rules in full. Reply in the asked JSON form."
def llm(system,prompt,why,form=None):
    with lock:
        client.options["seed"]=seed; r=client.generate(system,prompt,purpose=why,json_mode=bool(form),form=form); return r.get("text") or "", r.get("seconds")
def deps(n): return "\n\n".join(f"public class {d}\n"+"\n".join("    "+s for s in SPEC[d][2])+f"\n    // {SPEC[d][3]}" for d in SPEC[n][4])
def piece(n):
    chap,_,sig,meaning,uses,mine=SPEC[n]; r={"name":n,"steps":[],"by":None}; t0=time.time()
    contract=f"CLASS {n} (namespace LowLetters)\nPUBLIC MEMBERS, exactly these:\n"+"\n".join("- "+s for s in sig)+f"\nWHAT THEY MEAN: {meaning}"
    def code_round(tag,rules):
        prev=err=""
        for k in (1,2,3):
            req=dict(unit_type="ENTRY_POINT" if n=="Program" else "CLASS",class_name=n,namespace="LowLetters",filename=n+".cs",prompt=contract+"\n\nRULES\n"+"\n".join("- "+x for x in rules),dependency_signatures=deps(n),previous_code=prev,last_error=err)
            sysm=PACK.model_system_text(req["unit_type"],"winforms")
            try: txt,s=llm(sysm,PACK.model_user_text(req),f"code {n} {tag} {k}")
            except Exception as e: r["steps"].append({"step":f"code {tag} {k}","ok":False,"why":f"no usable reply: {e}"[:400]}); continue
            m=re.search(r"```(?:csharp|cs)?\s*\n(.*?)```",txt,re.S); code=m.group(1) if m else txt
            ok,why=check(n,{n:code},f"s{seed}_{n}"); r["steps"].append({"step":f"code {tag} {k}","ok":ok,"seconds":s,"why":why,"code":code})
            if ok: r["by"]=tag; r["code"]=code; return True
            prev,err=code,why
        return False
    try:
        p="THE DESIGN DOCUMENT (the Shared section and one chapter)\n"+BT.chapter_text(test,chap)+(f"\n\nTHE METHOD CHOSEN FOR C4 (N1 to N4)\n{DR}" if chap=="C4" else "")+f"\n\nTHE LEAF {n}\n{jobs[n]}\n\n{contract}"+(f"\n\nCLASSES IT USES\n{deps(n)}" if uses else "")+"\n\nWrite the work order for this ONE class: 'rules' (how each member works out its result, exact and complete, also what is remembered between calls) and 'edge_cases' (an input and its exact result, as one sentence each)."
        txt,s=llm(SYS,p,f"order {n}",FORM); o=json.loads(txt); r["order"]=o; r["steps"].append({"step":"order","ok":True,"seconds":s})
        done=code_round("qwen order",o["rules"]+["Edge case: "+e for e in o["edge_cases"]])
    except Exception as e: r["steps"].append({"step":"order","ok":False,"why":str(e)[:400]}); done=False
    if not done and not code_round("claude order",mine): r["by"]="claude code"; r["code"]=(B/"ref"/f"{n}.cs").read_text(encoding="utf-8")
    r["seconds"]=round(time.time()-t0); (OUT/f"{n}.json").write_text(json.dumps(r,indent=1,ensure_ascii=False),encoding="utf-8")
    print(f"== {n}: {r['by']}; "+", ".join(f"{x['step']} {'ok' if x['ok'] else 'FAIL'}" for x in r["steps"]),flush=True)
    for x in r["steps"]:
        if not x["ok"]: print("     ",x["step"],"|",x["why"][:330].replace("\n"," / "),flush=True)
    return r
with ThreadPoolExecutor(3) as ex: res=list(ex.map(piece,only))
from collections import Counter; print("TOTAL",Counter(r["by"] for r in res))
if len(only)==len(SPEC):
    ok,why=check("all",{r["name"]:r["code"] for r in res},f"s{seed}_whole"); print("WHOLE PROGRAM","PASS" if ok else "FAIL",why)
