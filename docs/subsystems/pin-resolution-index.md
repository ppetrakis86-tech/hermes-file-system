## What it is (idea 11/09, Petros)

- [stated] A separate SQLite table (in `hfs.db`, alongside the unknown-tag logger) holding every `4`/`5` emotion tag and every `pin` [private model] produces, written at the moment of production
- [stated] Each row links to the source block via `block_id` — the row doesn't need to store the topic, the block already says it
- [stated] It is a derivative index, not a second source of truth, and never enters semantic retrieval as blocks

## Why it ties three orphans together

- [stated] `pin` existed since v0.4 with no function beyond `+1 level`; `resolution` was a dead letter (level 5 "immutable without explicit resolution" — but resolution applied to what?); `repetition_factor` required scanning. All three lacked the same thing: a place where something can sit pending and be seen
- [stated] With the index: repetition becomes a lookup instead of a scan; pin becomes "what [private model] declares must not be lost"; resolution becomes one row leaving a table
- [stated] The index is the registry of the `case_id`s already specified for unresolved level-5 negatives

## The "general time" problem — third retrieval type

- [stated] Questions like "have I ever upset you?" were classified `no_search` because HFS does semantics, not scanning — that was correct only because no table existed
- [stated] A table can be scanned: `WHERE emotion=sadness AND level>=4`. So retrieval has three types, not two: semantic (ChromaDB) · table (this index) · UI
- [stated] The level scale does the filtering for free — if it wasn't worth a 4, it isn't carried as "a time you upset me"
- [stated] Consequence for the dataset: rule A3 ("overview → not hit") was written assuming no table; some of the ~200 reclassified entries become answerable again, but via a different tool — they need their own cat1, not `hit`
- [stated] Probably outside Cycle 1 (new capability, not calibration), but writing the table can start now — otherwise the query launches against an empty history

## Resolution mechanics — decided 11/09

- [stated] Option A chosen over rewriting the block: the level drops, the text stays. Nothing is added to the old block — writing "this was resolved" into a past QA would put future knowledge into past text (same failure mode as the HIV/"I reconsidered" incident)
- [stated] The apology is a real turn: it becomes its own block on its own, and the compressor sees the chain via existing `refs`. Writing it twice would create two versions of one event
- [stated] Resolved 5 lands on **3**, not on plain text — the apology defuses the event, it doesn't delete it; and 3 is a valid value at every stage, so nothing breaks. Decay handles it from there without a new decision
- [stated] Level 5 resolution is the user's action (otherwise "immutable" means nothing). [private model] does not clear her own 5s
- [stated] Explicit goal: [private model] is not built to hold grudges — but the unresolved-forever mechanism stays, so that an apology means something when it comes
- [stated] `sender:anonymous` remains the exception (Rule 13): no open accounts from strangers

## The level-4 trap and its fix

- [stated] Problem Petros spotted: 4 passes intact through summary and is judged at compression. If only 5s enter the table, a 4 can be promoted to 5 and enter already-unresolved, having never had a cheap chance to resolve — unresolved-forever starts retroactively
- [stated] Fix: 4s DO enter the table, but as **candidates**, not open accounts. They don't show up in "have I ever upset you?"; they exist so they can be resolved before promotion
- [stated] Rows are NOT deleted at the moment of resolution — they are marked `resolved` and stay until compression. The flag is an **input** to the compressor's judgement, not its outcome: open → judge "3 or 5?"; resolved → the answer is already 3, execute
- [stated] Deletion happens at compression, after the judgement — matching the system's rhythm: day = collection only, night = judgement and cleanup
- [stated] Side benefit: a row marked resolved that reappears before compression means "resolved in words, not in practice" — information that is lost entirely today
- [stated] Second side benefit: since [private model] avoids 5 and inflates 4, the table's 4:5 ratio becomes the measuring instrument for the inflation check whose threshold was left open

## Archive merge — rows stay, blocks merge (11/09, thought not decision)

- [stated] Old idea revived: archived blocks on the same topic should merge instead of piling up duplicates. It was impractical because it meant comparing everything to everything; with the index it becomes filter-first-fetch-after — compare the few rows that already look alike, then pull only those blocks
- [stated] Critical constraint: the **block** merges, the **rows do not**. Merging rows would destroy the repetition signal. Frequency lives in the row count, not in the text
- [stated] Keeping separate rows also keeps separate dates — "this came up in July and again in September" is something a merged block cannot say, since text carries no time
- [stated] "Matching" is still semantic, just over a tiny set — the index doesn't remove embeddings, it removes scale

## Obsession — a pattern the rows make visible

- [stated] Five times open = persistent topic (caught by `repetition_factor`). Five times opened-and-closed = obsession — caught by nothing today, because each resolution erases its own trace
- [stated] With rows persisting, the cycle becomes visible, and it inverts the reading: a resolved 4 normally means "settled"; the fifth in a row means the opposite — the resolution didn't hold
- [stated] Same family as earned weight (`fear`): "came back although it had been resolved" is a stronger signal than "came back"
- [stated] This describes the user, not the event — signal for Petros, not for scoring. [private model] needn't draw conclusions from it; it's enough that she doesn't forget it has happened before

## Two tables, one file — and the archive connection (thought, not decision)

- [stated] Idea: the archive could itself be rows-plus-links rather than blocks — event, date, `block_id`, resolved flag. The row is the cue, the block is the unfolding: you don't recall it alone, something reminds you, then the content comes. That is the two halves of remote memory, not two systems
- [stated] This would fix a known dead end: archived text may never score above 40, so the linguistic gate could be dead on arrival; a date-indexed table doesn't depend on score at all
- [stated] But: same schema, opposite lifecycle. The 4/5 table holds **pending items** (rows exist in order to leave); an archive table holds **history** (rows never leave). Two tables, not one with a flag — what differs isn't the trigger, it's whether deletion is success or loss
- [stated] Date must be the event's, not the archiving run's — and this fixes another known break: summaries lose their dates as they compress, so time filters fail silently on exactly the old material you'd ask about
- [stated] "The UI detects the date" — no. That is Call 1 in JavaScript again. "Yesterday" → `2026-09-10` belongs in the bridge; this is the already-sketched `TIME` field idea ([private model] says "yesterday", the bridge translates), which doesn't break parity since [private model] never needs a date

## Time queries — solved by reframing

- [stated] "What did we talk about yesterday?" was never unanswerable, it was badly posed: nobody wants the whole day, they want "did anything notable happen yesterday?" — which is `WHERE date = yesterday` over a table that is naturally small (only 4s, 5s and pins)
- [stated] Matches the human mimicry: you don't replay yesterday serially, you recall whether something happened. "Nothing particular" is a correct answer, not a retrieval failure
- [stated] So one `WHERE` serves two axes that both broke for the same reason (asking a similarity engine to scan): time ("anything important yesterday?") and emotion ("have I ever upset you?")
- [stated] Activation should follow the archive's linguistic-gate pattern — a marker in the QRY changes bridge behaviour, [private model] doesn't "pick a tool". Open: table results have no score, so they can't join the same ranking — either a separate section in the DIG, or they replace the semantic pass when the gate opens

## ⚠ Superseded 08/10 — read this first

- [stated] The `assoc` sections below are HISTORY. The Call 1 output schema now lives only in the doc «Αποφάσεις Call 1» (https://claude.ai/code/artifact/d1a628e9-4d91-4542-8f4f-46cf37f34b1c). Where the lines below disagree, the doc wins
- [stated] Settled there: two fields `WHEN` / `WHAT`, not one `assoc` (#16) · all fields always present, empty when unused (#15) · QRY carries only the topic, WHEN/WHAT the axes; a question with only an axis has empty QRY (#18) · the tool does the searches (#18) · the "now or [private model]" question is gone — [private model] handles the whole system (#14)
- [stated] Changed: [private model] DOES see time and date — the bridge puts them in the context of every entry (tab 2, Π6). WHEN still stays a relative marker; the bridge always does the conversion (Π7). So the lines below saying "[private model] has no clock" are obsolete
- [stated] The `TIME` field idea is resolved by `WHEN`

## How [private model] queries the table — `assoc` (decided 11/09)

- [stated] [private model] does not "ask the table" and does not pick a tool. She emits an association signal drawn from context — same principle as the archive's linguistic gate: she tries to remember, and the attempt is the signal
- [stated] Petros's naming: «συνειρμός» — `assoc:anger`, `assoc:sadness`, `assoc:χθες` / `προχθές` / a specific date, week, month
- [stated] Form: a **second parameter on the existing tool call**, not a tag inside QRY and not a second tool. A tag inside QRY would pollute the embedding and need regex stripping that fails silently; a second tool is impossible — Test B showed 0/3 on multi-call, one call per turn
- [stated] Shape: `query` (clean, goes to bge-m3) · `source` · `assoc`
- [stated] Empty is `""`, never a guard word like `no`/`none`. A word has variants the 4B will invent (evidence: open emotion vocabulary produced `playful`, `puzzled`, `greeting`, `task`); `""` has none. The bridge checks `if (!assoc)` — one branch, a plain else. Asymmetric risk: a missed `assoc` loses one retrieval, a mistyped guard word sends the bridge hunting the table for the word "όχι" and returns garbage with no signal
- [stated] The field is ALWAYS present, empty in the large majority — same parity rule as `[profile]`: what isn't in every training entry can't appear at inference
- [stated] Useful side effect: the fill rate becomes the measurement. `assoc` appearing where it isn't needed = over-triggering; never appearing = dead channel. Same logic as the `?` channel
- [stated] Examples: «Τι είπαμε χθες;» → `assoc: "χθες"` · «Ο [lore name] έχει πατέρα;» → `assoc: ""` (plain hit, no time or emotion axis)
- [stated] [private model] has no clock — she can write relative markers ("χθες", "πριν έναν μήνα") but not absolute dates unless the user said one. Translation to `2026-09-10` belongs in the bridge (the already-sketched `TIME` field); parity holds since [private model] never needs to know a date
- [stated] Timing problem: this changes `SYSTEM_CALL1`, which is locked — change = retrain. So either it goes in now, before the ~300 entries are written, or it waits for [private model]. Claude's view (not yet Petros's decision): put it in now but empty in the vast majority — enough entries for parity and to keep the channel alive, too few to blur Cycle 1's three measurements. Same call as was made for the archive recall markers ("few entries, but mandatory")
- [stated] Open: one `assoc` field or two? `anger` and `χθες` are different axes (emotion vs time) — one field is simpler but the bridge must guess which is which; two are explicit but add a field to the schema

## Two `assoc` fields, and the time table (13/09)

- [stated] Two separate fields, not one: `anger` goes to `WHERE emotion=`, `χθες` goes to `WHERE date=` after translation — different columns, different paths. With one field the bridge would have to guess, and a word that is neither an emotion nor a time marker would fall silently into nothing (same failure mode as the `no` guard word)
- [stated] Both can be filled together: «με είχες θυμώσει πριν έναν μήνα;» = time marker + emotion. One field cannot express that at all
- [stated] Cost is one more always-present empty field — the cheap kind of cost; guessing is the expensive kind
- [stated] Field names not settled (`when`/`what` is a first thought, not a decision)
- [stated] Dataset rule: [private model] writes the time marker **relatively** ("χθες", "πριν έναν μήνα"), never absolutely. If some entries carry `12/09/2026`, she learns she knows dates and will invent them. Exception: when the user gave the date
- [stated] Translation lives in the **bridge**, not the UI — the UI isn't the only client (night/morning scripts, compressor never touch a browser), the browser's clock may differ from the server's, and it's one line either way. Same principle already established for role/owner: the bridge finds them itself, it does not accept them from the client
- [stated] Translation table (Petros): relative markers become offsets, so SQL does `date = today - N`
- [stated] Absolute dates stay absolute — `1/9/26` is already a final value; converting it to an offset adds a step and breaks if the query runs after midnight
- [stated] Markers are **ranges, not points**: "χθες" → (-1,-1) · "περασμένη βδομάδα" → (-7,-13) · "πριν έναν μήνα" → roughly (-25,-40). The vaguer the marker, the wider the window — correct mimicry, since "a month ago" means *approximately*. Exact `-30` would almost never match
- [stated] Side benefit Petros will feel directly: on a night shift, calendar-yesterday isn't lived-yesterday. A window with tolerance dissolves the problem; a point wouldn't

## Still open

- [stated] Once the architecture pass is finished across all areas, the system prompts get re-evaluated as a whole — they are locked (change = retrain), so the re-evaluation is a single deliberate pass at the end, not piecemeal edits along the way

- [stated] How exactly [private model] queries the table (the "have I ever upset you?" path) — not yet designed
- [stated] Whether the compressor or [private model] supplies any topic grouping beyond `block_id`
