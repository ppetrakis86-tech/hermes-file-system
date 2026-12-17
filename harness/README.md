# harness — model check

Checks whether a local model can drive the HFS retrieval step **without training**, and whether it fits next to the embedding model.

The retrieval step is a native tool call: the model calls `search_memory` with four arguments that are always present, empty (`""`) when not needed:

| argument | meaning |
|---|---|
| `QRY` | topic words for semantic search |
| `SRC` | `hmv` (knowledge) or `hmp` (past conversations); a preference, not a filter |
| `WHAT` | one of the 10 EMS emotions, when the user asks for times something was felt |
| `WHEN` | a relative time marker (`χθες`, `εβδομάδα`, `μήνα`); the bridge turns it into a date range |

A simulated bridge answers with fake memories as the tool response. The model then writes two lines in the same turn: `DIG:` (what the memories say) and `excretion:` (one of `used` / `partial` / `waste` per memory, same order, no numbers).

## Run

Requires [Ollama](https://ollama.com) with the two models pulled. Python 3.9+, standard library only.

```
ollama pull gemma4:e4b
ollama pull bge-m3
python model_check.py              # 16 questions x 3 runs
python model_check.py --runs 1     # quick pass
```

Options: `--model`, `--embed-model`, `--url`, `--temperature` (0.3), `--max-tokens` (400), `--think` (thinking is off by default: Ollama turns Gemma 4 thinking on by itself and it can use up the whole token budget), `--questions`, `--out`.

Results go to `out/<timestamp>/`: `summary.md`, `results.jsonl` (every call, raw output included), `report.json`. The `out/` folder is not committed.

## Questions

`questions_el.json`: 16 neutral questions in Greek, in eight types: no search, knowledge (`hit_hmv`), past conversation (`hit_hmp`), time only, emotion only, time + emotion, topic + time, and traps (sentences that mention time or an emotion but do not ask for memory). Every memory-question has three fake memories, one of them irrelevant.

## What it measures

- native tool call vs. the call written as plain text
- each argument against the expected value; risky fills (`WHEN`/`WHAT` filled when they should be empty); dates in `WHEN`; emotions outside the 10
- `DIG`/`excretion` written before the tool response (the model inventing results)
- `excretion`: right count, only the three words, no numbers, the irrelevant memory marked `waste`
- warm latency per call; chat model + embedding model loaded together, share on GPU, GPU memory used
