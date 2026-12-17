# Pace evaluation

Run openai-pilot-01
Status complete
Scorer validation failed (public judge pairs)

- payout pending or failed
- transaction pending or failed
- disclosure pending or failed
- generic passed

- Generation coverage 12/12 attempted
- Generation valid 12, errors 0

## Schedule integrity

Status passed

Missing generations (0)

Missing judgements (0)

Generation errors (0)

Judgement errors (0)

## Usage

```json
{
  "preflight_generation": {
    "calls": 12,
    "ok": 12,
    "known_cost_cny": 0.04033610000000001,
    "unknown_cost": 0,
    "known_prompt_tokens": 3316,
    "known_completion_tokens": 1658,
    "unknown_tokens": 0,
    "elapsed_s": 39.28143360000104,
    "by_model": {
      "gpt-6-luna": {
        "calls": 6,
        "returned_models": {
          "gpt-6-luna": 6
        }
      },
      "gpt-5.4-mini-2026-03-17": {
        "calls": 6,
        "returned_models": {
          "gpt-5.4-mini-2026-03-17": 6
        }
      }
    }
  },
  "pilot_judge": {
    "calls": 8,
    "ok": 3,
    "known_cost_cny": 0.055034,
    "unknown_cost": 0,
    "known_prompt_tokens": 2497,
    "known_completion_tokens": 1073,
    "unknown_tokens": 0,
    "elapsed_s": 40.213956400053576,
    "by_model": {
      "gpt-6.1-terra": {
        "calls": 8,
        "returned_models": {
          "gpt-6.1-terra": 8
        }
      }
    }
  }
}
```

See summary.json for full metrics, evidence and paired results.
