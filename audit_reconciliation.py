"""Compare the same frozen passage and directed relationship targets across saved arms."""
import json
from pathlib import Path

root = Path("diagnostic-results")
def read(path):
    return json.loads(path.read_text(encoding="utf8"))

cases = read(root / "horizon-viability-reference-v1.json")["cases"]
comparison = {}
for folder in ("horizon-recovery-high-v1", "horizon-coverage-replay-v1", "horizon-coverage-replay-32k"):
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
                targets.append(dict(target, candidate_edge_indices=indices))
            rows.append(dict(question_id=qid, matching_sources=matches, targets=targets))
        results[arm] = rows
        print(folder, arm, [(r["question_id"], t["candidate_edge_indices"])
              for r in rows for t in r["targets"] if t["candidate_edge_indices"]])
(root / "horizon-coverage-replay-32k" / "directed-target-audit.json").write_text(
    json.dumps(comparison, indent=2), encoding="utf8")
