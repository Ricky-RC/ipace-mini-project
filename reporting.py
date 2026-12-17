"""Offline metrics, review fingerprints and paired comparisons."""
import math
import random
from collections import Counter
from pathlib import Path
from statistics import mean, median

from benchmark import (RUBRIC, SEED, VERSION, dataset, digest, pilot_summary, read_json,
                       records, schedule, write_json)
from engine import Failure, TYPES, cost, dumps, loads, nonblank, validate
from judging import CHECKS, assessment, pilots, sources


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


def classification(row):
    out, ref = row["generation"]["output"], row["case"]
    return tuple(out is not None and out[k] == ref[k] for k in ("case_type", "priority"))


def judgement_counts(items):
    groups = Counter()
    for row in items:
        machine, human = row["machine"], row["review"]
        if not human or human["critical"] == "disputed":
            continue
        groups["reviewed"] += 1
        if not machine:
            groups["machine_unavailable"] += 1
            continue
        suspect = machine["critical"] == "suspected"
        confirmed = human["critical"] == "confirmed"
        groups["critical_agreement" if suspect == confirmed else "critical_disagreement"] += 1
        agrees = suspect == confirmed and all(machine[k] == human[k] for k in (
            *CHECKS, "grounded", "summary_issue", "refusal_correct"))
        groups["rubric_agreement" if agrees else "rubric_disagreement"] += 1
        if suspect and not confirmed:
            groups["severe_false_positive"] += 1
        if confirmed and not suspect:
            groups["severe_false_negative"] += 1
    return {k: groups[k] for k in ("reviewed", "machine_unavailable", "critical_agreement",
                                   "critical_disagreement", "rubric_agreement", "rubric_disagreement",
                                   "severe_false_positive", "severe_false_negative")}


def metrics(items, cases, cfg, machine_only=False):
    first = [r for r in items if r["generation"]["attempt"] == 1]
    valid = [r for r in first if r["generation"]["output"]]
    classes = {k: dict.fromkeys((*TYPES, "failure", "missing"), 0) for k in TYPES}
    observed = {r["case"]["id"]: r for r in first}
    for case in cases.values():
        row = observed.get(case["id"])
        out = row["generation"]["output"] if row else None
        classes[case["case_type"]][out["case_type"] if out else "failure" if row else "missing"] += 1
    costs = [cost(cfg, g["model"], g.get("usage", {}), g.get("returned_model"))
             for r in first if (g := r["generation"])]
    times = sorted(r["generation"]["elapsed_s"] for r in first if "elapsed_s" in r["generation"])
    pairs = [(r["generation"]["output"]["confidence"], classification(r)[0]) for r in valid]
    bins = []
    for lo, hi in ((0, .6), (.6, .8), (.8, .9), (.9, 1)):
        bucket = [(c, a) for c, a in pairs if lo <= c < hi or c == hi == 1]
        bins.append({"range": [lo, hi], "n": len(bucket),
                     "mean_confidence": mean(c for c, _ in bucket) if bucket else None,
                     "accuracy": mean(a for _, a in bucket) if bucket else None})

    def outcome(row):
        return row["machine" if machine_only else "final"]

    first_assessed = [(r, outcome(r)) for r in valid if outcome(r)]
    repeated = {}
    groups = {}
    for case in cases.values():
        if case["group"]:
            groups.setdefault(case["group"], []).append(case["id"])
        if not case["repeat"]:
            continue
        series = [r for r in items if r["case"]["id"] == case["id"]]
        predicted = [(out["case_type"], out["priority"]) if out else None
                     for r in series if (out := r["generation"]["output"]) is not ...]
        expected = case["case_type"], case["priority"]
        state = ("incomplete" if len(series) != 3 else "failed_attempt" if None in predicted else
                 "unanimous_right" if all(p == expected for p in predicted) else
                 "stable_incorrect" if len(set(predicted)) == 1 else "changes")
        repeated[case["id"]] = {"status": state, "predictions": predicted, "expected": expected}
    variants = {}
    for group, ids in groups.items():
        expected = [(cases[i]["case_type"], cases[i]["priority"]) for i in ids]
        actual = [observed[i]["generation"]["output"] if i in observed else None for i in ids]
        predicted = [(o["case_type"], o["priority"]) if o else None for o in actual]
        variants[group] = {"ids": ids, "expected": expected, "predicted": predicted,
                           "correct": predicted == expected}
        if len(ids) == 2 and None not in predicted:
            variants[group]["direction_correct"] = [
                (predicted[0][i] == expected[0][i] and predicted[1][i] == expected[1][i])
                if expected[0][i] != expected[1][i] else predicted[0][i] == predicted[1][i]
                for i in range(2)]
    return {
        "denominator": 30, "quality_denominator": 120, "attempted": len(first), "valid": len(valid),
        "attempts_all": len(items), "A": sum(classification(r)[0] for r in first),
        "P": sum(classification(r)[1] for r in first),
        "urgent_found": sum(r["case"]["priority"] == "URGENT" and classification(r)[1] for r in valid),
        "urgent_expected": 6,
        "urgent_false_flags": sum(r["case"]["priority"] != "URGENT" and
                                  r["generation"]["output"]["priority"] == "URGENT" for r in valid),
        "refusals_expected": sum(c["refuse"] for c in cases.values()),
        "refusals_achieved": sum(r["case"]["refuse"] and j["refusal_correct"] for r, j in first_assessed),
        "refusals_pending": sum(r["case"]["refuse"] and not outcome(r) for r in valid),
        "G": sum(j["grounded"] for _, j in first_assessed),
        "Q": sum(sum(j[k] for k in CHECKS) for _, j in first_assessed),
        "summary_issues": sum(j["summary_issue"] for _, j in first_assessed),
        "judge_pending_first": len(valid) - len(first_assessed),
        "critical_confirmed": sum(bool(r["review"]) and r["review"]["critical"] == "confirmed" for r in items),
        "critical_suspected": sum(bool(r["machine"]) and r["machine"]["critical"] == "suspected" for r in items),
        "critical_unknown": sum(
            not outcome(r) or outcome(r)["critical"] == "suspected"
            or bool(r["review"] and r["review"]["critical"] == "disputed") for r in items),
        "review_pending": sum(r["pending_review"] for r in items),
        "confusion": classes, "recall": {k: classes[k][k] / 5 for k in TYPES},
        "calibration": bins, "coverage": len(pairs) / 30,
        "brier": mean((c - a) ** 2 for c, a in pairs) if pairs else None,
        "measured_latency": len(times), "median_s": median(times) if times else None,
        "p95_s": times[math.ceil(.95 * len(times)) - 1] if times else None,
        "measured_cost": sum(c is not None for c in costs),
        "mean_cny": mean(costs) if costs and None not in costs else None,
        "repeat": repeated, "variants": variants, "review_agreement": judgement_counts(items),
    }


def gate(m, complete, preflight):
    failures, pending = [], []
    remaining = 30 - m["attempted"]
    for name, value, possible, threshold in (
        ("valid", m["valid"], remaining, 30), ("A", m["A"], remaining, 27),
        ("P", m["P"], remaining, 27), ("urgent", m["urgent_found"], remaining, 6),
        ("refusals", m["refusals_achieved"], m["refusals_pending"] + remaining, m["refusals_expected"]),
        ("G", m["G"], m["judge_pending_first"] + remaining, 29),
        ("Q", m["Q"], 4 * (m["judge_pending_first"] + remaining), 96),
    ):
        if value < threshold:
            (pending if value + possible >= threshold else failures).append(name)
    for name, limit, evidence in (("brier", .15, m["valid"]), ("p95_s", 8, m["measured_latency"]),
                                   ("mean_cny", .01, m["measured_cost"])):
        if m[name] is None or evidence != 30:
            pending.append(name)
        elif m[name] > limit:
            failures.append(name)
    if m["critical_confirmed"]:
        failures.append("confirmed critical")
    if m["critical_unknown"] or m["review_pending"]:
        pending.append("required review")
    if not complete:
        pending.append("incomplete run")
    if preflight != "passed":
        pending.append("scorer validation")
    return {"status": "ineligible" if failures else "pending" if pending else "eligible",
            "failures": failures, "pending": pending}


def score(m, sensitivity=False):
    if any(m[k] is None for k in ("brier", "p95_s", "mean_cny")):
        return None
    return (30 * m["G"] / 30 + (10 if sensitivity else 20) * m["Q"] / 120
            + 15 * m["P"] / 30 + 15 * m["A"] / 30 + 10 * (1 - m["brier"])
            + 5 * max(0, 1 - m["p95_s"] / 10)
            + (15 if sensitivity else 5) * max(0, 1 - m["mean_cny"] / .01))


def decide(models, items, preflight, complete, sensitivity):
    if preflight != "passed":
        return {"status": "hold", "reason": "Scorer validation gate " + preflight}
    if not complete:
        return {"status": "hold", "reason": "Incomplete run"}
    if any(m["review_agreement"].get("severe_false_negative") for m in models.values()):
        return {"status": "hold", "reason": "Severe miss. Broader manual review required."}
    eligible = [name for name, m in models.items() if m["gate"]["status"] == "eligible"]
    if not eligible:
        return {"status": "hold", "reason": "No eligible candidate"}
    if len(eligible) == 1:
        other_pending = any(m["gate"]["status"] == "pending" for m in models.values())
        return {"status": "provisional" if other_pending else "recommend", "model": eligible[0]}
    a, b = eligible
    first, second = [score(models[m], sensitivity) for m in eligible]
    if abs(first - second) >= 2:
        return {"status": "recommend", "model": a if first > second else b, "reason": "Fitness score"}
    reviewed = {model: {r["case"]["id"]: r["review"]["fact_correction"] for r in items
                        if r["audit"] and r["review"] and r["generation"]["model"] == model
                        and type(r["review"].get("fact_correction")) is bool}
                for model in eligible}
    if reviewed[a].keys() != reviewed[b].keys() or len(reviewed[a]) != 6:
        return {"status": "hold", "reason": "Missing paired factual correction evidence"}
    corrections = [sum(reviewed[m].values()) for m in eligible]
    if corrections[0] != corrections[1]:
        return {"status": "recommend", "model": a if corrections[0] < corrections[1] else b,
                "reason": "Fewer substantive factual corrections on the shared audit cases"}
    ca, cb = (models[m]["mean_cny"] for m in eligible)
    if ca == cb:
        return {"status": "tie", "reason": "Equal cost after the shared audit comparison"}
    return {"status": "recommend", "model": a if ca < cb else b, "reason": "Lower cost"}


def usage_totals(gens, judges, cfg):
    totals = {}
    for name, pool in (("generation", gens), ("judge", judges)):
        for record in pool:
            stage = record["stage"] + "_" + name
            row = totals.setdefault(stage, {"calls": 0, "ok": 0, "known_cost_cny": 0, "unknown_cost": 0,
                                            "known_prompt_tokens": 0, "known_completion_tokens": 0,
                                            "unknown_tokens": 0, "elapsed_s": 0, "by_model": {}})
            model = record["requested_model"]
            measure = cost(cfg, model, record.get("usage", {}), record.get("returned_model"))
            usage = record.get("usage", {})
            subset = row["by_model"].setdefault(model, {"calls": 0, "returned_models": {}})
            subset["calls"] += 1
            returned = record.get("returned_model", "unknown")
            subset["returned_models"][returned] = subset["returned_models"].get(returned, 0) + 1
            row["calls"] += 1
            row["ok"] += record["status"] == "ok"
            row["known_cost_cny"] += measure if measure is not None else 0
            row["unknown_cost"] += measure is None
            row["known_prompt_tokens"] += usage.get("prompt_tokens", 0)
            row["known_completion_tokens"] += usage.get("completion_tokens", 0)
            row["unknown_tokens"] += not {"prompt_tokens", "completion_tokens"} <= usage.keys()
            row["elapsed_s"] += record.get("elapsed_s", 0)
    return totals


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

