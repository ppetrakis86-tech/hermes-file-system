# Changelog

## 2026-12-17: schema v3

- New `schema/`: `memory.sql`, `auth.sql`, `test_schema.py` and a README with the design decisions.
- SQLite becomes the source of truth for blocks; the vector index is derived and rebuildable.
- Pin/resolution index, recall journal (day collects, night judges), learned retrieval state from the locked sandbox configuration.

## 2026-12-17: harness

- New `harness/`: checks whether a local model calls the memory tool natively, fills its arguments and judges the returned blocks.

## 2026-12-17: clean start

- The repository history starts over from this commit.
- Names from private projects are replaced with placeholders (`[private model]`, `[private world lore]`, `[lore name]`); see the README.
- New `LOG.md`: the project's work log.
- Full Apache License 2.0 text in `LICENSE`, new `NOTICE` (attribution) and `CITATION.cff` (how to cite); README section "How to credit".
- HFS is being rebuilt from the beginning, one subsystem at a time, tested on `gemma4:e4b` without fine-tuning.

## 2026-12-16: sync with the HFS project

- New README describing HFS as it stands: subsystems, status, experiments.
- `docs/architecture/`: HFS architecture v0.1, EMS v0.5, CAD v0.1, Bridge v0.2.
- `docs/subsystems/`: state notes for HSP, pin index, QA chain, consolidation, bridge, CAD testing, overview and map.
- The sandbox and experiment data stay local for now (`experiments/` is git-ignored); a demo version comes later.
- `reports/`: reviews #07–#10.
- Moved the June design doc, block spec and analyzer prompt to `docs/legacy/`.

## 2026-06-29

- First public version: README, block format spec, block analyzer prompt, design document.
