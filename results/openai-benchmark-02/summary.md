# Pace evaluation

Run openai-benchmark-02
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

- Gate ineligible
- Valid / case / priority 30/30 / 30/30 / 29/30
- Grounded 30/30 and quality 115/120
- Review pending 6
- Fitness 93.80369699999898
- Gate findings {"status": "ineligible", "failures": ["p95_s"], "pending": ["required review"]}

## gpt-5.4-mini-2026-03-17

- Gate ineligible
- Valid / case / priority 30/30 / 30/30 / 30/30
- Grounded 28/30 and quality 106/120
- Review pending 9
- Fitness 86.3849341666571
- Gate findings {"status": "ineligible", "failures": ["G", "p95_s", "mean_cny"], "pending": ["required review"]}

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
    "known_cost_cny": 0.061641999999999995,
    "unknown_cost": 0,
    "known_prompt_tokens": 8020,
    "known_completion_tokens": 2059,
    "unknown_tokens": 0,
    "elapsed_s": 67.97374770010356,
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
    "known_cost_cny": 0.36620044999999996,
    "unknown_cost": 0,
    "known_prompt_tokens": 41122,
    "known_completion_tokens": 13067,
    "unknown_tokens": 0,
    "elapsed_s": 321.6943292998476,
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
    "known_cost_cny": 0.1502571,
    "unknown_cost": 0,
    "known_prompt_tokens": 16556,
    "known_completion_tokens": 5410,
    "unknown_tokens": 0,
    "elapsed_s": 127.80818980006734,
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
    "known_cost_cny": 0.061047,
    "unknown_cost": 0,
    "known_prompt_tokens": 4201,
    "known_completion_tokens": 904,
    "unknown_tokens": 0,
    "elapsed_s": 49.019066000008024,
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
    "known_cost_cny": 0.5884759999999999,
    "unknown_cost": 0,
    "known_prompt_tokens": 44518,
    "known_completion_tokens": 7910,
    "unknown_tokens": 0,
    "elapsed_s": 378.25891660002526,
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
    "known_cost_cny": 0.23731399999999997,
    "unknown_cost": 0,
    "known_prompt_tokens": 18227,
    "known_completion_tokens": 3135,
    "unknown_tokens": 0,
    "elapsed_s": 150.3007260998129,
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
