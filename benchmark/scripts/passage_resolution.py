"""Resolve exact source identifiers, including strictly delimited display forms."""
import re


def resolve_id(value, allowed, index):
    value = value.strip()
    if value in allowed and value in index:
        return value
    match = re.fullmatch(r"(?:(\S+)\s+)?\[([^\[\]\s]+)\]", value)
    if not match:
        return None
    document, pid = match.groups()
    if pid not in allowed or pid not in index:
        return None
    if document and document != index[pid][0]:
        return None
    return pid


def validate_discovery(data, question_ids, allowed, index):
    """Validate source membership independently of the model's search self-report."""
    accepted, rejected = [], []
    for row in data["passages"]:
        pid = resolve_id(row["passage_id"], allowed, index)
        if row["question_id"] in question_ids and pid:
            accepted.append(dict(row, passage_id=pid))
        else:
            rejected.append(row)
    metadata = {}
    for row in data["coverage"]:
        metadata.setdefault(row["question_id"], []).append(row["search_result"])
    issues = {}
    for qid in sorted(question_ids | metadata.keys()):
        values = metadata.get(qid, [])
        found = any(row["question_id"] == qid for row in accepted)
        if qid not in question_ids:
            issues[qid] = "UNKNOWN_QUESTION"
        elif not values:
            issues[qid] = "MISSING_COVERAGE"
        elif len(values) > 1:
            issues[qid] = "DUPLICATE_COVERAGE"
        elif found != (values[0] == "FOUND"):
            issues[qid] = "INCONSISTENT_COVERAGE"
    return accepted, rejected, issues
