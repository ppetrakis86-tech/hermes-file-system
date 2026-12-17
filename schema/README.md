# HFS schema v3

The data model HFS is being rebuilt on. Two SQLite files, one owner: the bridge is the only process that opens them.

| File | Holds |
|---|---|
| `memory.sql` | Blocks, their links, the pin/resolution index, the recall journal and the learned retrieval state |
| `auth.sql` | Users, secrets and the write audit, kept apart so a memory export or demo copy never carries credentials |

Run the checks (standard library only):

```
python test_schema.py
```

## Design decisions

1. **SQLite is the source of truth.** The vector index (ChromaDB, one collection per embedder) keeps only embeddings and filter fields, and is rebuilt from `block`. Conversation memory has no other copy, so a change of embedder must never lose it. The knowledge vault is still written as markdown and imported.
2. **Auth lives in its own file** (see above).
3. **Structural links and learned edges are separate tables.** `link` holds facts written by code (`summarizes`, `refs`, `continues`, `split_from`, `promoted_to`); they never decay. `edge` is the night graph: weighted, decayed, with the model's and the human's judgements counted apart. Learning can be reset without losing structure, and feedback never writes facts.
4. **Every block carries the date range of the event** (`date_from`, `date_to`), not the date a night run touched it. Summaries keep the span they cover, so time questions still work on old material.
5. **Names are data.** Drawers (who a block belongs to), agents, roles, universes and tags are vocabulary tables filled per install, so the access matrix is rows, not code.

## How the pieces fit

- **Day collects, night judges.** During a conversation the bridge writes only to the journal (`recall`, `recall_item`) and to the pin index. The night run reads the unprocessed journal and updates `cad_fb`, `edge` and `block_stat`. Nothing learned changes mid-conversation.
- **Visibility** is one query: the human's role may read the drawer, the asking agent may read the drawer, and for own-only drawers the chat is the user's. See `VISIBLE` in `test_schema.py`.
- **Emotion tags** stay inline in the block text, where the model wrote them. `pin` indexes every level 4 and 5 tag and every pin, so "has this ever made you angry?" and "did anything notable happen yesterday?" are table lookups instead of similarity searches. Level 5 rows are resolved only by the user.
- **Nothing is deleted** in normal operation (`active = 0`). Deletes cascade per row; deleting one block never clears another block's learning.
- **Guards in the database:** dates must be `YYYY-MM-DD`; a conversation block in an agent's drawer needs an owner; at most 4 tags, from the vocabulary; only the 10 emotions; model verdicts only `used`, `partial` or `waste`.

Status: draft v3, 2026-12-17. The bridge and vector index that use it come next.
