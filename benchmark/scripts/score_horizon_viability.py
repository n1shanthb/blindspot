import sys
from pathlib import Path
_B = Path(__file__).resolve().parent
_R = _B.parent.parent
sys.path[:0] = [str(_R), str(_B)]
"""Offline coverage audit for the matched run. Edge adjudication is a separate input."""
from pathlib import Path
import json, sys
R=Path("diagnostic-results")
OUT=R/"horizon-viability-run-v1"
if "--recovery" in sys.argv: OUT=R/"horizon-recovery-high-v1"
if "--reconcile-saved" in sys.argv: OUT=R/"horizon-coverage-replay-v1"
if "--extended-output" in sys.argv: OUT=R/"horizon-coverage-replay-32k"
if "--typed" in sys.argv: OUT=R/"horizon-typed-relations-v1"
def read(path):return json.loads(path.read_text(encoding="utf8"))
cases=read(R/"horizon-viability-reference-v1.json")["cases"]
index=read(OUT/"source-index.json")
review_path=OUT/"relationship-review.json"
review=read(review_path) if review_path.exists() else {}
scores={}
for arm in "ABC":
    path=OUT/f"{arm}_result.json"
    if not path.exists():continue
    result=read(path); all_cases=[]
    for case in cases:
        q=case["question_id"]
        found=result["groups"].get(q,{})
        nodes={}
        for p in case["passages"]:
            spans=sorted((index[k][1],index[k][2]) for k in found if index[k][0]==p["doc_id"])
            end=p["start"]
            for a,b in spans:
                if a>end:break
                end=max(end,b)
            nodes[p["node"]]=end>=p["end"]
        expected_docs={p["doc_id"] for p in case["passages"]}
        observed_docs={index[k][0] for k in found}
        edge_review=review.get(arm,{}).get(q,{})
        all_cases.append(dict(question_id=q,nodes=nodes,
            decisive=[sum(nodes[p["node"]] for p in case["passages"] if p["role"]!="opposing"),
                      sum(p["role"]!="opposing" for p in case["passages"])],
            opposing=[sum(nodes[p["node"]] for p in case["passages"] if p["role"]=="opposing"),
                      sum(p["role"]=="opposing" for p in case["passages"])],
            required_docs=[len(expected_docs&observed_docs),len(expected_docs)],
            complete_passages=all(nodes.values()),expected_edges=len(case["relationships"]),
            complete_chain=(all(nodes.values()) and edge_review["complete"]
                            if "complete" in edge_review else False if not all(nodes.values()) else None),
            emitted_edges=[e for e in result["edges"] if e["question_id"]==q],review=edge_review))
    scores[arm]=dict(cases=all_cases,**{k:result[k] for k in (
      "usage","usage_missing","requests","cumulative","wall","discovery_failures","reconciliation_failed",
      "discovery_attempts","verified_discovery","reconciliation_overflow")})
(OUT/"coverage-score.json").write_text(json.dumps(scores,indent=2),encoding="utf8")
for a,s in scores.items():
    print(a, {k:[sum(row[k][i] for row in s["cases"]) for i in (0,1)]
             for k in ("required_docs","decisive","opposing")},
          "passages",[r["question_id"] for r in s["cases"] if r["complete_passages"]],
          "edges",sum(len(r["emitted_edges"]) for r in s["cases"]))
