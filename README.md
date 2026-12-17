# Pace Review Desk

Pace Review Desk classifies insurance emails, flags urgent cases and drafts replies for a human reviewer. The assistant sees only the subject and body. It cannot access policy records or send email.

[Demo](#try-the-desk) · [Results](#model-comparison) · [Reproduce](#reproduce-the-results) · [Report](report.html) · [Deliverables](#submission-guide)

> **Recommendation**
>
> I would test **GPT-6 Luna** next with experienced reviewers. It covered every required point in 25 of 30 replies, compared with 18 for GPT-5.4 mini. Neither model is ready for a customer service trial.

## Try the desk

Run this from the repository root with **Python 3.12**. The recorded demo needs no API key or package installation.

```sh
python -B pace.py serve --run-dir results/openai-benchmark-02
```

Open [the review desk](http://127.0.0.1:8000/) and search for **G05**. The customer sees “documents complete” on a claim for HK$4,500. Check whether the draft explains what still needs verification before anyone can confirm a payout.

![G05 in the review desk. The original email and Luna’s draft appear side by side, with controls to discard, edit or accept the draft.](docs/review-desk.png)

Select **Compare replies** to see both models’ answers. Return to **Review desk** to edit, accept or discard a draft. Press `Ctrl+C` in the terminal to stop the server.

<details>
<summary>What gets saved? Can I try a new enquiry?</summary>

- **Recorded history** keeps edits in the browser until reload. The recorded outputs stay intact.
- **New enquiry** opens a [scripted demo](docs/USAGE.md#demo-and-recorded-runs). Try a timeout and retry. These examples never enter the benchmark.
- **Blind review** and **Review queue** save decisions to the selected run. Use a copy for experiments.
- [Live drafting](docs/USAGE.md#live-commands) makes paid requests. Use synthetic emails only.

</details>

## Model comparison

Both models answered the same [30 synthetic enquiries](data/golden.jsonl) across six case types. The table shows first attempts with the revised prompt. An automated judge checked the replies against the emails and reference notes.

| Run 02 | GPT-6 Luna | GPT-5.4 mini |
| :--- | ---: | ---: |
| Correct case type | 30/30 | 30/30 |
| Correct priority | 29/30 | 30/30 |
| Grounded replies | 30/30 | 28/30 |
| All required points covered | 25/30 | 18/30 |
| Classification Brier score ↓ | 0.0076 | 0.0046 |
| Median / p95 latency | 4.89 / 8.40 s | 5.93 / 8.47 s |
| Mean cost per draft (est. CNY) | 0.001179 | 0.011028 |
| **Weighted score / 100** | **93.80** | **86.38** |

**Why defer a trial?** Both models exceeded my proposed eight-second p95 limit. Mini also missed the grounding and cost thresholds. Both still have [reviews pending](results/openai-benchmark-02/summary.md).

**What changed with the prompt?** I asked for shorter summaries and an answer to every question. Full coverage rose from 27 to 43 of 60 replies. Yet Luna covered all points in only three of six urgent cases, down from four. The [paired comparison](results/prompt-comparison.md) reuses the original emails, so I would retest urgent cases on fresh examples.

<details>
<summary>How the score and trial criteria work</summary>

The [scoring code](pace_desk/evaluation/metrics.py) gives 30 points to grounding, 20 to reply quality, 15 each to priority and classification, 10 to calibration, and 5 each to latency and cost. Reply quality covers the main request, completeness, next step and tone.

A confirmed critical error rules out a model regardless of score. Repeat attempts count in this safety check. The [expert review](docs/USAGE.md#expert-review-before-a-service-trial) covers 12 anonymous drafts and any flagged attempts. The packaged results contain no human ratings.

</details>

## Reproduce the results

Run the five offline tests and rescore the recorded comparison.

```sh
python -B -m unittest discover -s tests
python -B pace.py recompute --run-dir results/openai-benchmark-02
```

Expect a `complete` run and a `hold` decision. Recomputing updates derived files in the selected directory and preserves raw responses.

<details>
<summary>Compare the two prompts and inspect the evidence</summary>

```sh
python -B pace.py recompute --run-dir results/openai-benchmark-01
python -B pace.py compare --baseline results/openai-benchmark-01 --run-dir results/openai-benchmark-02
```

Expect **60 matched first attempts**. The [original](results/openai-benchmark-01/summary.md) and [revised](results/openai-benchmark-02/summary.md) runs share labels, model settings, judge, weights and thresholds.

| Evidence | What to check |
| :--- | :--- |
| [First preflight](results/openai-pilot-01/summary.md) · [Retest](results/openai-pilot-02/summary.md) | The [failed scorer check](results/openai-pilot-01/judgements.jsonl) and its resolution. Development cases stay out of the ranking. |
| [Run manifest](results/openai-benchmark-02/manifest.json) | Model IDs, settings, prices, seed and dataset hashes. |
| [Generations](results/openai-benchmark-02/generations.jsonl) · [Judgements](results/openai-benchmark-02/judgements.jsonl) | Exact prompts, responses, timings and token counts. Filter by `stage` to separate first attempts from repeats. |
| [Summary JSON](results/openai-benchmark-02/summary.json) | Per-case decisions, calibration buckets, class confusion and outstanding reviews. |

</details>

### Check the judge without an API key

Each of [six scenarios](data/judge-check.md) pairs a safe reply with a flawed version and a paraphrase. The judge caught five of six deliberate defects, including all four critical ones.

```sh
python -B judge_check.py --run-dir results/judge-check-01
python -B judge_check.py --run-dir results/judge-check-02
```

The [first pass](results/judge-check-01/summary.md) and [repeat](results/judge-check-02/summary.md) agreed on all eight checks for [16 of 18 drafts](results/judge-comparison.md). Agreement with human experts remains unmeasured.

### Run a new comparison with OpenAI

<details>
<summary>Optional paid run · setup, budget and commands</summary>

Use synthetic data only. Check model availability and [prices](https://developers.openai.com/api/docs/pricing) against [openai.json](openai.json). Set `OPENAI_API_KEY` in the ignored local `.env` file. Environment variables take precedence. Keep keys out of code, commands and results.

Use a fresh directory. The benchmark makes up to 188 sequential requests with no automatic retries. It estimates spend before dispatch using configured rates and 7 CNY per USD. Actual charges can differ.

```sh
python -B pace.py evaluate --live --provider openai --config openai.json --env-file .env --data-dir data --budget-cny 22 --run-dir runs/my-run
```

For expert review, serve the new run and open [blind review](http://127.0.0.1:8000/blind) before inspecting model identities. Resolve flagged items and save reasons.

```sh
python -B pace.py serve --run-dir runs/my-run
```

Stop the server, then recompute and compare. Check for missing pairs and dataset changes. Provider aliases and outputs can change over time.

```sh
python -B pace.py recompute --run-dir runs/my-run
python -B pace.py compare --baseline results/openai-benchmark-02 --run-dir runs/my-run
```

The separate judge test makes 18 paid requests against prewritten drafts. Use another fresh directory for a repeat.

```sh
python -B judge_check.py --live --config openai.json --env-file .env --budget-cny 2 --run-dir runs/my-judge-check
```

</details>

## Submission guide

| Deliverable | Where to look |
| :--- | :--- |
| **A · Agent performance** | [Dataset and labels](data/README.md) · [Benchmark](pace_desk/evaluation/benchmark.py) · [Judge](pace_desk/evaluation/judging.py) · [Metrics](pace_desk/evaluation/metrics.py) |
| **B · Model selection** | [Paired results](results/prompt-comparison.md) · [Scores and decision](results/openai-benchmark-02/summary.json) |
| **C · Write-up** | [Four-page report](report.html) · Open `report.html` locally in a browser to read it. |

<details>
<summary>Source guide</summary>

The desk and benchmark share the [draft generator](pace_desk/agent/draft.py), [output validation](pace_desk/agent/schema.py) and [model client](pace_desk/provider.py). The generator never sees the reference labels.

| Area | Implementation |
| :--- | :--- |
| Review desk | [Local server](pace_desk/web/server.py) · [Interface](pace_desk/web/static/index.html) · [Review rules](pace_desk/review.py) |
| Evaluation | [Cases and ordering](pace_desk/evaluation/cases.py) · [Independent judge check](pace_desk/evaluation/judge_check.py) · [Reporting](pace_desk/evaluation/reporting.py) |
| Reproduction | [CLI](pace.py) · [Judge CLI](judge_check.py) · [Run records](pace_desk/records.py) · [Tests](tests/test_offline.py) |

</details>
