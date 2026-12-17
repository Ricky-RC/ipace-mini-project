"""Shared reviewer assessment fields, fingerprints and validation."""
from pace_desk.primitives import Failure, dumps, nonblank
from pace_desk.records import digest, read_json


RUBRIC = "pace-rubric-1"
CHECKS = ("addresses_core", "covers_reference", "feasible_next_action", "tone")


def fingerprint(value):
    return digest(dumps(value, sort_keys=True).encode("utf-8"))


def position(value):
    fields = (*CHECKS, "grounded", "summary_issue", "refusal_correct", "critical", "adoption")
    if value is None:
        return {**dict.fromkeys(fields), "fact_correction": None, "reason": ""}
    correction = value.get("fact_correction")
    return {**{k: value[k] for k in fields},
            "fact_correction": correction if type(correction) is bool else None,
            "reason": value["reason"]}


def annotations(root):
    path = root / "reviews.json"
    if not path.exists():
        return {}
    rows = read_json(path)
    if type(rows) is not list:
        raise Failure("invalid_review_file")
    result = {}
    for row in rows:
        if type(row) is not dict or not nonblank(row.get("review_id")) or row["review_id"] in result:
            raise Failure("invalid_review_file")
        result[row["review_id"]] = row
    return result


def valid_review(row, template):
    return (row.get("fingerprint") == template["fingerprint"] and row.get("rubric") == RUBRIC
            and row.get("critical") in ("none", "confirmed", "disputed")
            and row.get("adoption") in ("as is", "edit", "rewrite")
            and nonblank(row.get("reason"))
            and all(type(row.get(k)) is bool for k in (*CHECKS, "grounded", "summary_issue", "refusal_correct")))
