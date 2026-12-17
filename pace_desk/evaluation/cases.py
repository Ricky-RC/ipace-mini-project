"""Frozen benchmark input validation and scheduling."""
import random
from collections import Counter

from pace_desk.agent.schema import PRIORITIES, TYPES, check_input
from pace_desk.primitives import Failure, loads


SEED = 281615
LIST_FIELDS = ("facts", "must", "avoid", "tags")
TEXT_FIELDS = ("id", "sender", "subject", "email", "case_type", "priority", "reason", "group")


def dataset(blob, split):
    rows = [loads(line) for line in blob.decode("utf-8-sig").splitlines()]
    ids, groups = set(), {}
    for row in rows:
        if (type(row) is not dict or any(type(row.get(k)) is not str for k in TEXT_FIELDS)
                or any(type(row.get(k)) is not bool for k in ("repeat", "audit", "refuse"))
                or any(type(row.get(k)) is not list or any(type(item) is not str for item in row[k])
                       for k in LIST_FIELDS)
                or not row["id"].strip() or row["id"] in ids
                or row["case_type"] not in TYPES or row["priority"] not in PRIORITIES):
            raise Failure("invalid_" + split)
        check_input(row["subject"], row["email"])
        ids.add(row["id"])
        if row["group"]:
            groups.setdefault(row["group"], []).append((row["case_type"], row["priority"]))
    target = 1 if split == "dev" else 5
    if Counter(r["case_type"] for r in rows) != Counter(dict.fromkeys(TYPES, target)):
        raise Failure("invalid_" + split + "_balance")
    for name, labels in groups.items():
        if name.startswith(("same-", "change-")):
            if len(labels) != 2 or (labels[0] == labels[1]) != name.startswith("same-"):
                raise Failure("invalid_variant_group")
    if split == "golden":
        priorities = Counter(r["priority"] for r in rows)
        audits = Counter(r["case_type"] for r in rows if r["audit"])
        if (priorities["URGENT"] != 6 or priorities["LOW"] != 6
                or sum(r["repeat"] for r in rows) != 6 or audits != Counter(dict.fromkeys(TYPES, 1))):
            raise Failure("invalid_golden_structure")
    return rows


def schedule(rows, cfg, stage):
    ordered = list(rows)
    random.Random(SEED).shuffle(ordered)
    for attempt in range(1, 4 if stage == "first" else 2):
        for index, case in enumerate(ordered):
            if attempt > 1 and not case["repeat"]:
                continue
            models = cfg["candidates"][::(-1 if (index + attempt) % 2 == 0 else 1)]
            for model in models:
                yield case, model, attempt, "repeat" if attempt > 1 else stage
