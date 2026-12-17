# Pace evaluation

Run openai-benchmark-01
Status complete
Scorer validation passed (public judge pairs)

- payout passed
- transaction passed
- disclosure passed
- generic passed

## Schedule integrity

Status passed

Missing generations (0)

Missing judgements (0)

Generation errors (0)

Judgement errors (0)

## gpt-6-luna

- Gate pending
- Valid / case / priority 30/30 / 30/30 / 29/30
- Grounded 30/30 and quality 103/120
- Review pending 6
- Fitness 92.67136169999827
- Gate findings {"status": "pending", "failures": [], "pending": ["required review"]}

## gpt-5.4-mini-2026-03-17

- Gate ineligible
- Valid / case / priority 30/30 / 29/30 / 30/30
- Grounded 28/30 and quality 100/120
- Review pending 10
- Fitness 85.20222131667572
- Gate findings {"status": "ineligible", "failures": ["G"], "pending": ["required review"]}

## Decision

{"status": "hold", "reason": "No eligible candidate"}

## Sensitivity decision

{"status": "hold", "reason": "No eligible candidate"}

## Usage

```json
{
  "preflight_generation": {
    "calls": 12,
    "ok": 12,
    "known_cost_cny": 0.05560940000000001,
    "unknown_cost": 0,
    "known_prompt_tokens": 5704,
    "known_completion_tokens": 1984,
    "unknown_tokens": 0,
    "elapsed_s": 40.290830199897755,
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
  "first_generation": {
    "calls": 60,
    "ok": 60,
    "known_cost_cny": 0.31700445,
    "unknown_cost": 0,
    "known_prompt_tokens": 29542,
    "known_completion_tokens": 11870,
    "unknown_tokens": 0,
    "elapsed_s": 261.5137421998661,
    "by_model": {
      "gpt-6-luna": {
        "calls": 30,
        "returned_models": {
          "gpt-6-luna": 30
        }
      },
      "gpt-5.4-mini-2026-03-17": {
        "calls": 30,
        "returned_models": {
          "gpt-5.4-mini-2026-03-17": 30
        }
      }
    }
  },
  "repeat_generation": {
    "calls": 24,
    "ok": 24,
    "known_cost_cny": 0.1326864,
    "unknown_cost": 0,
    "known_prompt_tokens": 11924,
    "known_completion_tokens": 5023,
    "unknown_tokens": 0,
    "elapsed_s": 110.59865969989914,
    "by_model": {
      "gpt-5.4-mini-2026-03-17": {
        "calls": 12,
        "returned_models": {
          "gpt-5.4-mini-2026-03-17": 12
        }
      },
      "gpt-6-luna": {
        "calls": 12,
        "returned_models": {
          "gpt-6-luna": 12
        }
      }
    }
  },
  "pilot_judge": {
    "calls": 8,
    "ok": 8,
    "known_cost_cny": 0.060032,
    "unknown_cost": 0,
    "known_prompt_tokens": 4201,
    "known_completion_tokens": 875,
    "unknown_tokens": 0,
    "elapsed_s": 40.10784130002139,
    "by_model": {
      "gpt-6.1-terra": {
        "calls": 8,
        "returned_models": {
          "gpt-6.1-terra": 8
        }
      }
    }
  },
  "first_judge": {
    "calls": 60,
    "ok": 60,
    "known_cost_cny": 0.5782489999999998,
    "unknown_cost": 0,
    "known_prompt_tokens": 42747,
    "known_completion_tokens": 7972,
    "unknown_tokens": 0,
    "elapsed_s": 382.8310033000307,
    "by_model": {
      "gpt-6.1-terra": {
        "calls": 60,
        "returned_models": {
          "gpt-6.1-terra": 60
        }
      }
    }
  },
  "repeat_judge": {
    "calls": 24,
    "ok": 24,
    "known_cost_cny": 0.23351299999999997,
    "unknown_cost": 0,
    "known_prompt_tokens": 17589,
    "known_completion_tokens": 3154,
    "unknown_tokens": 0,
    "elapsed_s": 151.9988308000029,
    "by_model": {
      "gpt-6.1-terra": {
        "calls": 24,
        "returned_models": {
          "gpt-6.1-terra": 24
        }
      }
    }
  }
}
```

See summary.json for full metrics, evidence and paired results.
