# Pace Review Desk

Run these commands from the selected repository root with Python 3.12. The desk uses the Python standard library and binds to loopback. Open http://127.0.0.1:8000.

## Demo and recorded runs

```sh
python pace.py serve
python pace.py serve --run-dir results/openai-benchmark-02
```

The default example above opens the revised run. To inspect the original instructions and drafts, substitute `results/openai-benchmark-01` for the run directory. The [prompt comparison](../results/prompt-comparison.md) includes both.

Without a selected run, the desk opens in **Scripted demo**. With a recorded evaluation run selected, it opens in **Recorded history** with one row per frozen case and the first case selected. The initial draft is the first configured candidate’s first attempt when available. Use **Recorded attempt** to inspect other stored attempts.

Search the inbox by sender, subject, or case ID. **Open** shows enquiries awaiting a desk decision and **Reviewed** shows accepted or discarded drafts. Each row reflects its selected attempt. Use **Edit** and **Save changes** to revise a draft, then accept or discard it. The page holds these edits and decisions in browser memory across row and view switches until reload. **Compare replies** opens Evaluation at the same case’s first-pass replies. Evaluation also shows the last computed scores, usage, and evidence. Recorded history validates stored raw responses locally before showing a draft. Desk edits and scripted examples are excluded from evaluation.

Use **New enquiry** to enter a subject and synthetic email, or **Cancel** or **Close** to return to the current enquiry. Submitting from Recorded history starts a separate scripted demo enquiry. In Scripted demo, choose **Malformed JSON**, **Wrong JSON schema**, **Timeout**, or **Provider rejection** under **Demo response**, then select an open example or submit a new enquiry. **Retry** keeps the source email and requests the normal scripted reply.

## Expert review before a service trial

This step is optional for reproducing the engineering comparison. The packaged evidence contains no human ratings. A trial decision needs informed review of the preselected drafts and flagged attempts. Ordinary desk actions do not count as independent labels.

With the selected run serving, open [http://127.0.0.1:8000/blind](http://127.0.0.1:8000/blind) on the reviewer’s machine for the shuffled audit entries. This page loads the anonymous review endpoint and shows the original email, rubric reference, and anonymous output. Use the port shown by `serve` if it differs from 8000. The coordinator can use **Blind review** and **Review queue** from the main desk. The queue includes the recorded identity, judge evidence, and alerts.

Answer each Yes/No question, select a critical risk decision and how you would use the draft, and enter a short reason for your decisions. Record whether the draft needs a substantive factual correction in its separate Yes/No field.

Select **Save review**. The progress line shows how many assessments are saved and the current case number. Use **Next** to open another card. The page prompts before leaving a card with unsaved changes. Reopen an entry to edit its current assessment. Both views use the same review ID when an entry appears in both. Keep model and judge details out of the reason so the assessment can be reopened in the blind view.

The desk reads `blind-review.json` and `review-queue.json` from the selected evaluation run. Saves update `reviews.json`, a JSON array with one current assessment per review ID. Each assessment has `review_id`, `fingerprint`, `rubric`, and the flattened rubric fields. All checks and `fact_correction` use JSON booleans. `critical` accepts `none`, `confirmed`, or `disputed`. `adoption` accepts `as is`, `edit`, or `rewrite`. `reason` is required.

Generate missing templates or apply saved assessments by running the following command offline. Then reopen Evaluation for updated metrics or Review queue for updated membership. The raw generation and judge records remain read-only in the desk.

```sh
python pace.py recompute --run-dir results/openai-benchmark-02
```

## Live commands

Create `.env` under the selected repository root and ensure it is locally ignored by Git, for example through the repository's local exclude file. Keep it out of Git and delivery artifacts. Supply the provider credential there or via the environment, which takes precedence. Put `OPENAI_API_KEY` in that file or set it in the process environment. The benchmark used the OpenAI profile in `openai.json`. Another compatible provider is available and was outside this comparison.

The benchmark reads labeled data from `data/dev.jsonl` and `data/golden.jsonl` by default. Use `--data-dir PATH` for a different directory and fresh run directories for live commands. The following commands can incur provider charges.

```sh
python pace.py serve --live --provider openai --config openai.json --env-file .env
python pace.py preflight --live --provider openai --config openai.json --env-file .env --budget-cny 22 --run-dir runs/openai-preflight-next
python pace.py evaluate --live --provider openai --config openai.json --env-file .env --budget-cny 22 --run-dir runs/openai-benchmark-next
```

Recorded usage and rates are available in `summary.json` and Evaluation. Missing cost measurements appear as unknown. Reproduce an evaluation with `recompute` and compare two recorded runs offline with the following command.

```sh
python pace.py compare --baseline results/openai-benchmark-02 --run-dir runs/openai-benchmark-next
```

## Separate judge check

See the [fixed test design](../data/judge-check.md) and [offline and live commands](../README.md#check-the-judge-without-an-api-key). The raw evidence and derived summaries for the first and second pass are separate. Offline replay uses the saved inputs without a key. Preserve new test versions and past results separately. Once a failure has informed a change to the judge, use that test for regression checks and create fresh unseen examples before assessing generalisation.
