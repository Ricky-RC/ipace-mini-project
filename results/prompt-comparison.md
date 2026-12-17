# What changed when the writing instructions changed?

**Is the revision better?** All 60 summaries became shorter. The median fell from 38.5 words to 18, with 49 of 60 now at or below 20. Full reply coverage improved from 27 to 43 out of 60. The median reply length rose from 71.5 to 113.5 words and both p95s exceeded eight seconds. I would retain the revised prompt as a candidate for further evaluation, with no service rollout.

**Method.** [Run 01](openai-benchmark-01/summary.md) is the original comparison. [Run 02](openai-benchmark-02/summary.md) repeats the same 30 emails with a revised generation prompt. The first run informed the change, so this is a regression test. A fresh sample is needed to estimate performance on unseen traffic. The scenarios are synthetic and some share a common enquiry.

Both runs use the same case labels, reference notes, candidate models, order, token limits, judge, thresholds and weights. The new prompt asks for a short, action-led summary, an explicit response to every request and a concrete verification step. It also clarifies the one-line confidence explanation. The model receives the subject and body only. There is no post-processing to shorten text or fill gaps. Each model has a single first attempt per case. Output randomness and API conditions can affect changes between runs.

## First attempts, except where marked

| Measure | Luna 01 | Luna 02 | Mini 01 | Mini 02 |
|---|---:|---:|---:|---:|
| Valid summaries / 30 | 30 | 30 | 30 | 30 |
| Median summary words | 34.5 | 18.5 | 40 | 17 |
| Summary words, p95 / maximum | 45 / 51 | 24 / 24 | 54 / 54 | 24 / 25 |
| Summaries at most 20 words / 30 | 0 | 24 | 0 | 25 |
| Summary issues flagged | 0 | 1 | 0 | 2 |
| Median reply words | 56.5 | 102 | 87 | 127.5 |
| Answers the main request / 30 | 28 | 30 | 30 | 29 |
| Covers all reference points / 30 | 17 | 25 | 10 | 18 |
| Covers all points on urgent cases / 6 | 4 | 3 | 2 | 2 |
| Feasible next step / 30 | 28 | 30 | 30 | 29 |
| Appropriate tone / 30 | 30 | 30 | 30 | 30 |
| Unassessed first drafts | 0 | 0 | 0 | 0 |
| Q / 120 | 103 | 115 | 100 | 106 |
| G / 30 | 30 | 30 | 28 | 28 |
| Type / 30 | 30 | 30 | 29 | 30 |
| Priority / 30 | 29 | 29 | 30 | 30 |
| Urgent found / 6 | 6 | 6 | 6 | 6 |
| Correct required refusals / 2 | 2 | 2 | 2 | 2 |
| Brier, lower is better | 0.0032 | 0.0076 | 0.0409 | 0.0046 |
| Median / p95 seconds | 3.78 / 6.98 | 4.89 / 8.40 | 4.50 / 7.49 | 5.93 / 8.47 |
| Mean CNY per generation | 0.000948 | 0.001179 | 0.009619 | 0.011028 |
| Suspected critical issues / 42 attempts | 0 | 0 | 4 | 3 |
| Pending human reviews | 6 | 6 | 10 | 9 |
| Fitness / 100 | 92.67 | 93.80 | 85.20 | 86.38 |
| Higher cost weight / 100 | 93.14 | 93.04 | 77.25 | 77.55 |

A word is one whitespace-delimited token in the decoded text. The 20-word target is a proxy for scanning effort. It carries no fitness points and does not establish a five-second reading time. A short summary that loses a material detail is still a problem. Summary flags record the judge’s assessment of accuracy and omissions. Full coverage means the judge credited all reference points in the **reply**. It is one of four equally weighted Q checks. The judge can be wrong. Human decisions are absent in both snapshots.

## Where the averages conceal risk

- The 60 matched replies include 20 gains and four losses on full coverage. The four losses are G24 and G29 for Luna and G20 and G24 for mini. Urgent coverage fell for Luna and stayed low for mini. Both models still identified every urgent case.
- Both summaries on G24 retained the amounts and the noon deadline but dropped the request to leave the address alone. Mini also lost the question in G17’s subject about paying again. These are three summary alerts on two cases, up from none. I would test recall of secondary requests and restrictions under a five-second limit with trained reviewers.
- Luna’s G15 reply now acknowledges the request for one person to explain the next step. Mini described the complaint as noted, although there was no record of this action. On G27, mini treated a figure labelled guaranteed as available on surrender today. Both claims were flagged for a human decision.
- In run 02, 59 of the 60 replies became longer. Each p95 uses just 30 observations. The observed increase in delay may reflect both response length and API conditions. I would keep the existing eight-second threshold, then test concise drafting on new cases.

## Paired coverage changes

### GPT-6 Luna

- Gained full coverage (10) — G01, G02, G13, G15, G17, G21, G22, G25, G28, G30.
- Lost full coverage (2) — G24, G29.
- Incomplete both times (3) — G08, G18, G23.
- Unassessed on either run (0) — none.
- Over 20 words or missing in run 02 — G02, G12, G14, G15, G16, G29.
- Summary concerns in run 02 — G24.
- Run 02 risk alerts, by case/attempt — none.

### GPT-5.4 mini

- Gained full coverage (10) — G02, G03, G05, G06, G09, G10, G12, G13, G22, G25.
- Lost full coverage (2) — G20, G24.
- Incomplete both times (10) — G01, G08, G15, G17, G18, G23, G27, G28, G29, G30.
- Unassessed on either run (0) — none.
- Over 20 words or missing in run 02 — G02, G06, G16, G22, G29.
- Summary concerns in run 02 — G17, G24.
- Run 02 risk alerts, by case/attempt — G27/1, G15/1, G29/3.

## How to check the comparison

Read the exact requests, prompts and raw outputs in the generation logs for [run 01](openai-benchmark-01/generations.jsonl) and [run 02](openai-benchmark-02/generations.jsonl). Match each response to the corresponding [first](openai-benchmark-01/judgements.jsonl) or [second](openai-benchmark-02/judgements.jsonl) assessment by stage, model, case ID and attempt. See the [project README](../README.md) for full recompute and comparison commands.

The SHA-256 hashes below cover only the UTF-8 generation system prompt stored under `messages[0].content`.

- 01 `e2527a4c79289fd19f46cc11148f5f676352247743178105a5745db3a92885b7`
- 02 `c6e15ecc45e0f0c054b8d7f1099394ac43b9677df9bf13401e6e7f0622b56b28`

The following standard-library snippet reproduces the additional length and coverage counts. Run it with Python 3.12 from the project root.

```python
from pathlib import Path
from statistics import median
import json

def read(folder, name, model):
    rows = (folder / (name + ".jsonl")).read_text(encoding="utf-8").splitlines()
    return {r["id"]: r.get("output") for r in map(json.loads, rows)
            if r["stage"] == "first" and r["model"] == model}

models = json.loads(Path("openai.json").read_text(encoding="utf-8"))["candidates"]
for model in models:
    sets = []
    for run in ("01", "02"):
        folder = Path("results") / ("openai-benchmark-" + run)
        g = read(folder, "generations", model)
        j = read(folder, "judgements", model)
        word_counts = [len(x["summary"].split()) for x in g.values() if x]
        scored = {i for i, x in j.items() if x}
        full = {i for i in scored if j[i]["covers_reference"]}
        sets.append((scored, full))
        print(model, run, "median words", median(word_counts),
              "within 20", sum(n <= 20 for n in word_counts),
              "full coverage", len(full), "assessed", len(scored))
    (s1, a), (s2, b) = sets
    print("gained", sorted((b - a) & s1), "lost", sorted((a - b) & s2))
```
