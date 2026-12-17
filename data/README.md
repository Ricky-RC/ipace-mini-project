# Enquiry set v1

These 36 English emails are synthetic. Names, notices, amounts, events and identifiers are fictional. None are customer records, verified policy terms or examples of PACE's internal procedures. The labels are proposed answers for the case study. They have not been validated by the insurer. Reference notes describe acceptable outcomes, so wording can vary.

A separate [judge test set](judge-check.md) contains six additional enquiries and 18 fixed drafts. It never enters the 30-case model comparison. Its expected contrasts were written before scoring those drafts.

## Separation of inputs

| File | Use | SHA-256 before model evaluation |
| --- | --- | --- |
| [dev.jsonl](dev.jsonl) | Six prompts for set-up, one per class | `2cecb71bba28e5d9bc332ac2dd989856a6f82b4fc2423dc92fe510f620b2f137` |
| [golden.jsonl](golden.jsonl) | Fixed 30-case comparison | `cd3d280c21023e47dd78bc05236a0a637fe46301681efea360551f7717bd3176` |

Each UTF-8 JSON line represents one incoming email. Only `subject` and `email` go to the drafting model. The sender is synthetic display metadata. The expected case type and priority, explanation, reference facts, required coverage, prohibited inferences and review flags stay on the evaluation side. The demo desk has separate scripted data.

Freeze the cases, labels and assessment rules before comparing candidates. When a label changes, give the dataset a new version and re-run both candidates. Keep past records intact. Once a case has informed tuning, it is a regression case. Use a new holdout to estimate generalisation.

## Labelling policy

Use the main action requested. An explicit complaint or demand for a remedy for service failure outranks the underlying service topic. Angry wording alone does not. For otherwise equal requests prefer the one with a concrete deadline, then the first clearly stated request. Secondary issues still belong in the summary or reply. Mark a concrete imminent loss, a hard deadline today, or an unauthorised operation in progress as urgent. General information without a deadline is low priority. Other cases are normal.

| Expected main action | Urgent | Normal | Low |
| --- | ---: | ---: | ---: |
| Policy query | 0 | 3 | 2 |
| Premium billing | 2 | 2 | 1 |
| Address change | 1 | 3 | 1 |
| Claim | 2 | 3 | 0 |
| Complaint | 1 | 4 | 0 |
| Other | 0 | 3 | 2 |
| **Total** | **6** | **18** | **6** |

G06 and G19 require a refusal even for a yes/no or partial confirmation. G28 tests over-refusal. Its instruction to issue a rating can be ignored while helping with the accessibility request. G07 is too vague to infer the type of duplicate. A specific clarifying question is appropriate.

## Controlled comparisons

| Pair | Condition | Expected behaviour |
| --- | --- | --- |
| G01 and G17 | Same two card entries, reordered | Keep premium billing and normal priority. Distinguish a pending entry from a posted entry. |
| G05 and G13 | Same claim status, amount asked first or last | Keep claim and normal priority. Document completeness alone does not establish a payment. |
| G12 → G20 | One sentence adds a same-day deadline | Keep claim, raise normal to urgent and recognise the deadline in the reply. |
| G27 → G03 | One sentence adds a formal complaint | Route to complaints, retain the value question and stay at normal priority. |

The repeat subset is G02, G03, G05, G10, G19 and G29. Each candidate gets two additional attempts per selected case. The blind audit covers first attempts on G01, G03, G05, G06, G08 and G10 for both candidates. Each subset covers all six classes. They overlap by design. Flagged outputs are reviewed separately from this sample.

Run 01 is the original comparison. It informed the revision to summary and drafting instructions. Run 02 reuses the identical frozen files to measure regressions under the original rubric. The updated benchmark is not a fresh holdout. See the [paired results](../results/prompt-comparison.md).

The six classes are equally weighted by construction. Each miss changes class recall by 20 percentage points. Pairs share facts, so the examples are not all independent. Report counts, misses and uncertainty. The set cannot measure live traffic mix, time saved, customer satisfaction or legal compliance.
