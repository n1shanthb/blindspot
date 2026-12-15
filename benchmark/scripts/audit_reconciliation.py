"""Compare the same frozen passage and directed relationship targets across saved arms."""
import json, sys
from pathlib import Path

root = Path("diagnostic-results")
def read(path):
    return json.loads(path.read_text(encoding="utf8"))

cases = read(root / "horizon-viability-reference-v1.json")["cases"]
comparison = {}
folders = ["horizon-recovery-high-v1", "horizon-coverage-replay-v1", "horizon-coverage-replay-32k"]
if "--typed" in sys.argv:
    folders.append("horizon-typed-relations-v1")
for folder in folders:
    directory = root / folder
    index = read(directory / "source-index.json")
    results = comparison[folder] = {}
    for arm in "AB":
        data = read(directory / f"{arm}_result.json")
        rows = []
        for case in cases:
            qid = case["question_id"]
            spans = data["groups"].get(qid, {})
            matches = {}
            for node in case["passages"]:
                matches[node["node"]] = [
                    pid for pid in spans if index[pid][0] == node["doc_id"]
                    and index[pid][1] <= node["start"] and index[pid][2] >= node["end"]
                ]
            targets = []
            for target in case["relationships"]:
                indices = [
                    i for i, edge in enumerate(data["edges"])
                    if edge["question_id"] == qid and edge["type"] == target["type"]
                    and edge["from_passage_id"] in matches[target["source"]]
                    and edge["to_passage_id"] in matches[target["target"]]
                ]
                left, right = matches[target["source"]], matches[target["target"]]
                available = any(a != b for a in left for b in right)
                pairs = [i for i, edge in enumerate(data["edges"])
                         if edge["question_id"] == qid and edge["from_passage_id"] in left
                         and edge["to_passage_id"] in right]
                reason = ("candidate" if indices else "wrong_type" if pairs else
                          "missing_pair" if available else "missing_source")
                targets.append(dict(target, candidate_edge_indices=indices, diagnostic=reason))
            rows.append(dict(question_id=qid, matching_sources=matches, targets=targets))
        results[arm] = rows
        print(folder, arm, [(r["question_id"], t["candidate_edge_indices"])
              for r in rows for t in r["targets"] if t["candidate_edge_indices"]])
(root / folders[-1] / "directed-target-audit.json").write_text(
    json.dumps(comparison, indent=2), encoding="utf8")
