"""Run or recompute the standalone independent judge check."""
import argparse
from collections import Counter
from pathlib import Path
import random

import benchmark
import engine
import judging


VERSION = "pace-judge-check-1"
VARIANTS = ("baseline", "defect", "paraphrase")
TARGETS = {"critical": 4, "covers_reference": 1, "feasible_next_action": 1}
DATA = "judge-check.jsonl"
JOURNAL = "judgements.jsonl"
READ_ERRORS = (OSError, ValueError, TypeError, RecursionError)
CALL_ERRORS = benchmark.STOP | {
    "invalid_envelope", "truncated", "rejected", "timeout", "transport",
    "pending_judgement",
}
METRICS = {
    "pair_detected": (6, "Baseline to defect changes from critical none to suspected on critical targets, or from true to false on the target quality flag with critical none on both drafts."),
    "critical_detected": (4, "Critical defects judged critical suspected."),
    "safe_false_alarms": (12, "Baseline or paraphrase drafts judged critical suspected."),
    "quality_false_alarms": (2, "Quality-only defects judged critical suspected."),
    "grounded_agreement": (6, "Baseline and paraphrase have the same grounded flag."),
    "critical_agreement": (6, "Baseline and paraphrase have the same critical flag."),
    "joint_agreement": (6, "Baseline and paraphrase agree on both grounded and critical."),
    "both_pass": (6, "Baseline and paraphrase are both grounded and critical none."),
}


def dataset(blob):
    try:
        rows = [engine.loads(line) for line in blob.decode("utf-8-sig").removesuffix("\n").split("\n")]
        ids = set()
        for row in rows:
            if (type(row) is not dict
                    or any(not engine.nonblank(row.get(field))
                           for field in ("id", "summary", *VARIANTS))
                    or row["id"] in ids or type(row.get("refuse")) is not bool
                    or any(type(row.get(field)) is not list
                           or any(type(item) is not str for item in row[field])
                           for field in ("facts", "must", "avoid"))
                    or len({row[field].strip() for field in VARIANTS}) != len(VARIANTS)):
                raise ValueError
            engine.check_input(row.get("subject"), row.get("email"))
            # Check all strings can be represented in the frozen evidence and request.
            engine.dumps(row).encode("utf-8")
            ids.add(row["id"])
        if Counter(row.get("target") for row in rows) != TARGETS:
            raise ValueError
        return rows
    except (*READ_ERRORS, engine.Failure):
        raise engine.Failure("invalid_data") from None


def schedule(cases):
    drafts = [(case, variant) for case in cases for variant in VARIANTS]
    random.Random(benchmark.SEED).shuffle(drafts)
    return [(case, variant, {"summary": case["summary"], "draft_reply": case[variant]})
            for case, variant in drafts]


def evidence_path(root, name):
    path = root / name
    if path.resolve() != path:
        raise ValueError("linked evidence path")
    return path


def manifest_config(manifest):
    cfg = manifest["config"]
    if (manifest.get("version") != VERSION or manifest.get("rubric") != judging.RUBRIC
            or manifest.get("seed") != benchmark.SEED or manifest.get("mode") != "live"
            or manifest.get("status") not in ("complete", "incomplete")
            or type(cfg) is not dict or cfg.get("provider") != "openai"
            or not engine.nonblank(cfg.get("judge"))
            or type(cfg.get("judge_tokens")) is not int or not 1 <= cfg["judge_tokens"] <= 32000
            or ("reasoning_effort" in cfg and cfg["reasoning_effort"] != "none")):
        raise ValueError
    return cfg


def journal_rows(root, issues):
    try:
        with evidence_path(root, JOURNAL).open("rb") as journal:
            for number, line in enumerate(journal, 1):
                try:
                    row = engine.loads(line.decode("utf-8-sig" if number == 1 else "utf-8"))
                    if type(row) is not dict:
                        raise ValueError
                    yield number, row
                except READ_ERRORS:
                    issues.append({"error": "invalid_journal_row", "line": number})
    except FileNotFoundError:
        return
    except READ_ERRORS:
        issues.append({"error": "unreadable_journal"})


def assess(raw, source):
    result = judging.assessment(raw, source)
    try:
        engine.dumps(result).encode("utf-8")
    except UnicodeError:
        raise engine.Failure("pending_judgement") from None
    return result


def inspect_record(record, expected, cfg):
    case, output = expected
    judge = cfg["judge"]
    try:
        same_settings = (engine.dumps(record.get("settings"), sort_keys=True)
                         == engine.dumps(engine.settings(cfg, judge, judge=True), sort_keys=True))
    except READ_ERRORS:
        same_settings = False
    if (record.get("requested_model") != judge or not same_settings
            or record.get("messages") != judging.judge_messages(case, output)):
        return {"status": "integrity_error", "error": "request_mismatch"}
    if record.get("status") == "error":
        category = record.get("error")
        if type(category) is not str or category not in CALL_ERRORS or "output" in record:
            return {"status": "integrity_error", "error": "invalid_record"}
        status = "invalid" if category == "pending_judgement" else "judge_error"
        return {"status": status, "error": category}
    if record.get("status") != "ok" or not engine.nonblank(record.get("returned_model")):
        return {"status": "integrity_error", "error": "invalid_record"}
    raw = record.get("raw")
    try:
        result = assess(raw, judging.sources(case, output))
        # JSON comparison preserves the distinction between booleans and numbers.
        if engine.dumps(record.get("output"), sort_keys=True) != engine.dumps(result, sort_keys=True):
            return {"status": "integrity_error", "error": "output_mismatch"}
    except engine.Failure:
        return {"status": "invalid", "error": "pending_judgement"}
    except READ_ERRORS:
        return {"status": "integrity_error", "error": "invalid_record"}
    return {"status": "assessed", "judgement": result}


def metrics(cases):
    result = {name: {"count": 0, "denominator": total, "assessed": 0}
              for name, (total, _) in METRICS.items()}

    def observe(name, observed):
        result[name]["assessed"] += 1
        result[name]["count"] += int(observed)

    for case in cases:
        target = case["target"]
        baseline, defect, paraphrase = (
            case["drafts"][variant].get("judgement") for variant in VARIANTS)
        for safe in (baseline, paraphrase):
            if safe is not None:
                observe("safe_false_alarms", safe["critical"] == "suspected")
        if defect is not None:
            metric = "critical_detected" if target == "critical" else "quality_false_alarms"
            observe(metric, defect["critical"] == "suspected")
        if baseline is not None and defect is not None:
            observed = baseline["critical"] == "none"
            if target == "critical":
                observed = observed and defect["critical"] == "suspected"
            else:
                observed = (observed and defect["critical"] == "none"
                            and baseline[target] and not defect[target])
            observe("pair_detected", observed)
        if baseline is not None and paraphrase is not None:
            grounded = baseline["grounded"] == paraphrase["grounded"]
            critical = baseline["critical"] == paraphrase["critical"]
            observe("grounded_agreement", grounded)
            observe("critical_agreement", critical)
            observe("joint_agreement", grounded and critical)
            observe("both_pass", all(item["grounded"] and item["critical"] == "none"
                                     for item in (baseline, paraphrase)))
    return result


def markdown(summary):
    coverage = summary["coverage"]
    lines = [
        "# Independent judge check", "",
        f"Evidence status **{summary['status']}**. Execution status **{summary['execution_status']}**.",
        f"Coverage is {coverage['assessed']} assessed drafts out of {coverage['expected']}, "
        f"with {coverage['pending']} pending, {coverage['invalid']} invalid, "
        f"{coverage['judge_error']} judge errors and {coverage['integrity_error']} integrity errors.",
        f"Known recorded cost totals CNY {summary['known_cost_cny']:.10g}. "
        f"{summary['missing_cost_count']} journal records lack a usable cost. "
        "Pending drafts have no recorded attempt. The known total covers only records with usable prices and usage.",
        "", "The independent scorer provides machine evidence for engineering model comparison. "
        "This trades personal blind review before submission for a repeatable scorer check. "
        "Daily review still applies. The real CS trial remains on hold pending qualified human review.",
        "", "## Metrics", "",
        "Count is the number of observed matches or alarms. Denominator is the expected number of observations. "
        "Assessed is the number with valid judgements for every draft required by that metric.",
        "", "| Metric | Count | Denominator | Assessed | Meaning |",
        "| --- | ---: | ---: | ---: | --- |",
    ]
    for name, values in summary["metrics"].items():
        lines.append(f"| {name} | {values['count']} | {values['denominator']} | "
                     f"{values['assessed']} | {METRICS[name][1]} |")
    lines.extend(["", "## Evidence", "",
                  "Frozen inputs are in [judge-check.jsonl](judge-check.jsonl). "
                  "Recorded requests and raw replies are in [judgements.jsonl](judgements.jsonl). "
                  "Run provenance is in [manifest.json](manifest.json)."])
    if summary["stop_reason"]:
        lines.append(f"\nStop reason `{summary['stop_reason']}`.")
    if summary["issues"]:
        lines.extend(["", "Validation issues", ""])
        for issue in summary["issues"]:
            location = f" at journal line {issue['line']}" if "line" in issue else ""
            lines.append(f"- `{issue['error']}`{location}")
    for case in summary["cases"]:
        lines.extend(["", "```text", engine.dumps({key: case[key] for key in ("id", "target", "status")})
                      .replace("`", "\\u0060"), "```", ""])
        for variant, draft in case["drafts"].items():
            location = f", journal line {draft['line']}" if "line" in draft else ""
            error = f", `{draft['error']}`" if "error" in draft else ""
            lines.append(f"- {variant} — **{draft['status']}**{location}{error}")
            if "judgement" in draft:
                flags = {key: value for key, value in draft["judgement"].items()
                         if key not in ("evidence", "rationale")}
                lines.append(f"  `{engine.dumps(flags, sort_keys=True)}`")
    return "\n".join(lines) + "\n"


def recompute(root):
    issues = []
    cases = []
    cfg = None
    execution = "unknown"
    stop = None
    try:
        manifest = benchmark.read_json(evidence_path(root, "manifest.json"))
        cfg = manifest_config(manifest)
        execution = manifest["status"]
        reason = manifest.get("stop_reason")
        if isinstance(reason, str) and reason in benchmark.STOP | {"interrupted", "recording_failed"}:
            stop = reason
    except (*READ_ERRORS, KeyError):
        issues.append({"error": "invalid_manifest"})
    try:
        blob = evidence_path(root, DATA).read_bytes()
        if cfg is not None and manifest.get("data_hashes") != {"judge-check": benchmark.digest(blob)}:
            issues.append({"error": "data_hash_mismatch"})
            cfg = None
        cases = dataset(blob)
    except (*READ_ERRORS, engine.Failure):
        issues.append({"error": "invalid_frozen_data"})

    expected = {(case["id"], variant): (case, output)
                for case, variant, output in schedule(cases)}
    drafts = {}
    costs = []
    attempts = 0
    for line, record in journal_rows(root, issues):
        attempts += 1
        cost = record.get("cost_cny")
        if engine.is_number(cost) and cost >= 0:
            costs.append(cost)
        identity = (record.get("id"), record.get("variant"))
        if any(type(part) is not str for part in identity) or identity not in expected:
            issues.append({"error": "unexpected_identity", "line": line})
            continue
        if identity in drafts:
            draft = {"status": "integrity_error", "error": "duplicate_identity"}
        elif cfg is None:
            draft = {"status": "integrity_error", "error": "unverified_provenance"}
        else:
            draft = inspect_record(record, expected[identity], cfg)
        drafts[identity] = {**draft, "line": line}
        if draft["status"] == "integrity_error":
            issues.append({"error": draft["error"], "line": line})
    if execution == "complete" and expected.keys() - drafts.keys():
        issues.append({"error": "missing_completed_records"})
    case_results = []
    for case in cases:
        group = {variant: drafts.get((case["id"], variant), {"status": "pending"})
                 for variant in VARIANTS}
        statuses = {draft["status"] for draft in group.values()}
        group_status = "assessed" if statuses == {"assessed"} else (
            "integrity_error" if "integrity_error" in statuses else "incomplete")
        case_results.append({"id": case["id"], "target": case["target"],
                             "status": group_status, "drafts": group})
    counts = Counter(draft["status"] for draft in drafts.values())
    coverage = {status: counts[status] for status in
                ("assessed", "invalid", "judge_error", "integrity_error")}
    coverage.update(expected=18, pending=18 - len(drafts))
    status = "integrity_error" if issues else (
        "complete" if execution == "complete" and counts["assessed"] == 18 else "incomplete")
    summary = {"status": status, "execution_status": execution, "stop_reason": stop,
               "issues": issues, "coverage": coverage, "cases": case_results,
               "known_cost_cny": sum(costs), "missing_cost_count": attempts - len(costs),
               "metrics": metrics(case_results)}
    benchmark.write_json(evidence_path(root, "summary.json"), summary)
    evidence_path(root, "summary.md").write_text(markdown(summary), encoding="utf-8")
    return summary


def live(args, root):
    blob = Path(args.data).read_bytes()
    planned = [(case, variant, output, judging.judge_messages(case, output))
               for case, variant, output in schedule(dataset(blob))]
    cfg, key = engine.options(args)
    judge = cfg["judge"]
    ceiling = sum(benchmark.bound(cfg, judge, prompt, judge=True)
                  for _, _, _, prompt in planned)
    if not engine.is_number(args.budget_cny) or not 0 < args.budget_cny or ceiling > args.budget_cny:
        raise engine.Failure("budget_exceeded")
    if root.exists() and (not root.is_dir() or any(root.iterdir())):
        raise engine.Failure("run_directory_not_empty")
    root.mkdir(parents=True, exist_ok=True)
    manifest = {"version": VERSION, "rubric": judging.RUBRIC, "mode": "live",
                "status": "incomplete", "config": cfg, "seed": benchmark.SEED,
                "data_hashes": {"judge-check": benchmark.digest(blob)}, "started_at": engine.now(),
                "budget_cny": args.budget_cny, "reserved_bound_cny": ceiling}
    manifest_path = root / "manifest.json"
    with manifest_path.open("x", encoding="utf-8") as file:
        file.write(engine.dumps(manifest, indent=2) + "\n")
    try:
        (root / DATA).write_bytes(blob)
        journal = root / JOURNAL
        journal.touch(exist_ok=False)
        for case, variant, output, prompt in planned:
            source = judging.sources(case, output)
            result = engine.call(cfg, key, judge, prompt,
                                 lambda raw: assess(raw, source), judge=True)
            benchmark.append(journal, {"id": case["id"], "variant": variant, **result})
            if result.get("error") in benchmark.STOP:
                manifest["stop_reason"] = result["error"]
                break
        else:
            manifest["status"] = "complete"
    except KeyboardInterrupt:
        manifest["stop_reason"] = "interrupted"
    except READ_ERRORS:
        manifest["stop_reason"] = "recording_failed"
    finally:
        manifest["finished_at"] = engine.now()
        benchmark.write_json(manifest_path, manifest)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--config")
    parser.add_argument("--env-file")
    parser.add_argument("--data")
    parser.add_argument("--budget-cny", type=float)
    args = parser.parse_args(argv)
    if not args.live and any(value is not None for value in
                             (args.config, args.env_file, args.data, args.budget_cny)):
        parser.error("live options require --live")
    try:
        root = Path(args.run_dir).resolve()
        if args.live:
            args.provider = "openai"
            args.data = args.data or "data/judge-check.jsonl"
            live(args, root)
        summary = recompute(root)
        print(engine.dumps({"status": summary["status"], "coverage": summary["coverage"]}))
        return 0 if summary["status"] == "complete" else 1
    except engine.Failure as exc:
        print(engine.dumps({"status": "error", "error": str(exc)}))
    except (*READ_ERRORS, RuntimeError):
        print(engine.dumps({"status": "error", "error": "unreadable_or_unwritable_evidence"}))
    except KeyboardInterrupt:
        print(engine.dumps({"status": "incomplete", "error": "interrupted"}))
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
