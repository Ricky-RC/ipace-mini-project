"""Benchmark orchestration and budget reservation."""
import random
from pathlib import Path

from pace_desk.agent.draft import generate, generation_messages
from pace_desk.evaluation.cases import SEED, dataset, schedule
from pace_desk.evaluation.judging import assessment, judge_messages, pilots, sources
from pace_desk.evaluation.reporting import recompute
from pace_desk.primitives import Failure, dumps, is_number
from pace_desk.provider import STOP, bound, call, now, options
from pace_desk.records import VERSION, append, digest, write_json
from pace_desk.review import RUBRIC


def run(args):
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
