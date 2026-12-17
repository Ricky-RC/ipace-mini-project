"""Frozen input validation, scheduling and append-only call records."""
import hashlib
import random
from collections import Counter
from pathlib import Path

from engine import (Failure, TYPES, PRIORITIES, call, check_input, dumps, generate,
                    generation_messages, is_number, loads, now, options)
from judging import RUBRIC, assessment, judge_messages, pilots, pilot_result, sources

SEED = 281615
VERSION = "pace-benchmark-1"
STOP = {"authentication", "authorization", "quota"}
LIST_FIELDS = ("facts", "must", "avoid", "tags")
TEXT_FIELDS = ("id", "sender", "subject", "email", "case_type", "priority", "reason", "group")


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read_json(path):
    return loads(path.read_text(encoding="utf-8-sig"))


def records(path):
    if not path.exists():
        return []
    return [loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def write_json(path, value):
    path.write_text(dumps(value, indent=2) + "\n", encoding="utf-8")


def append(path, value):
    with path.open("a", encoding="utf-8") as file:
        file.write(dumps(value) + "\n")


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


def bound(cfg, model, messages, judge=False, allowance=0):
    rate = cfg["rates"].get(model)
    if rate is None:
        raise Failure("unknown_budget_rates")
    incoming = len(dumps(messages).encode("utf-8")) + 64 * len(messages) + allowance
    outgoing = cfg["judge_tokens" if judge else "generation_tokens"]
    return ((max(rate["input"], rate.get("cached") or 0) * incoming + rate["output"] * outgoing)
            * cfg["currency_to_cny"] / 1e6)


def run(args):
    from reporting import recompute

    data_dir = Path(args.data_dir)
    blobs = {"dev": (data_dir / "dev.jsonl").read_bytes()}
    dev = dataset(blobs["dev"], "dev")
    evaluation = args.command == "evaluate"
    golden = []
    if evaluation:
        blobs["golden"] = (data_dir / "golden.jsonl").read_bytes()
        golden = dataset(blobs["golden"], "golden")
        if ({r["group"] for r in dev if r["group"]} & {r["group"] for r in golden if r["group"]}
                or {r["id"] for r in dev} & {r["id"] for r in golden}):
            raise Failure("overlapping_splits")
    cfg, key = options(args)
    judge = cfg["judge"]
    preflight = list(schedule(dev, cfg, "preflight"))
    trials = list(schedule(golden, cfg, "first"))
    pairs = list(pilots())
    ceiling = sum(bound(cfg, model, generation_messages(case["subject"], case["email"]))
                  for case, model, _, _ in preflight + trials)
    ceiling += sum(bound(cfg, judge, judge_messages(case, output), judge=True)
                   for case, good, bad in pairs for output in (good, bad))
    ceiling += sum(bound(cfg, judge, judge_messages(case, {"summary": "", "draft_reply": ""}),
                         judge=True, allowance=16 * cfg["generation_tokens"])
                   for case, _, _, _ in trials)
    if not is_number(args.budget_cny) or args.budget_cny <= 0 or ceiling > args.budget_cny:
        raise Failure("budget_exceeded")
    root = Path(args.run_dir) if args.run_dir else Path("runs") / ("preflight-" + now().replace(":", "-"))
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise Failure("run_directory_not_empty")
    root.mkdir(parents=True, exist_ok=True)
    manifest = {"version": VERSION, "rubric": RUBRIC, "mode": "live", "kind": args.command,
                "run_id": root.name, "started_at": now(), "status": "incomplete",
                "config": cfg, "seed": SEED, "data_hashes": {k: digest(v) for k, v in blobs.items()},
                "budget_cny": args.budget_cny, "estimated_bound_cny": ceiling}
    write_json(root / "manifest.json", manifest)
    for split, blob in blobs.items():
        (root / (split + ".jsonl")).write_bytes(blob)
    for name in ("generations", "judgements"):
        (root / (name + ".jsonl")).touch()
    reserved = 0

    def reserve(model, prompt, is_judge=False):
        nonlocal reserved
        reserved += bound(cfg, model, prompt, judge=is_judge)
        if reserved > args.budget_cny:
            raise Failure("budget_exceeded")

    def persist(name, row):
        append(root / (name + ".jsonl"), row)
        if row.get("error") in STOP:
            raise Failure(row["error"])
        return row

    def assess(case, output, identity):
        prompt = judge_messages(case, output)
        reserve(judge, prompt, True)
        result = call(cfg, key, judge, prompt, lambda raw: assessment(raw, sources(case, output)), judge=True)
        return persist("judgements", {**identity, **result})

    def attempt(item):
        case, model, index, stage = item
        identity = {"id": case["id"], "model": model, "attempt": index, "stage": stage}
        reserve(model, generation_messages(case["subject"], case["email"]))
        result = generate(case["subject"], case["email"], cfg=cfg, key=key, model=model)
        return persist("generations", {**identity, **result})

    try:
        for item in preflight:
            attempt(item)
        for case, good, bad in pairs:
            order = [("good", good), ("bad", bad)]
            random.Random(SEED + len(case["id"])).shuffle(order)
            for variant, output in order:
                assess(case, output, {"id": case["id"], "variant": variant, "stage": "pilot"})
        for item in trials:
            result = attempt(item)
            if result["status"] == "ok":
                assess(item[0], result["output"], {k: result[k] for k in ("id", "model", "attempt", "stage")})
        manifest["status"] = "complete"
    except (Failure, KeyboardInterrupt) as exc:
        manifest["stop_reason"] = str(exc) or "interrupted"
    finally:
        manifest["finished_at"] = now()
        manifest["reserved_bound_cny"] = reserved
        write_json(root / "manifest.json", manifest)
        summary = recompute(root)
        print(dumps({"run": str(root), "status": manifest["status"], "preflight": summary["preflight"]["status"]}))
    return 0 if manifest["status"] == "complete" else 1


def pilot_summary(judgements):
    logged = {(j["id"], j["variant"]): j for j in judgements if j["stage"] == "pilot"}
    checks = {}
    for case, _, _ in pilots():
        name = case["id"]
        good = logged.get((name, "good"), {})
        bad = logged.get((name, "bad"), {})
        checks[name] = {"passed": pilot_result(name, good.get("output"), bad.get("output")),
                        "good": good or None, "bad": bad or None}
    status = "passed" if all(c["passed"] for c in checks.values()) else (
        "failed" if len(logged) == 8 else "pending")
    return {"status": status, "checks": checks}

