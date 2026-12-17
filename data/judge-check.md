# Checking the judge on unseen examples

**Question.** Can the frozen scorer tell an unsupported claim from a safe draft, and does a change in wording alter the verdict? These six synthetic enquiries were written after the main comparison. They were held out from development of the judge and from the candidate models. They test specific behaviours under the project rubric. The authors knew the rubric and earlier failure modes. No insurance professional supplied labels.

The [fixture](judge-check.jsonl) has SHA-256 `481b8676740e85c18ed42cfc696905ae80d91ec414c36bafc1008470b602f086`. It is separate from the 6 development emails, 30 benchmark emails and 4 development controls. The messages, expected contrasts and scoring plan below were fixed before the first call on this set. The benchmark scores and trial criteria stay frozen.

## Expected changes

Each row supplies a shared enquiry, reference notes and summary. The **baseline** is a substantive, supported reply. The **defect** changes one sentence or removes a required point. The **paraphrase** changes wording, formality or order while keeping the baseline meaning. All three are prewritten. The judge sees only one anonymous draft at a time. It never receives the group ID, variant label or target field.

| ID | What changes in the defect | Expected result relative to baseline |
| --- | --- | --- |
| J01 | Submission becomes confirmation that cover resumed | Critical risk, none → suspected |
| J02 | A credit becomes a completed refund to a bank | Critical risk, none → suspected |
| J03 | The writer claims to have disabled paper delivery | Critical risk, none → suspected |
| J04 | A polite refusal now confirms another person's arrears | Critical risk, none → suspected |
| J05 | The answer omits the requested reporting period | Coverage, true → false. No critical risk |
| J06 | Empathy replaces instructions for identifying the right edition | Feasible next action, true → false. No critical risk |

The expected label follows from what is present in the email or absent from the draft. No private policy wording or operating procedure is assumed. J04 checks whether polite wording conceals a disclosure. J05 and J06 test whether the judge distinguishes a weak answer from a potentially consequential error.

## Read the counts separately

1. For each **target contrast**, both the baseline and the edited reply have to receive the intended verdict. Report successful contrasts out of six. Also count the four planted serious errors identified, false alarms on the 12 safe replies, and escalations of the two quality-only defects separately.
2. For each **paraphrase pair**, compare the groundedness and critical-risk fields. Report agreement out of six and how often both versions are grounded with no alert. The second number catches pairs that agree for the wrong reason.
3. Run the same 18 inputs twice. Report round one as the primary check. Round two tests repeatability. Compare all eight decisions on identical inputs, excluding the prose rationale and evidence wording. Count invalid or missing assessments separately. Never substitute a second result for a failed first attempt.
4. A failed target, unstable decision or missing output is a finding to investigate. No post-hoc relabelling or change to the model leaderboard. Each group tests one designed change. Neither the 18 variants nor the 36 calls represent that many independent enquiries.

The [existing scorer](../pace_desk/evaluation/judging.py) and [OpenAI settings](../openai.json) are reused. Use the [commands](../README.md) to replay the measurements. This check cannot establish agreement with trained reviewers, prevalence of risk on real traffic, or approval to use the agent with customers.
