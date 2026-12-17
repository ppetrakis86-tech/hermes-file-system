# Hermes File System (HFS)

**A continuous, live memory system for local AI models, with emotional weighting and learned forgetting.**

HFS started as the memory layer of a private model project (a fine-tuned Gemma model) and became its own project on 2026-10-26. It is model-agnostic: any model that drives it needs only light training on the tag format. Since 2026-12-17 it is being rebuilt from the ground up, one subsystem at a time, tested on an off-the-shelf local model (`gemma4:e4b` via Ollama) with no fine-tuning.

> Most of the design documents and experiment logs in this repository are written in **Greek**. This README is the English entry point.
>
> **Placeholders.** Some documents were written alongside private projects. Their names are replaced: `[private model]` is the private model HFS was first built for, `[private world lore]`, `[lore name]` and `[lore name, long]` stand for names from a private fictional world used as test material. In code and tags the model is written as `model` (e.g. `<model:joy:2>`).

---

## Thesis

- **Live memory, not plain RAG.** Memory is written during the conversation and reorganised at night.
- **Selective forgetting is a feature.** The success criterion is that low-weight blocks are forgotten correctly. That is what separates HFS from a vector store.
- **Emotion as compression, not as a claim of consciousness.** An emotion tag is a compressed memory signal: it spares the model from re-inferring tone and intent every time it re-reads a block.
- **Day collects, night judges.** During the day HFS only collects; a night cycle scores, merges and cleans ("sleep turns learning into memory").
- **One source of truth per decision.** Everything else keeps a pointer.

## Architecture at a glance

| Subsystem | What it does | Status (2026-12-16) | Docs |
|---|---|---|---|
| **HMP** (Hermes Memory Protocol) | Live pipeline: raw (60 slots) → summary (120) → compressed (20) → archived | Designed | [architecture](docs/architecture/HFS_architecture_v0.1.md) §2 |
| **HMV** (Hermes Memory Vault) | Curated knowledge RAG | Designed | architecture §5 |
| **EMS** (Emotional Memory System) | `<who:emotion:level>` tags, per-stage scales and caps | v0.5, locked | [EMS v0.5](docs/architecture/EMS_emotional-tagging_v0.5.md) |
| **CAD** (Cause and Decay) | Relevance feedback per (word → block) pair: learns fast, decays with disuse, keeps room for exploration | In sandbox testing | [CAD v0.1](docs/architecture/CAD_cause-and-decay_v0.1.md) |
| **HSP** (Hippocampal Sleep Processing) | Night cycle: adjacency graph of block IDs, edge counters, merge/promotion to HMV | Architecture; partially exercised in the CAD sandbox | [hsp-state](docs/subsystems/hsp-state.md) |
| **Bridge** | Code between the model and HFS: auth, filters, cascading retrieval, block schema | v0.2 | [Bridge v0.2](docs/architecture/Bridge_v0.2.md), [bridge-state](docs/subsystems/bridge-state.md) |
| Pin / resolution index | SQLite table of every level-4/5 tag and pin | Designed | [pin-resolution-index](docs/subsystems/pin-resolution-index.md) |
| QA chain links | One QA = one block, `chain_id` + `chain_pos` | Designed; first sandbox test 2026-12-16 | [qa-links-chain](docs/subsystems/qa-links-chain.md) |
| Consolidation HMP → HMV | Episodic → semantic promotion in the night script | Designed (now part of HSP) | [consolidation](docs/subsystems/consolidation.md) |
| HDM (Dreamweaver), Imagination, Image Vault | Dreams and images | Shelved | architecture §4, §6 |

Full map: [docs/subsystems/map.md](docs/subsystems/map.md).

## Emotional tagging (EMS v0.5)

```
<model:joy:2>Γεια! Τι τρέχει;</model:joy:🙂>
```

(Greek for "Hi! What's up?", tagged as joy, level 2.)

- Scale per stage: raw 1–5 → summary 1,3,4,5 → compressed 3,5 → archived (text only). Even levels are open questions that the night batch resolves.
- Caps: 5 for love / anger / joy / sadness / trust; 3 for nostalgia / confusion / surprise / disgust / fear (fear can reach 5 through repetition).
- Compression needs an LLM, not rules.

## Experiments

All retrieval work happens in a local sandbox, outside the model, with `bge-m3` embeddings served locally by Ollama. The sandbox and its test data are not published yet: a demo version with neutral example data will be added later.

| Run | Date | Question | Outcome |
|---|---|---|---|
| CAD phase 1–2 | Oct 2026 | Does feedback make the next retrieval better? | Fewer irrelevant blocks in phase 2; a later review found the −19% figure not proven |
| Phase 2.5 | Nov 2026 | Larger corpus (52 blocks), dense/sparse scenarios, held-out probes | Test bed for the runs below |
| gelu06 | 2026-11-30 | GELU-shaped "boredom" penalty for exploration | The shape does not help; the cap breaks exploration. Abandoned |
| gelu09 | 2026-11-30 | Sweep of x for the hybrid gate; decoupling the rival race | Window x ≈ 6–10, not locked |
| chains11 | 2026-12-16 | Do QA chains fit CAD + HSP? | Chain coverage ×2 with no lost correct blocks, but blind expansion also multiplies irrelevant ones. Proposal: per-probe cap + expansion gate |

Reviews of these runs are in [reports/](reports/) (Greek).

## Repository layout

```
LOG.md               work log: decisions, changes, findings (Greek, newest first)
docs/architecture/   core design documents (HFS, EMS, CAD, Bridge)
docs/subsystems/     state notes per subsystem + the map
docs/legacy/         the June 2026 design doc, block spec and analyzer prompt
reports/             review reports of the experiments
```

## Stack

- Local models via Ollama; `bge-m3` embeddings
- ChromaDB (semantic), SQLite `hfs.db` (pin index, edges, tag logger)
- Python sandbox for retrieval experiments (demo coming)

## License

- **Code:** Apache License 2.0 ([LICENSE](LICENSE)).
- **Documentation, design documents and reports:** CC BY 4.0 ([LICENSE-DOCS.md](LICENSE-DOCS.md)).
- Redistributions and derivative works must keep the [NOTICE](NOTICE) file (Apache 2.0, section 4(d)).

## How to credit

If you use HFS, its code or its ideas (CAD, EMS, HSP, the HMP pipeline), please credit:

> Petros Petrakis, *Hermes File System (HFS)*, 2026. https://github.com/ppetrakis86-tech/hermes-file-system

GitHub's **Cite this repository** button gives the same in APA and BibTeX ([CITATION.cff](CITATION.cff)).

Part of the [ΣυνΑΙσθήματα](https://github.com/ppetrakis86-tech/SynAIsthimata) research project.

*Petros Petrakis, 2026*
