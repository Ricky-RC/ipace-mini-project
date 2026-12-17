# Pace evaluation

Run openai-pilot-02
Status complete
Scorer validation passed (public judge pairs)

- payout passed
- transaction passed
- disclosure passed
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
    "known_cost_cny": 0.05557440000000001,
    "unknown_cost": 0,
    "known_prompt_tokens": 5704,
    "known_completion_tokens": 1974,
    "unknown_tokens": 0,
    "elapsed_s": 57.053531900106464,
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
    "ok": 8,
    "known_cost_cny": 0.060312000000000004,
    "unknown_cost": 0,
    "known_prompt_tokens": 4201,
    "known_completion_tokens": 883,
    "unknown_tokens": 0,
    "elapsed_s": 44.88480359996902,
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
