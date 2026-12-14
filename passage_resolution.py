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
