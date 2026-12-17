> Εξαγωγή των HFS κομματιών από `overview.md` και `learnings-and-principles.md` του Project [private model], κατά τον χωρισμό HFS / [private model] (26/10/2026). Τα [private model] κομμάτια έμειναν εκεί.

## Thesis
- [stated] HFS = σύστημα συνεχόμενης live μνήμης, όχι απλό RAG
- [stated] Selective forgetting is a feature, not a bug· emotional architecture ως αλγόριθμος συμπίεσης, όχι ισχυρισμός συνείδησης
- [stated] Κριτήριο επιτυχίας: σωστό ξέχασμα low-weight blocks — το μόνο που ξεχωρίζει το HFS από σκέτο RAG
- [stated] Το HFS δεν δένεται με την [private model] — πρέπει να μπορεί να το χειρίζεται οποιοδήποτε μοντέλο· όποιο μοντέλο κάτσει θα θέλει κάποιο training (σκέτο system prompt δεν φτάνει)

## Υποσυστήματα
- [stated] HMV (Hermes Memory Vault) — curated RAG library
- [stated] HMP (Hermes Memory Protocol) — continuous live memory pipeline
- [stated] HDM (Hermes Dreamweaver Manager) — shelved

## Τεκμηρίωση
- [stated] Αρχιτεκτονική σε έξι αρχεία: `HFS_PRD_v0.2`, `HFS_architecture_v0.1`, `HFS_emotional-tagging_v0.5`, `Clo_architecture_v0.1` (μένει στο [private model]), `Bridge_state_v0.1→v0.2`, `UI_state_v0.1`
- [stated] Μία πηγή αλήθειας ανά απόφαση· τα υπόλοιπα αρχεία κρατούν pointer

## HMP & EMS
- [stated] Στάδια: raw (60 slots) → summary (120) → compressed (20) → archived (>200 συνολικό κατώφλι)
- [stated] Κλίμακα: Raw `1–5` → Summary `1,3,4,5` → Compressed `3,5` → Archived `text only`
- [stated] Τα ζυγά επίπεδα (2, 4) είναι ανοιχτά ερωτήματα που κλείνει το νυχτερινό batch, όχι ένταση· «κάθε στάδιο κλείνει μία αβεβαιότητα»
- [stated] Caps: 5 για love/anger/joy/sadness/trust· 3 για nostalgia/confusion/surprise/disgust/fear. Το `fear` φτάνει 5 μέσω `repetition_factor` του compressor
- [stated] Inline `<model:emotion:level>` ανήκουν στο HFS (αποθηκεύονται, ταξιδεύουν στα στάδια)· το `<feel>` ανήκει στην [private model] (μόνο Call 2, πετιέται)
- [stated] Το compression θέλει LLM, όχι κώδικα — δοκιμάστηκε σε Gemma 32B με καλό αποτέλεσμα
- [stated] `?` channel: dataset κλειστό στα 10 συναισθήματα· ο UI logger πιάνει τα εκτός· unknown-tag logger κεντρικά σε SQLite στο `hfs.db` μέσω bridge endpoint (ποτέ ως HFS block), με υποχρεωτικό πεδίο `model`

## Retrieval & Bridge
- [stated] BLK stored πεδία: `id`, `title`, `content`, `type`, `for`, `subtype`, `tags`, `universe`, `date`· το `score` είναι μόνο runtime
- [stated] `agent` δεν γράφεται ποτέ στα metadata — σημαίνει «ποιο AI ρωτάει», όχι «ποιος το έχει»· το for-axis «bug» έκλεισε 09/09 ως false alarm
- [stated] Cascading retrieval: η πηγή είναι προτίμηση, όχι φίλτρο· ένα πέρασμα· έως 3 slots (preferred >50 → άλλη πηγή >50 → 40–50 archived πρώτα → cutoff <40)· γλωσσική πύλη ενεργοποιεί archived όταν το QRY έχει δείκτες ανάκλησης
- [stated] Το HMV corpus έχει κενά — επαλήθευσε πριν φτιάξεις BLKs
- [stated] Relevance feedback = Cause and Decay (κώδικας bridge, εκτός μοντέλου). Δοκιμές σε φάσεις: (1) χειροποίητο corpus, (2) bge-m3 μέσω Ollama, (3) αντίγραφο ChromaDB· log στο «[FO]algorithm Cad and feedback loop testings»· σχέδιο για Streamlit stats UI από τον Grok (13/10/2026)
