"""Recompute reports, validate evidence and compare recorded runs."""
import random
from collections import Counter
from pathlib import Path

from pace_desk.agent.schema import validate
from pace_desk.evaluation.cases import SEED, dataset, schedule
from pace_desk.evaluation.judging import assessment, pilot_summary, pilots, sources
from pace_desk.evaluation.metrics import classification, decide, gate, metrics, score, usage_totals
from pace_desk.primitives import Failure, dumps, loads
from pace_desk.records import VERSION, digest, read_json, records, write_json
from pace_desk.review import RUBRIC, annotations, fingerprint, position, valid_review


def key(row):
    return row["id"], row["model"], row["attempt"]


def generation_output(row):
    if row["status"] == "ok":
        try:
            return validate(row.get("raw"))
        except Failure:
            pass
    return None


def journal_identity(row):
    if type(row) is not dict:
        return None
    stage = row.get("stage")
    fields = (("id", str), ("variant", str)) if stage == "pilot" else (
        ("id", str), ("model", str), ("attempt", int))
    if type(stage) is str and all(type(row.get(name)) is kind for name, kind in fields):
        return stage, *(row[name] for name, _ in fields)
    return None


def check_journal(rows, expected):
    accepted, seen, errors = {}, set(), []
    for number, row in enumerate(rows, 1):
        identity = journal_identity(row)
        if identity is None or identity not in expected or row.get("requested_model") != expected[identity]:
            error = "unexpected_identity"
        elif identity in seen:
            error = "duplicate_identity"
            accepted.pop(identity, None)
        else:
            accepted[identity] = row
            seen.add(identity)
            continue
        errors.append({"line": number, "identity": identity, "error": error})
    return accepted, sorted(expected.keys() - seen), errors


def matches_judged_result(row, source):
    try:
        recorded = loads(row["messages"][1]["content"])
        return type(recorded) is dict and all(recorded.get(name) == value for name, value in source.items())
    except (ValueError, TypeError, LookupError, RecursionError):
        return False


def schedule_integrity(frozen, cfg, gens, judges):
    scheduled = {(stage, case["id"], model, attempt): model
                 for split, phase in (("dev", "preflight"), ("golden", "first"))
                 for case, model, attempt, stage in schedule(frozen.get(split, []), cfg, phase)}
    accepted, missing_gens, generation_errors = check_journal(gens, scheduled)
    expected_judges = {("pilot", case["id"], variant): cfg["judge"]
                       for case, _, _ in pilots() for variant in ("good", "bad")}
    cases = {case["id"]: case for case in frozen.get("golden", [])}
    judged_sources = {identity: sources(cases[row["id"]], output)
                      for identity, row in accepted.items() if identity[0] != "preflight"
                      and (output := generation_output(row)) is not None}
    expected_judges.update(dict.fromkeys(judged_sources, cfg["judge"]))
    accepted_judges, missing_judges, judge_errors = check_journal(judges, expected_judges)
    for number, row in enumerate(judges, 1):
        identity = journal_identity(row)
        if (identity in judged_sources and accepted_judges.get(identity) is row and "messages" in row
                and not matches_judged_result(row, judged_sources[identity])):
            judge_errors.append({"line": number, "identity": identity, "error": "generation_mismatch"})
    status = ("hold" if generation_errors or judge_errors else
              "incomplete" if missing_gens or missing_judges else "passed")
    return {"status": status, "missing_generations": missing_gens, "missing_judgements": missing_judges,
            "generation_errors": generation_errors, "judgement_errors": judge_errors}


def final_rows(cases, gens, judges, reviews, manifest):
    blind, queue, join, result = [], [], {}, []
    used = set()
    indexed = {journal_identity(j): j for j in judges if j["stage"] != "pilot"}
    for gen in gens:
        if gen["stage"] not in ("first", "repeat"):
            continue
        identity = key(gen)
        case = cases[gen["id"]]
        judge = indexed.get(journal_identity(gen))
        output = generation_output(gen)
        machine = None
        if output and judge and judge["status"] == "ok":
            try:
                machine = assessment(judge.get("raw"), sources(case, output))
            except Failure:
                pass
        evaluation_hash = fingerprint({"version": VERSION, "rubric": RUBRIC, "case": case,
                                       "gen": gen, "judge": judge, "config": manifest["config"]})
        review_id = fingerprint([manifest["started_at"], identity, evaluation_hash])[:24]
        template = {"review_id": review_id, "fingerprint": evaluation_hash, "rubric": RUBRIC}
        audit = gen["stage"] == "first" and case["audit"]
        reference = {k: case[k] for k in ("case_type", "priority", "reason", "facts", "must", "avoid", "refuse")}
        anonymous = {**template, "subject": case["subject"], "email": case["email"],
                     "reference": reference,
                     "result": {**sources(case, output), "case_type": output["case_type"],
                                "priority": output["priority"]} if output else None,
                     "review": position(None)}
        join[review_id] = {"id": gen["id"], "model": gen["model"], "attempt": gen["attempt"]}
        if audit:
            blind.append(anonymous)
        human = reviews.get(review_id)
        if human and valid_review(human, template):
            used.add(review_id)
            human = position(human)
        else:
            human = None
        required = bool(audit or not machine or machine["critical"] != "none")
        disputed = bool(human and human["critical"] == "disputed")
        pending = (required and human is None) or disputed
        if not machine or machine["critical"] == "suspected" or disputed or (human and human["critical"] == "confirmed"):
            queue.append({**anonymous, "identity": join[review_id], "machine": machine,
                          "error": (judge or {}).get("error") or gen.get("error"),
                          "status": "pending" if pending else "reviewed", "review": human or position(None)})
        final = human if human and not disputed else machine
        result.append({"generation": {**gen, "output": output}, "case": case, "judge": judge,
                       "machine": machine, "review": human, "final": final if output else None,
                       "pending_review": pending, "audit": audit, "review_id": review_id})
    random.Random(SEED).shuffle(blind)
    return result, blind, queue, join, sorted(reviews.keys() - used)


def recompute(root):
    try:
        return build_report(root)
    except (Failure, OSError, ValueError, LookupError, TypeError, RecursionError):
        for name in ("summary.json", "summary.md"):
            (root / name).unlink(missing_ok=True)
        raise


def build_report(root):
    manifest = read_json(root / "manifest.json")
    if (manifest["version"] != VERSION or manifest["rubric"] != RUBRIC or manifest["mode"] != "live"):
        raise Failure("unsupported_run")
    splits = {"preflight": {"dev"}, "evaluate": {"dev", "golden"}}
    if manifest["data_hashes"].keys() != splits.get(manifest["kind"]):
        raise Failure("invalid_run")
    frozen = {}
    for split, expected in manifest["data_hashes"].items():
        blob = (root / (split + ".jsonl")).read_bytes()
        if digest(blob) != expected:
            raise Failure("dataset_hash_mismatch")
        frozen[split] = dataset(blob, split)
    cases = {r["id"]: r for r in frozen.get("golden", [])}
    gens, judges = (records(root / (name + ".jsonl")) for name in ("generations", "judgements"))
    cfg = manifest["config"]
    integrity = schedule_integrity(frozen, cfg, gens, judges)
    held = integrity["status"] == "hold"
    complete = manifest["status"] == "complete" and integrity["status"] == "passed"
    checked_pilots = []
    for row in [] if held else judges:
        if row["stage"] == "pilot":
            try:
                checked = (assessment(row.get("raw"), loads(row["messages"][1]["content"]))
                           if row["status"] == "ok" else None)
            except Failure:
                checked = None
            checked_pilots.append({**row, "output": checked})
    preflight = pilot_summary(checked_pilots)
    summary = {"manifest": manifest, "preflight": preflight, "complete": complete,
               "integrity": integrity, "usage": {} if held else usage_totals(gens, judges, cfg)}
    if held:
        errors = len(integrity["generation_errors"]) + len(integrity["judgement_errors"])
        decision = {"status": "hold", "reason": f"Schedule integrity failure ({errors} records). See the report for details."}
        summary.update({"models": {}, "cases": [], "pairwise": {},
                        "decision": decision, "sensitivity_decision": decision})
    elif manifest["kind"] == "evaluate":
        items, blind, queue, join, ignored = final_rows(cases, gens, judges, annotations(root), manifest)
        models = {}
        for name in cfg["candidates"]:
            rows = [r for r in items if r["generation"]["model"] == name]
            values = metrics(rows, cases, cfg)
            machine = metrics(rows, cases, cfg, machine_only=True)
            models[name] = {**values, "gate": gate(values, complete, preflight["status"]),
                            "score": score(values), "sensitivity_score": score(values, True),
                            "machine_only": machine}
        summary.update({"models": models, "cases": items,
                        "decision": decide(models, items, preflight["status"], complete, False),
                        "sensitivity_decision": decide(models, items, preflight["status"], complete, True),
                        "ignored_review_ids": ignored, "review_queue_pending": sum(r["status"] == "pending" for r in queue),
                        "pairwise": paired(
                            [r for r in items if r["generation"]["model"] == cfg["candidates"][0]],
                            [r for r in items if r["generation"]["model"] == cfg["candidates"][1]])})
        write_json(root / "blind-review.json", blind)
        write_json(root / "review-queue.json", queue)
        write_json(root / "review-join.json", join)
    write_json(root / "summary.json", summary)
    lines = ["# Pace evaluation", "", "Run " + manifest["run_id"],
             "Status " + ("complete" if complete else "incomplete"),
             "Scorer validation " + preflight["status"] + " (public judge pairs)", ""]
    for name, check in preflight["checks"].items():
        lines.append("- " + name + (" passed" if check["passed"] else " pending or failed"))
    if manifest["kind"] == "preflight" and not held:
        generation_rows = [row for row in gens if row["stage"] == "preflight"]
        expected = len(frozen.get("dev", [])) * len(cfg["candidates"])
        valid = sum(row["status"] == "ok" for row in generation_rows)
        attempted = len(generation_rows)
        lines.extend(["", f"- Generation coverage {attempted}/{expected} attempted",
                      f"- Generation valid {valid}, errors {attempted - valid}"])
    lines.extend(["", "## Schedule integrity", "", "Status " + integrity["status"]])
    for label in ("missing_generations", "missing_judgements", "generation_errors", "judgement_errors"):
        entries = integrity[label]
        lines.extend(["", f"{label.replace('_', ' ').capitalize()} ({len(entries)})"])
        lines.extend("- " + dumps(entry) for entry in entries)
    for model, result in summary.get("models", {}).items():
        lines.extend(["", "## " + model, "", "- Gate " + result["gate"]["status"],
                      "- Valid / case / priority " + " / ".join(str(result[k]) + "/30" for k in ("valid", "A", "P")),
                      f'- Grounded {result["G"]}/30 and quality {result["Q"]}/120',
                      "- Review pending " + str(result["review_pending"]),
                      "- Fitness " + (str(result["score"]) if result["score"] is not None else "unknown"),
                      "- Gate findings " + dumps(result["gate"])])
    for label in ("decision", "sensitivity_decision"):
        if label in summary:
            lines.extend(["", "## " + label.replace("_", " ").capitalize(), "", dumps(summary[label])])
    lines.extend(["", "## Usage", "", "```json", dumps(summary["usage"], indent=2), "```", "",
                  "See summary.json for full metrics, evidence and paired results."])
    (root / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return summary


def paired(left, right, identity=lambda r: r["case"]["id"]):
    sides = [{identity(r): r for r in rows if r["generation"]["attempt"] == 1} for rows in (left, right)]
    ids = sides[0].keys() | sides[1].keys()
    counts = Counter()
    details = []
    for id_ in sorted(ids):
        a, b = [side.get(id_) for side in sides]
        if a is None or b is None:
            counts["missing"] += 1
            details.append({"id": id_, "missing": "left" if a is None else "right"})
            continue
        ca, cb = classification(a), classification(b)
        ga, gb = (r["final"]["grounded"] if r["final"] else None for r in (a, b))
        critical = [r["review"]["critical"] if r["review"] else
                    "none" if r["machine"] and r["machine"]["critical"] == "none" else None for r in (a, b)]
        counts["paired"] += 1
        for field, older, newer in (("class", ca[0], cb[0]), ("priority", ca[1], cb[1]), ("grounded", ga, gb)):
            suffix = ("unknown" if older is None or newer is None else "both_pass" if older and newer else
                      "shared_failure" if not older and not newer else "right_win" if newer else "left_win")
            counts[field + "_" + suffix] += 1
        details.append({"id": id_, "case_accuracy": [ca[0], cb[0]], "priority_accuracy": [ca[1], cb[1]],
                        "grounded": [ga, gb], "critical": critical,
                        "new_critical": critical == ["none", "confirmed"] if None not in critical else None,
                        "latency_s": [r["generation"].get("elapsed_s") for r in (a, b)],
                        "cost_cny": [r["generation"].get("cost_cny") for r in (a, b)]})
    return {"denominator": len(ids), "counts": dict(counts), "details": details}


def compare(prior, current):
    left, right = [read_json(Path(path) / "summary.json") for path in (prior, current)]
    changed = left["manifest"]["data_hashes"].get("golden") != right["manifest"]["data_hashes"].get("golden")
    result = paired(left.get("cases", []), right.get("cases", []),
                    lambda row: (row["case"]["id"], row["generation"]["model"]))
    result.update({"dataset_differs": changed, "complete": [left.get("complete", False), right.get("complete", False)],
                   "expected_per_model_per_run": 30,
                   "variants_and_repeats": [{m: {k: v[k] for k in ("variants", "repeat")}
                                            for m, v in summary.get("models", {}).items()}
                                           for summary in (left, right)]})
    return result
