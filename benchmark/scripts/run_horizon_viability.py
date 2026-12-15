import sys
from pathlib import Path
_B = Path(__file__).resolve().parent
_R = _B.parent.parent
sys.path[:0] = [str(_R), str(_B)]
"""One-shot Horizon discovery comparison."""
import json, re, time, hashlib, sys
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from math import log
from blindspot import transport
from blindspot.ingest import count_tokens, ID_PAT
from blindspot.reasoning_prompts import obj, array, STRING, enum, validate_schema
from run_reasoning_diagnostics import frozen_docs, lexical

from passage_resolution import resolve_id, validate_discovery
replay="--reconcile-saved" in sys.argv
recovery=replay or "--recovery" in sys.argv
ROOT=Path("diagnostic-results")
OUT=ROOT/"horizon-viability-run-v1"
if recovery: OUT=ROOT/"horizon-recovery-high-v1"
if replay:
    source_run=OUT
    source_plan=json.loads((source_run/"recovery-plan.json").read_text(encoding="utf8"))
    headroom="--extended-output" in sys.argv
    OUT=ROOT/("horizon-coverage-replay-32k" if headroom else "horizon-coverage-replay-v1")
    replay_limit=32000 if headroom else 12000
reference=ROOT/"horizon-viability-reference-v1.json"
protocol=ROOT/"horizon-viability-protocol-v1.md"
gate=json.loads((ROOT/"horizon-viability-budget-gate-v1.json").read_text())
def digest(b): return hashlib.sha256(b).hexdigest()
assert digest(reference.read_bytes())==gate["reference_sha256"]
assert digest(protocol.read_bytes())==gate["protocol_sha256"]
cases=json.loads(reference.read_text(encoding="utf8"))["cases"]
questions=[{k:c[k] for k in ("question_id","question")} for c in cases]
qids={q["question_id"] for q in questions}
text=protocol.read_text(encoding="utf8")
instruction=text.split("## Shared discovery instructions",1)[1].strip().split("\n\n",1)[0]
prefix=instruction+"\nQUESTIONS\n"+json.dumps(questions,ensure_ascii=False)+"\nSOURCE PASSAGES\n"
suffix = ""
if recovery:
    suffix = ("\nEND OF ARCHIVE. Return the eight coverage records and compact passage references. "
              "Copy each ID exactly as Dnnn-Pnnn without brackets. Select the most decisive passages "
              "for each question, including contrary evidence. Distinguish a documented defect, a "
              "recorded attribution and independent evidence of individual loss. Do not infer one "
              "from the other.\nQUESTIONS\n" + json.dumps(questions, ensure_ascii=False))
docs=frozen_docs()
index={}
by_doc={}
for number,(k,doc) in enumerate(docs.items(),1):
    body=doc["raw"]
    sha=digest(body.encode())
    cuts=[m.end() for m in re.finditer(r"\n",body)]
    entries=[]
    start=0
    while start<len(body):
        end=min(len(body),start+768)
        if end<len(body):
            choices=[c for c in cuts if start+384<=c<=end]
            if choices:end=choices[-1]
        pid=digest(f"{k}:{sha}:{start}:{end}".encode())[:16]
        if recovery: pid=f"D{number:03d}-P{len(entries)+1:03d}"
        assert pid not in index
        entries.append(pid)
        index[pid]=(k,start,end,body[start:end],sha)
        if end==len(body):break
        start=end-96
    by_doc[k]=entries
for case in cases:
    for a in case["passages"]:
        body=docs[a["doc_id"]]["raw"]
        assert body[a["start"]:a["end"]]==a["text"] and digest(body.encode())==a["source_sha256"]

def render(ids):
    chunks=[]
    prior=None
    for pid in ids:
        k,a,b,s,sha=index[pid]
        if k!=prior: chunks.append(f"\n=== DOCUMENT {k} ===\n");prior=k
        chunks.append(f"[{pid}]\n{s}\n")
    return "".join(chunks)

def rank(terms,keys,query,top):
    n=len(keys); avg=sum(sum(c.values()) for c in terms)/n or 1
    df=Counter(t for c in terms for t in query if c[t])
    scores=[]
    for key,c in zip(keys,terms):
        norm=1.2*(.25+.75*sum(c.values())/avg)
        score=sum(log(1+(n-df[t]+.5)/(df[t]+.5))*2.2*c[t]/(c[t]+norm)
                  for t in query if c[t])
        if score:scores.append((score,key))
    return [k for _,k in sorted(scores,key=lambda x:(-x[0],x[1]))[:top]]
if replay:
    selected=set(source_plan["documents"])
    pids=list(index)
    assert source_plan["questions"]==questions
    assert json.loads((source_run/"source-index.json").read_text(encoding="utf8"))=={k:list(v) for k,v in index.items()}
else:
    doc_keys=list(docs)
    doc_terms=[Counter(lexical(docs[k]["raw"])) for k in doc_keys]
    pids=list(index)
    passage_terms=[Counter(lexical(index[p][3])) for p in pids]
    pools=[]
    for q in questions:
        query=set(lexical(q["question"]))
        ds=rank(doc_terms,doc_keys,query,64)
        ps=list(dict.fromkeys(index[p][0] for p in rank(passage_terms,pids,query,128)))
        fuse=Counter()
        for seq in (ds,ps):
            for i,k in enumerate(seq):fuse[k]+=1/(61+i)
        initial=sorted(fuse,key=lambda k:(-fuse[k],k))[:8]
        refs={term for k in initial for m in ID_PAT.finditer(docs[k]["raw"]) for term in lexical(m.group()) if any(x.isdigit() for x in term)}
        expanded=[k for k in rank(doc_terms,doc_keys,refs,32) if k not in initial][:8]
        pools.append(initial+expanded)
    selected=set()
    for i in range(16):
        for pool in pools:
            if i<len(pool):
                proposed=selected|{pool[i]}
                if count_tokens(prefix+suffix+render(p for k in docs if k in proposed for p in by_doc[k]))<=600000:
                    selected=proposed
retrieved=[p for k in docs if k in selected for p in by_doc[k]]
groups=[]; batch=[]
for ids in by_doc.values():
    if batch and count_tokens(prefix+suffix+render(batch+ids))>180000:
        groups.append(batch);batch=[]
    batch+=ids
if batch:groups.append(batch)
assert [p for group in groups for p in group]==pids
plans={"A":[pids],"B":[retrieved],"C":groups}
ROLE=enum("SUPPORT","OPPOSE","REQUIREMENT","QUALIFICATION","CONTEXT")
DISC=dict(coverage=array(obj(question_id=STRING,search_result=enum("FOUND","NONE_LOCATED"),missing_categories=array(STRING))),
          passages=array(obj(question_id=STRING,passage_id=STRING,role=ROLE)))
types=("DISTINCT_INCIDENT_OR_RELEASE","TECHNICAL_CORROBORATION","FOLLOWED_BY","QUALIFIES","DISTINCT_OBSERVATION","PROCEDURAL_DEPENDENCY")
REL=dict(relationships=array(obj(question_id=STRING,from_passage_id=STRING,to_passage_id=STRING,type=enum(*types),explanation=STRING)))
est={a:[count_tokens(prefix+suffix+render(x)) for x in batches] for a,batches in plans.items()}
if recovery:
    plans.pop("C")
    est.pop("C")
calls=sum(map(len,est.values()))+(2 if recovery else 3)
output=72000 if recovery else (calls-3)*12000+18000
total=sum(sum(x) for x in est.values())+(128000 if recovery else 192000)
if not replay: print("PREFLIGHT",est,calls,total,output,flush=True)
assert calls<=30 and output<=300000 and total<=8000000 and max(x for v in est.values() for x in v)+12000<4000000
resume = "--resume" in sys.argv
def save(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=True),encoding="utf8")
if replay:
    if "--allow-api" not in sys.argv:
        for arm, batches in plans.items():
            raw=json.loads((source_run/f"{arm}_discover_00.json").read_text(encoding="utf8"))
            assert raw["prompt_hash"]==source_plan["prompts"][arm]==digest((prefix+render(batches[0])+suffix).encode())
            assert raw["status"]==raw["finish_reason"]=="completed"
            data=json.loads(raw["output"])
            assert validate_schema(data,obj(**DISC))
            good,bad,issues=validate_discovery(data,qids,set(batches[0]),index)
            print(arm,len(good),len(bad),issues)
        sys.exit()
    OUT.mkdir(exist_ok=False)
    save("source-index.json",index)
    save("preflight.json",dict(calls=2,input_cap=128000,output_cap=2*replay_limit,
         reference=gate["reference_sha256"],protocol=gate["protocol_sha256"],source=source_run.name))
    key=transport.getkey()
else:
    OUT.mkdir(exist_ok=resume)
    def save(name,obj): (OUT/name).write_text(json.dumps(obj,indent=2,ensure_ascii=True),encoding="utf8")
    manifest=dict(estimates=est,calls=calls,input=total,output=output,reference=gate["reference_sha256"],protocol=gate["protocol_sha256"])
    if resume:
        assert json.loads((OUT/"preflight.json").read_text())==manifest
        assert json.loads((OUT/"source-index.json").read_text())=={k:list(v) for k,v in index.items()}
    else:
        save("preflight.json",manifest)
        save("source-index.json",index)
    if recovery:
        save("recovery-plan.json",dict(reasoning="high", discovery_limit=24000, reconciliation_limit=12000,
             prompts={a:digest((prefix+render(b[0])+suffix).encode()) for a,b in plans.items()},
             documents=sorted(selected),questions=questions,stop="Skip reconciliation for empty arms. No further inference if A has no decisive anchor."))
        if "--allow-api" not in sys.argv: sys.exit()
    key=transport.getkey()
def invoke(label,prompt,schema,limit):
    saved=OUT/f"{label}.json"
    if replay and "_discover_" in label:
        raw=json.loads((source_run/saved.name).read_text(encoding="utf8"))
        assert raw["prompt_hash"]==source_plan["prompts"][label[0]]==digest(prompt.encode())
        assert raw["status"]==raw["finish_reason"]=="completed"
        return json.loads(raw["output"]),raw
    if replay:
        assert label in {"A_reconcile","B_reconcile"} and not saved.exists()
    if resume and saved.exists():
        try:
            r=json.loads(saved.read_text(encoding="utf8"))
        except (ValueError, UnicodeError):
            return None, {"status":"corrupt_preserved_artifact"}
        assert r["prompt_hash"]==digest(prompt.encode())
    else:
        r=transport.invoke(label,prompt,schema,key,limit=limit,hard=1200 if recovery else 900,reasoning_effort="high" if recovery else "low",output_dir=OUT)
    try:
        data=json.loads(r.get("output") or "")
        if r.get("status")==r.get("finish_reason")=="completed" and validate_schema(data,obj(**schema)):return data,r
    except ValueError:pass
    return None,r

def discover(item):
    arm,i,ids=item
    data,r=invoke(f"{arm}_discover_{i:02d}",prefix+render(ids)+suffix,DISC,24000 if recovery else 12000)
    accepted=[];bad=[]
    if data and recovery:
        accepted,bad,issues=validate_discovery(data,qids,set(ids),index)
        save(f"{arm}_coverage_audit.json",dict(issues=issues,reported=data["coverage"]))
    elif data:
        seen=Counter(x["question_id"] for x in data["coverage"])
        allowed=set(ids)
        for row in data["passages"]:
            if row["question_id"] in qids and row["passage_id"] in allowed and seen[row["question_id"]]==1:
                accepted.append(row)
            else:bad.append(row)
    return accepted,bad,r,data is not None

def run_arm(arm,batches,prior=None):
    started=time.monotonic()
    with ThreadPoolExecutor(max_workers=3) as pool:
        results=prior or list(pool.map(discover,[(arm,i,x) for i,x in enumerate(batches)]))
    rows=[row for good,_,_,_ in results for row in good]
    groups=defaultdict(dict)
    for r in rows:groups[r["question_id"]].setdefault(r["passage_id"],set()).add(r["role"])
    associations={q:{p:sorted(roles) for p,roles in g.items()} for q,g in groups.items()}
    save(f"{arm}_discovery_verified.json",dict(associations=associations,rejected=[r for _,bad,_,_ in results for r in bad]))
    intro=instruction+"\nReturn relationships only. Use the supplied IDs and relationship types. Explain the relationship in one sentence grounded in both passages, preserving direction, scope, dates and versions.\nQUESTIONS\n"+json.dumps(questions,ensure_ascii=False)
    orders={q:sorted(g,key=lambda p:(not bool(g[p]&{"OPPOSE","QUALIFICATION"}),p)) for q,g in groups.items()}
    lines=[]; eligible=defaultdict(set)
    size=count_tokens(intro)
    for i in range(max(map(len,orders.values()),default=0)):
        for q,order in sorted(orders.items()):
            if i>=len(order):continue
            p=order[i]
            line="\n"+q+" "+",".join(sorted(groups[q][p]))+render([p])
            cost=count_tokens(line)
            if size+cost<=64000:
                lines.append(line);eligible[q].add(p);size+=cost
    prompt=intro+"".join(lines)
    assert count_tokens(prompt)<=64000
    if recovery and (not lines or not hit):
        rel,response=None,None
    else:
        if replay and headroom:
            previous=ROOT/"horizon-coverage-replay-v1"/f"{arm}_reconcile.json"
            assert json.loads(previous.read_text())["prompt_hash"]==digest(prompt.encode())
        rel,response=invoke(f"{arm}_reconcile",prompt,REL,replay_limit if replay else 12000 if recovery else 6000)
    if replay:
        save(f"{arm}_replay_usage.json",dict(new_requests=int(bool(response)),input_estimate=count_tokens(prompt),
             elapsed_s=response.get("elapsed_s") if response else None,usage=response.get("usage") if response else None))
    edges=[];invalid=[]
    for edge in (rel or {}).get("relationships",[]):
        q=edge["question_id"]
        if recovery:
            for field in ("from_passage_id","to_passage_id"):
                edge[field]=resolve_id(edge[field],eligible[q],index) or edge[field]
        if {edge["from_passage_id"],edge["to_passage_id"]}<=eligible[q] and edge["from_passage_id"]!=edge["to_passage_id"]:edges.append(edge)
        else:invalid.append(edge)
    requests=[r for _,_,r,_ in results]+([response] if response else [])
    usage={k:sum((r.get("usage") or {}).get(k) or 0 for r in requests) for k in ("input_tokens","output_tokens")}
    usage["reasoning_tokens"]=sum(((r.get("usage") or {}).get("output_tokens_details") or {}).get("reasoning_tokens") or 0 for r in requests)
    save(f"{arm}_result.json",dict(groups=associations,edges=edges,invalid_edges=invalid,
         discovery_failures=sum(not ok for _,_,_,ok in results),reconciliation_failed=rel is None,
         discovery_attempts=sum(len(ok)+len(bad) for ok,bad,_,_ in results),
         verified_discovery=sum(len(ok) for ok,_,_,_ in results),usage=usage,
         usage_missing=sum(not r.get("usage") for r in requests),requests=len(requests),
         cumulative=sum(r.get("elapsed_s") or 0 for r in requests),wall=time.monotonic()-started,
         reconciliation_overflow=sum(len(g) for g in groups.values())-sum(len(g) for g in eligible.values())))
if recovery:
    with ThreadPoolExecutor(max_workers=2) as pool:
        discoveries=list(pool.map(discover,[(a,0,b[0]) for a,b in plans.items()]))
    hit=any(index[r["passage_id"]][0]==n["doc_id"] and index[r["passage_id"]][1]<=n["start"] and index[r["passage_id"]][2]>=n["end"]
            for r in discoveries[0][0] for case in cases if case["question_id"]==r["question_id"] for n in case["passages"])
    if not hit:
        save("discovery-stop.json",dict(reason="No full-context anchor recovered"))
    for a,d in zip(plans,discoveries):
        prior_start=time.monotonic()
        run_arm(a,plans[a],[d])
        path=OUT/f"{a}_result.json"
        report=json.loads(path.read_text())
        report["wall"]+=d[2].get("elapsed_s",0)
        save(path.name,report)
    sys.exit()
for arm,batches in plans.items():
    if not resume or not (OUT/f"{arm}_result.json").exists(): run_arm(arm,batches)
