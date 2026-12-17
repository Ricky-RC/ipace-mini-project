"""Benchmark metrics, eligibility gates and fitness."""
import math
from collections import Counter
from statistics import mean, median

from pace_desk.agent.schema import TYPES
from pace_desk.provider import cost
from pace_desk.review import CHECKS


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
