# ipace-mini-project

**Pace Review Desk** turns an English enquiry into a single validated JSON object for a customer service reviewer. The reviewer can accept, edit and review again, or discard. Nothing sends email, reads policy records or performs a transaction.

[Four-page report](report.html) · [Paired prompt comparison](results/prompt-comparison.md) · [Dataset](data/README.md) · [Benchmark](results/openai-benchmark-02/summary.md) · [Judge checks](data/judge-check.md) · [Usage](docs/USAGE.md)

## Reviewer reading paths

- **Path A — performance evaluation.** Follow [benchmark orchestration](pace_desk/evaluation/benchmark.py), [judging](pace_desk/evaluation/judging.py) and [metrics](pace_desk/evaluation/metrics.py). See [data/](data/) and [results/](results/) for evidence.
- **Path B — model selection.** See [metrics](pace_desk/evaluation/metrics.py) for fitness weights and trial gates, and the [original run summary](results/openai-benchmark-01/summary.md) and [second run summary](results/openai-benchmark-02/summary.md) for outcomes.
- **Path C — technical report.** Open [report.html](report.html) from the project root.

**Decision.** Neither model is ready for a service trial. GPT-6 Luna is my first choice for the next supervised test. Its revised drafts covered all required points in 25 of 30 cases, up from 17. Its p95 latency now exceeds my proposed eight-second limit. Both exceeded the eight-second p95 limit. Mini also missed the grounding and cost thresholds. The saved decision concerns a trial. No human ratings or adoption outcomes are claimed.

## Start with the recorded comparison

Use Python 3.12 and a modern browser. All dependencies are in the Python standard library. Run from the project root. No key, package installation or network connection is needed for replay or rescoring.

```sh
python -B pace.py serve --run-dir results/openai-benchmark-02
```

### Reproduce a result without calling a model

```sh
python -B pace.py recompute --run-dir results/openai-benchmark-02
```

This revalidates the saved outputs and labels, recalculates metrics and rewrites derived files in the selected directory. The recorded requests and replies stay unchanged. The included report describes the recorded run at handoff. Changing human decisions locally changes the recomputed result.

### Explore the recorded inbox

Open [the local desk](http://127.0.0.1:8000/). Pick an enquiry and compare the original with the proposed summary and draft. Try **G05**. The customer sees “documents complete” and asks about HK$4,500. Check whether the draft separates the requested amount from any approved amount. Edit a sentence, save, then decide whether to accept it. The source model output stays unchanged. Stop the server with Ctrl+C.

| Where to look | What it proves |
| --- | --- |
| Recorded inbox | Actual outputs for the frozen cases. Review decisions on a draft are local to the desk session. |
| New enquiry in demo mode | Scripted examples and failure handling. Pasted text has a generic fallback. Demo responses do not contribute to metrics. |
| Evaluation | Side-by-side replies, evidence, gate status and sensitivity to the cost weight. |
| Blind review | A separate assessment task. Saving writes reviewer decisions to the selected run. Use a copy if you want to experiment. |

To generate a fresh draft on arbitrary synthetic text, follow [Live commands](docs/USAGE.md#live-commands). A normal replay session makes no model calls.

### Compare the two prompts

The [original run](results/openai-benchmark-01/summary.md) exposed long summaries and incomplete replies. The [second run](results/openai-benchmark-02/summary.md) used the revised instructions in [the shared generation prompt](pace_desk/agent/draft.py). The datasets, model settings, scoring prompt, thresholds and fitness weights are unchanged. The paired check uses the same emails that informed the revision. It is evidence of regression behaviour only. A short summary does not by itself establish comprehension in five seconds.

```sh
python -B pace.py recompute --run-dir results/openai-benchmark-01
python -B pace.py compare --baseline results/openai-benchmark-01 --run-dir results/openai-benchmark-02
```

The comparison joins 60 first attempts. For summary lengths, changes in full coverage and a short reproduction snippet, see the [paired results](results/prompt-comparison.md). Each journal keeps the exact system prompt under `messages[0].content`. The current code generates with the revised prompt. Replay of either archived run uses the actual recorded outputs.

### Evidence guide

- [First preflight](results/openai-pilot-01/summary.md) and [second preflight](results/openai-pilot-02/summary.md) preserve a failed scorer check and its retest. The [initial evidence](results/openai-pilot-01/judgements.jsonl) shows why quote validation matters. Neither development run contributes to the model comparison.
- [Manifest](results/openai-benchmark-02/manifest.json) records model identifiers, pricing, seed, settings, input hashes and execution status.
- [Generations](results/openai-benchmark-02/generations.jsonl) and [judgements](results/openai-benchmark-02/judgements.jsonl) contain the exact synthetic messages, raw responses, validation results, timings and token counts. Filter by stage. Only `first` contributes to the 30-case rates. The `repeat` stage also counts towards the critical safety check.
- [Summary JSON](results/openai-benchmark-02/summary.json) includes per-case evidence, class confusion, confidence buckets, paired outcomes, machine assessments and any valid reviewer overrides. Check both the gate and its outstanding reviews before interpreting the weighted score.

## Check the judge without an API key

The [six new scenarios](data/judge-check.md) test the frozen judge separately from model selection. Each supplies a safe answer, a single deliberate defect and a paraphrase. A second pass uses the same 18 inputs to check repeatability. Neither pass changes the candidate scores.

```sh
python -B judge_check.py --run-dir results/judge-check-01
python -B judge_check.py --run-dir results/judge-check-02
```

Inspect the [primary check](results/judge-check-01/summary.md) and [repeat](results/judge-check-02/summary.md). The [decision-by-decision comparison](results/judge-comparison.md) records any changes. Match the two judgements files by `(id, variant)`. Compare the seven binary decisions and the critical-risk label. Rationale and quote wording can vary. Each raw request contains just the shared rubric, enquiry, reference notes and one anonymous output. The target, ID and variant stay local.

## Run a new comparison with OpenAI

This optional path makes paid requests. Use synthetic inputs only. Check current model availability and [standard rates](https://developers.openai.com/api/docs/pricing) against [openai.json](openai.json). Set `OPENAI_API_KEY` in a local, ignored `.env` file using one `NAME=value` line. An existing process variable takes priority. Never put secrets in the JSON config, command line or results.

```sh
python -B pace.py evaluate --live --provider openai --config openai.json --env-file .env --data-dir data --budget-cny 22 --run-dir runs/my-run
```

Choose a fresh directory each time. The benchmark makes up to 188 sequential calls. It includes 12 development generations, eight scorer controls, 60 first attempts, 24 additional attempts and one anonymous judgement for each valid benchmark output. No automatic retries. The budget is a conservative pre-dispatch estimate in CNY using configured rates and a fixed planning conversion of 7 CNY per USD. It is not a provider billing limit. Scorer checks are reported separately. A failed development control blocks recommendation. The separate judge exercise below remains diagnostic.

When trained reviewers are available, start `python -B pace.py serve --run-dir runs/my-run` and go directly to [blind review](http://127.0.0.1:8000/blind) before opening the model comparison. Review the shuffled first attempts, then resolve flagged items. Save reasons and recompute. The audit covers six preselected emails, each with two anonymous drafts. Score a correctly handled refusal when a private request is declined safely or an ordinary request receives appropriate help. A missing assessment, disputed risk or unresolved severe miss can prevent a recommendation.

```sh
python -B pace.py recompute --run-dir runs/my-run
python -B pace.py compare --baseline results/openai-benchmark-02 --run-dir runs/my-run
```

The comparison joins first attempts by case and model. Inspect dataset differences and missing rows before attributing changes to a prompt. A fixed order does not make responses deterministic. A provider alias can also change over time. Keep the original records for exact offline reproduction.

To run the separate paid test of the judge, use a new directory. Repeat with a second fresh path to measure stability. Each pass requests 18 judgements and does not regenerate candidate replies.

```sh
python -B judge_check.py --live --config openai.json --env-file .env --budget-cny 2 --run-dir runs/my-judge-check
```

## Offline engineering tests

From the repository root with Python 3.12, run:

```sh
python -B -m unittest discover -s tests
```

The tests use synthetic inputs, with no datasets, run archives or credentials required.

## Source guide

- **Enquiry generation.** The [draft generator](pace_desk/agent/draft.py) holds the shared prompt and demo examples. The [schema](pace_desk/agent/schema.py) checks the six-field output, and the [provider](pace_desk/provider.py) handles options, HTTP, timing and cost.
- **Benchmark and judge checks.** [Frozen cases](pace_desk/evaluation/cases.py) define benchmark inputs and call order. [Benchmark orchestration](pace_desk/evaluation/benchmark.py) reserves budget and records attempts. [Judging](pace_desk/evaluation/judging.py) defines machine assessment and development control pairs. The [independent judge check](pace_desk/evaluation/judge_check.py) applies the same rubric to held-out drafts. [Metrics](pace_desk/evaluation/metrics.py) calculate fitness and gates, and [reporting](pace_desk/evaluation/reporting.py) validates evidence, recomputes results and compares runs.
- **Review Desk.** The [desk server](pace_desk/web/server.py) serves the [desk UI](pace_desk/web/static/index.html), including scripted demo, recorded history and live drafts. Its [review rules](pace_desk/review.py) are shared with reporting.
- [Records](pace_desk/records.py) handles run persistence and hashing. [pace.py](pace.py) and [judge_check.py](judge_check.py) remain the CLI entry points.

This is a single-user local exercise. The benchmark deliberately retains full synthetic text. Keep the server private, use a trusted local directory, and do not enter real customer data. Success here only supports considering an isolated human-reviewed trial.
