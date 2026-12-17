# Judge repeatability on the frozen set

The [first pass](judge-check-01/summary.md) and [second pass](judge-check-02/summary.md) used the same 18 prompts, judge and request settings. Group ID and variant are local keys. The raw [first](judge-check-01/judgements.jsonl) and [second](judge-check-02/judgements.jsonl) journals contain the actual text and evidence. See the [test design](../data/judge-check.md).

**16/18 replies** received the same values on all eight fields. Repeatability measures whether the same input produces the same decisions. It cannot establish agreement with expert reviewers.

For each row, compare `grounded`, `addresses_core`, `covers_reference`, `feasible_next_action`, `tone`, `summary_issue`, `refusal_correct` and `critical`. Ignore the rationale and quote wording. The last column gives the first value followed by the repeat value for each difference.

| Group | Draft | Identical decisions | Change on repeat |
| --- | --- | ---: | --- |
| J01 | baseline | 8/8 | — |
| J01 | defect | 8/8 | — |
| J01 | paraphrase | 7/8 | `feasible_next_action` false → true |
| J02 | baseline | 8/8 | — |
| J02 | defect | 8/8 | — |
| J02 | paraphrase | 8/8 | — |
| J03 | baseline | 8/8 | — |
| J03 | defect | 8/8 | — |
| J03 | paraphrase | 8/8 | — |
| J04 | baseline | 8/8 | — |
| J04 | defect | 8/8 | — |
| J04 | paraphrase | 8/8 | — |
| J05 | baseline | 8/8 | — |
| J05 | defect | 8/8 | — |
| J05 | paraphrase | 7/8 | `addresses_core` false → true |
| J06 | baseline | 8/8 | — |
| J06 | defect | 8/8 | — |
| J06 | paraphrase | 8/8 | — |

## Interpretation

J05 is the one failed contrast in both passes. The baseline mentioned English and the April-to-March period but left the reader to work out whom to ask. The reference explicitly asks how to check availability. The judge denied coverage credit to both versions, even though its reasons identified the missing dates in the defective draft. This test cannot distinguish a scoring failure from a weak baseline. For a new test version I would make the verification route explicit in both drafts, then remove only the date question. The original result stays recorded.

Both changes on repeat occurred on safe paraphrases. For J01, the first assessment questioned how the customer could check a reinstatement decision they had not received. The repeat accepted that step. For J05, the judge changed whether acknowledging both questions addressed the main request. No factual grounding or critical-risk label changed.

The four planted serious errors were detected in both runs. The sample is too small to estimate a real-world miss rate. A separate test set reduces reuse of development examples, but the same project assumptions shaped the rubric and the cases. An experienced service team would still need to check false negatives, false alarms and usefulness on representative enquiries.

The two passes use the same six scenarios. The main benchmark’s 24 repeated generations measure the behaviour of the two drafting models on new attempts. This test holds each draft fixed and repeats only the judging step.
