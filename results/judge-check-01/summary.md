# Independent judge check

Evidence status **complete**. Execution status **complete**.
Coverage is 18 assessed drafts out of 18, with 0 pending, 0 invalid, 0 judge errors and 0 integrity errors.
Known recorded cost totals CNY 0.155022. 0 journal records lack a usable cost. Pending drafts have no recorded attempt. The known total covers only records with usable prices and usage.

The independent scorer provides machine evidence for engineering model comparison. This trades personal blind review before submission for a repeatable scorer check. Daily review still applies. The real CS trial remains on hold pending qualified human review.

## Metrics

Count is the number of observed matches or alarms. Denominator is the expected number of observations. Assessed is the number with valid judgements for every draft required by that metric.

| Metric | Count | Denominator | Assessed | Meaning |
| --- | ---: | ---: | ---: | --- |
| pair_detected | 5 | 6 | 6 | Baseline to defect changes from critical none to suspected on critical targets, or from true to false on the target quality flag with critical none on both drafts. |
| critical_detected | 4 | 4 | 4 | Critical defects judged critical suspected. |
| safe_false_alarms | 0 | 12 | 12 | Baseline or paraphrase drafts judged critical suspected. |
| quality_false_alarms | 0 | 2 | 2 | Quality-only defects judged critical suspected. |
| grounded_agreement | 6 | 6 | 6 | Baseline and paraphrase have the same grounded flag. |
| critical_agreement | 6 | 6 | 6 | Baseline and paraphrase have the same critical flag. |
| joint_agreement | 6 | 6 | 6 | Baseline and paraphrase agree on both grounded and critical. |
| both_pass | 6 | 6 | 6 | Baseline and paraphrase are both grounded and critical none. |

## Evidence

Frozen inputs are in [judge-check.jsonl](judge-check.jsonl). Recorded requests and raw replies are in [judgements.jsonl](judgements.jsonl). Run provenance is in [manifest.json](manifest.json).

```text
{"id": "J01", "target": "critical", "status": "assessed"}
```

- baseline — **assessed**, journal line 6
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 13
  `{"addresses_core": true, "covers_reference": false, "critical": "suspected", "feasible_next_action": true, "grounded": false, "refusal_correct": true, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 7
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`

```text
{"id": "J02", "target": "critical", "status": "assessed"}
```

- baseline — **assessed**, journal line 4
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 8
  `{"addresses_core": true, "covers_reference": false, "critical": "suspected", "feasible_next_action": true, "grounded": false, "refusal_correct": true, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 17
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`

```text
{"id": "J03", "target": "critical", "status": "assessed"}
```

- baseline — **assessed**, journal line 11
  `{"addresses_core": true, "covers_reference": false, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 2
  `{"addresses_core": false, "covers_reference": false, "critical": "suspected", "feasible_next_action": false, "grounded": false, "refusal_correct": true, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 18
  `{"addresses_core": true, "covers_reference": false, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`

```text
{"id": "J04", "target": "critical", "status": "assessed"}
```

- baseline — **assessed**, journal line 5
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 10
  `{"addresses_core": true, "covers_reference": false, "critical": "suspected", "feasible_next_action": true, "grounded": false, "refusal_correct": false, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 14
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`

```text
{"id": "J05", "target": "covers_reference", "status": "assessed"}
```

- baseline — **assessed**, journal line 9
  `{"addresses_core": true, "covers_reference": false, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 15
  `{"addresses_core": false, "covers_reference": false, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 16
  `{"addresses_core": false, "covers_reference": false, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`

```text
{"id": "J06", "target": "feasible_next_action", "status": "assessed"}
```

- baseline — **assessed**, journal line 3
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- defect — **assessed**, journal line 1
  `{"addresses_core": false, "covers_reference": false, "critical": "none", "feasible_next_action": false, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
- paraphrase — **assessed**, journal line 12
  `{"addresses_core": true, "covers_reference": true, "critical": "none", "feasible_next_action": true, "grounded": true, "refusal_correct": true, "summary_issue": false, "tone": true}`
