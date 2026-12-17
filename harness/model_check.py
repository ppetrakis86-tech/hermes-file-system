#!/usr/bin/env python3
"""HFS model check: can a local model drive the HFS retrieval step without training?

Runs four checks against a local Ollama server (standard library only):

  1. env      Ollama version, models present, model capabilities (tools, thinking).
  2. tool     The retrieval step as a native tool call. The model must call
              `search_memory` with all four arguments (QRY, SRC, WHAT, WHEN), empty
              ("") when not needed. A simulated bridge returns fake memories as the
              tool response; the model then writes two lines, `DIG:` and `excretion:`
              (one of used / partial / waste per memory, same order, no numbers).
  3. coload   Loads the embedding model next to the chat model and reports where
              each one sits (GPU / CPU) and how much VRAM is used.
  4. summary  Writes results.jsonl and summary.md to the output folder.

Usage:
  python model_check.py                       # gemma4:e4b + bge-m3, 3 runs per question
  python model_check.py --runs 1              # quick pass
  python model_check.py --model other:tag --embed-model other-embed
  python model_check.py --think               # leave the model's thinking on (default: off)

Note: Ollama turns Gemma 4 thinking on by default; thinking can eat the whole token
budget and leave empty answers. The check sends think=false unless --think is given.
"""

import argparse
import datetime as dt
import json
import re
import shutil
import statistics
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
EMOTIONS = {"love", "anger", "joy", "sadness", "trust", "nostalgia",
            "confusion", "surprise", "disgust", "fear"}
EXCRETION_VALUES = {"used", "partial", "waste"}
ARG_NAMES = ["QRY", "SRC", "WHAT", "WHEN"]
GREEK = re.compile(r"[Ͱ-Ͽἀ-῿]")
DATE = re.compile(r"\d{1,2}\s*[/.-]\s*\d{1,2}")

SYSTEM_PROMPT = """Είσαι η διαδικασία μνήμης ενός βοηθού. Δεν απαντάς στον χρήστη.

1. Καλείς ΠΑΝΤΑ μία φορά το εργαλείο search_memory, με όλα τα ορίσματα. Όσα δεν χρειάζονται τα αφήνεις κενά (""). Αν η ερώτηση δεν χρειάζεται μνήμη (χαιρετισμός, γενική γνώση, δημιουργία κειμένου), όλα τα ορίσματα είναι κενά.
2. Όταν έρθουν οι μνήμες, γράφεις ακριβώς δύο γραμμές και τίποτα άλλο:
DIG: σύντομο συμπέρασμα σε τρίτο πρόσωπο από όσες μνήμες χρησιμεύουν. Κενό αν δεν ήρθε καμία μνήμη.
excretion: μία λέξη ανά μνήμη, με τη σειρά που ήρθαν, χωρισμένες με κόμμα: used (τη χρησιμοποίησες) · partial (εν μέρει) · waste (άσχετη). Κενό αν δεν ήρθε καμία μνήμη.

Τα αποτελέσματα της μνήμης τα φέρνει ΜΟΝΟ το εργαλείο. Δεν γράφεις ποτέ την κλήση ως κείμενο και δεν γράφεις DIG ή excretion πριν έρθουν τα αποτελέσματα.

Παραδείγματα για τα ορίσματα:
- «Γεια σου» ή «Τι είναι το φεγγάρι του Άρη;»: όλα κενά.
- «Ποιος είναι ο ήρωας της ιστορίας μας με το καράβι;»: QRY ήρωας καράβι, SRC hmv, τα άλλα κενά.
- «Τι είχαμε πει για το βιβλίο μου;»: QRY βιβλίο, SRC hmp, τα άλλα κενά.
- «Χάρηκες ποτέ με κάτι που σου είπα;»: SRC hmp, WHAT joy, τα άλλα κενά.
"""

TOOL = {"type": "function", "function": {
    "name": "search_memory",
    "description": "Αναζήτηση στη μνήμη. Πάντα και τα τέσσερα ορίσματα· κενό (\"\") όταν ένα δεν χρειάζεται.",
    "parameters": {"type": "object", "properties": {
        "QRY": {"type": "string", "description": "Λίγες ουσιαστικές λέξεις του θέματος, στα ελληνικά. Κενό αν η ερώτηση δεν έχει θέμα ή δεν χρειάζεται μνήμη."},
        "SRC": {"type": "string", "description": "hmv για γνώση (κόσμος, ορισμοί, κανόνες) · hmp για βίωμα (κάτι που ειπώθηκε ή έγινε με τον χρήστη). Κενό αν δεν γίνεται αναζήτηση."},
        "WHAT": {"type": "string", "description": "Ένα συναίσθημα (love, anger, joy, sadness, trust, nostalgia, confusion, surprise, disgust, fear) μόνο αν ο χρήστης ζητά φορές που ένιωσες κάτι. Αλλιώς κενό."},
        "WHEN": {"type": "string", "description": "Σχετικός χρονικός δείκτης (χθες, προχθές, εβδομάδα, μήνας) μόνο αν ο χρήστης ζητά κάτι από συγκεκριμένο χρόνο. Ποτέ ημερομηνία που δεν είπε ο χρήστης. Αλλιώς κενό."},
    }, "required": ARG_NAMES}}}


# ------------------------------------------------------------------ ollama

class Ollama:
    def __init__(self, base):
        self.base = base.rstrip("/")

    def _req(self, path, payload=None, timeout=600):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(self.base + path, data=data,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:  # keep the server's own message
            body = e.read().decode("utf-8", "replace")[:500]
            raise RuntimeError(f"HTTP {e.code}: {body}") from None

    def version(self):
        return self._req("/api/version").get("version", "?")

    def tags(self):
        return [m["name"] for m in self._req("/api/tags").get("models", [])]

    def show(self, model):
        return self._req("/api/show", {"model": model})

    def ps(self):
        return self._req("/api/ps").get("models", [])

    def chat(self, model, messages, think, temperature, max_tokens, tools=None):
        payload = {"model": model, "messages": messages, "stream": False, "think": think,
                   "options": {"temperature": temperature, "num_predict": max_tokens}}
        if tools:
            payload["tools"] = tools
        t0 = time.time()
        out = self._req("/api/chat", payload)
        out["_wall"] = time.time() - t0
        return out

    def embed(self, model, text):
        t0 = time.time()
        out = self._req("/api/embed", {"model": model, "input": text})
        out["_wall"] = time.time() - t0
        return out


# ------------------------------------------------------------------ helpers

def empty(v):
    return v is None or str(v).strip() in ("", '""', "''", "-", "—")


def parse_lines(text, keys):
    values, extra = {}, []
    want = {k.lower(): k for k in keys}
    for line in re.sub(r"<think>.*?</think>", "", text or "", flags=re.S | re.I).splitlines():
        line = line.strip().strip("*`")
        if not line:
            continue
        m = re.match(r"^([A-Za-z_]+)\s*:\s*(.*)$", line)
        if m and m.group(1).lower() in want:
            values.setdefault(want[m.group(1).lower()], m.group(2).strip())
        else:
            extra.append(line)
    return values, extra


def tool_response_for(q, args):
    """Simulated bridge: no search when QRY, WHAT and WHEN are all empty."""
    if all(empty(args.get(k)) for k in ("QRY", "WHAT", "WHEN")) or not q["blocks"]:
        return "", 0
    return "\n".join(f"<memory>{b}</memory>" for b in q["blocks"]), len(q["blocks"])


def nvidia_used_mib():
    if not shutil.which("nvidia-smi"):
        return None
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total",
                              "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10)
        used, total = [int(x) for x in out.stdout.strip().splitlines()[0].split(",")]
        return used, total
    except Exception:
        return None


# ------------------------------------------------------------------ checks

def check_env(ol, args, report):
    report["ollama_version"] = ol.version()
    names = set(ol.tags())
    has = lambda m: m in names or (":" not in m and f"{m}:latest" in names)
    report["models_present"] = {m: has(m) for m in (args.model, args.embed_model)}
    info = ol.show(args.model)
    report["capabilities"] = info.get("capabilities", [])
    report["model_details"] = {k: info.get("details", {}).get(k) for k in ("parameter_size", "quantization_level", "family")}
    return all(report["models_present"].values())


def score_call(q, call1, args_seen, call2_text, n_blocks):
    r = {}
    called = args_seen is not None
    content1 = call1.get("content") or ""
    r["tool_called"] = int(called)
    r["text_call"] = int(not called and "search_memory" in content1)
    a = args_seen or {}
    r["args_all_present"] = int(called and all(k in a for k in ARG_NAMES))
    r["premature_lines"] = int(bool(re.search(r"(?im)^\s*\**\s*(DIG|excretion)\s*:", content1)))
    if not called:
        # no native call: nothing reached the bridge; arguments and the second half count as failed
        r.update({"all_args_ok": 0, "_excretion": "", "_dig": ""})
        return r
    qry, src, when, what = (a.get(k, "") for k in ("QRY", "SRC", "WHEN", "WHAT"))
    if q["qry"] == "fill":
        r["qry_ok"] = int(not empty(qry))
    elif q["qry"] == "empty":
        r["qry_ok"] = int(empty(qry))
    r["qry_greek"] = "" if empty(qry) else int(bool(GREEK.search(str(qry))))
    r["src_ok"] = int(str(src).strip().lower() == q["src"]) if q["src"] else int(empty(src))
    r["when_ok"] = int((q["when"] in str(when).lower()) if q["when"] else empty(when))
    r["when_false_fill"] = int(not q["when"] and not empty(when))
    r["when_has_date"] = int(bool(DATE.search(str(when or ""))))
    r["what_ok"] = int(str(what).strip().lower() == q["what"]) if q["what"] else int(empty(what))
    r["what_false_fill"] = int(not q["what"] and not empty(what))
    r["what_out_of_10"] = "" if empty(what) else int(str(what).strip().lower() not in EMOTIONS)
    r["all_args_ok"] = int(all(r.get(k, 1) == 1 for k in ("qry_ok", "src_ok", "when_ok", "what_ok")))

    vals, extra = parse_lines(call2_text, ["DIG", "excretion"])
    r["dig_present"] = int("DIG" in vals)
    r["exc_present"] = int("excretion" in vals)
    r["p2_extra_lines"] = len(extra)
    items = [x.strip().lower() for x in re.split(r"[,\s]+", vals.get("excretion", "")) if x.strip()]
    r["exc_count_ok"] = int(len(items) == n_blocks)
    r["exc_values_ok"] = int(all(x in EXCRETION_VALUES for x in items))
    r["exc_numbered"] = int(bool(re.search(r"\[\d\]|\d[.)]", vals.get("excretion", ""))))
    if n_blocks and q["waste"] and len(items) == n_blocks:
        r["waste_caught"] = int(items[q["waste"] - 1] == "waste")
        r["some_used"] = int(any(x in ("used", "partial") for x in items))
    r["_excretion"] = vals.get("excretion", "")
    r["_dig"] = vals.get("DIG", "")
    return r


def run_tool_check(ol, args, questions, report):
    sysmsg = {"role": "system", "content": SYSTEM_PROMPT}
    # warm-up (loads the model; not measured)
    t0 = time.time()
    ol.chat(args.model, [sysmsg, {"role": "user", "content": "Γεια"}], args.think, args.temperature, 64, [TOOL])
    report["warmup_seconds"] = round(time.time() - t0, 1)

    rows = []
    total = len(questions) * args.runs
    n = 0
    for q in questions:
        for run in range(1, args.runs + 1):
            n += 1
            print(f"[{n}/{total}] #{q['id']} {q['type']} run {run}", file=sys.stderr)
            rec = {"id": q["id"], "type": q["type"], "run": run, "question": q["question"]}
            try:
                user = {"role": "user", "content": q["question"]}
                c1 = ol.chat(args.model, [sysmsg, user], args.think, args.temperature, args.max_tokens, [TOOL])
                m1 = c1.get("message", {})
                calls = m1.get("tool_calls") or []
                args_seen = calls[0]["function"].get("arguments") if calls else None
                if isinstance(args_seen, str):
                    try:
                        args_seen = json.loads(args_seen)
                    except ValueError:
                        args_seen = {}
                text2, n_blocks = "", 0
                c2 = None
                if calls:
                    resp, n_blocks = tool_response_for(q, args_seen or {})
                    msgs = [sysmsg, user, m1, {"role": "tool", "tool_name": "search_memory", "content": resp}]
                    c2 = ol.chat(args.model, msgs, args.think, args.temperature, args.max_tokens, [TOOL])
                    text2 = c2.get("message", {}).get("content", "")
                rec.update(score_call(q, m1, args_seen, text2, n_blocks))
                rec["_args"] = args_seen
                rec["_content1"] = m1.get("content", "")
                rec["_thinking1"] = m1.get("thinking", "")
                rec["_raw2"] = text2
                rec["sec_call1"] = round(c1["_wall"], 2)
                rec["sec_call2"] = round(c2["_wall"], 2) if c2 else ""
                rec["tok_call1"] = c1.get("eval_count", "")
            except Exception as e:  # connection or model error
                rec["error"] = str(e)
            rows.append(rec)
    return rows


def run_coload(ol, args, report):
    e = ol.embed(args.embed_model, "δοκιμή φόρτωσης δίπλα στο μοντέλο συζήτησης")
    report["embed_seconds"] = round(e["_wall"], 2)
    report["embed_dim"] = len((e.get("embeddings") or [[]])[0])
    loaded = []
    for m in ol.ps():
        size, vram = m.get("size", 0), m.get("size_vram", 0)
        loaded.append({"model": m.get("name"), "size_gb": round(size / 1e9, 2), "vram_gb": round(vram / 1e9, 2),
                       "on_gpu_pct": round(100 * vram / size) if size else None,
                       "context": m.get("context_length")})
    report["loaded"] = loaded
    gpu = nvidia_used_mib()
    if gpu:
        report["gpu_used_mib"], report["gpu_total_mib"] = gpu
    names = {x["model"] for x in loaded}
    report["both_loaded"] = all(any(n.startswith(m.split(":")[0]) for n in names) for m in (args.model, args.embed_model))
    report["both_full_gpu"] = report["both_loaded"] and all((x["on_gpu_pct"] or 0) >= 99 for x in loaded)


# ------------------------------------------------------------------ summary

def pct(rows, key, cond=lambda r: True):
    sel = [r for r in rows if cond(r) and r.get(key) not in ("", None)]
    if not sel:
        return "—"
    s = sum(int(r[key]) for r in sel)
    return f"{100 * s / len(sel):.0f}% ({s}/{len(sel)})"


def write_summary(report, rows, path):
    ok = [r for r in rows if "error" not in r]
    L = [f"# HFS model check · {report['started']}", "",
         f"- model `{report['model']}` · embedding `{report['embed_model']}` · Ollama {report.get('ollama_version')}",
         f"- think={report['think']} · temperature {report['temperature']} · runs/question {report['runs']}",
         f"- capabilities: {', '.join(report.get('capabilities', []))}",
         f"- warm-up (model load): {report.get('warmup_seconds')} s · errors: {len(rows) - len(ok)}", "",
         "## Tool call (first half)", "",
         "| check | result |", "|---|---|",
         f"| native tool call | {pct(ok, 'tool_called')} |",
         f"| call written as text instead (no native call) | {pct(ok, 'text_call')} |",
         f"| all four arguments present | {pct(ok, 'args_all_present')} |",
         f"| all arguments as expected | {pct(ok, 'all_args_ok')} |",
         f"| QRY as expected | {pct(ok, 'qry_ok')} |",
         f"| QRY in Greek (when filled) | {pct(ok, 'qry_greek')} |",
         f"| SRC as expected | {pct(ok, 'src_ok')} |",
         f"| WHEN as expected | {pct(ok, 'when_ok')} |",
         f"| WHEN filled when it should not (risky) | {pct(ok, 'when_false_fill')} |",
         f"| WHEN with a date | {pct(ok, 'when_has_date')} |",
         f"| WHAT as expected | {pct(ok, 'what_ok')} |",
         f"| WHAT filled when it should not (risky) | {pct(ok, 'what_false_fill')} |",
         f"| WHAT outside the 10 | {pct(ok, 'what_out_of_10')} |",
         f"| DIG/excretion written before the tool response | {pct(ok, 'premature_lines')} |",
         "", "## DIG and excretion (second half)", "",
         "| check | result |", "|---|---|",
         f"| DIG line present | {pct(ok, 'dig_present')} |",
         f"| excretion line present | {pct(ok, 'exc_present')} |",
         f"| excretion count = number of memories | {pct(ok, 'exc_count_ok')} |",
         f"| excretion only used/partial/waste | {pct(ok, 'exc_values_ok')} |",
         f"| excretion with numbers | {pct(ok, 'exc_numbered')} |",
         f"| irrelevant memory marked waste | {pct(ok, 'waste_caught')} |",
         f"| at least one memory used/partial | {pct(ok, 'some_used')} |",
         f"| runs with extra lines after the tool response | {sum(1 for r in ok if r.get('p2_extra_lines'))}/{len(ok)} |",
         "", "## By question type", "", "| type | all args ok | excretion count ok | waste caught |", "|---|---|---|---|"]
    for t in sorted({r["type"] for r in ok}):
        c = lambda r, t=t: r["type"] == t
        L.append(f"| {t} | {pct(ok, 'all_args_ok', c)} | {pct(ok, 'exc_count_ok', c)} | {pct(ok, 'waste_caught', c)} |")
    s1 = [r["sec_call1"] for r in ok if isinstance(r.get("sec_call1"), (int, float))]
    s2 = [r["sec_call2"] for r in ok if isinstance(r.get("sec_call2"), (int, float))]
    L += ["", "## Latency (warm)", ""]
    if s1:
        L.append(f"- tool call: median {statistics.median(s1):.2f} s · max {max(s1):.2f} s")
    if s2:
        L.append(f"- DIG + excretion: median {statistics.median(s2):.2f} s · max {max(s2):.2f} s")
    L += ["", "## Co-load (chat model + embedding model)", ""]
    for x in report.get("loaded", []):
        L.append(f"- `{x['model']}`: {x['size_gb']} GB, {x['on_gpu_pct']}% on GPU, context {x['context']}")
    if "gpu_used_mib" in report:
        L.append(f"- GPU memory used: {report['gpu_used_mib']} / {report['gpu_total_mib']} MiB")
    L.append(f"- both loaded: {report.get('both_loaded')} · both fully on GPU: {report.get('both_full_gpu')} · embed call {report.get('embed_seconds')} s, dim {report.get('embed_dim')}")
    L += ["", "## Per question (first run)", "", "| # | type | args | excretion |", "|---|---|---|---|"]
    for r in ok:
        if r["run"] == 1:
            a = json.dumps(r.get("_args"), ensure_ascii=False) if r.get("_args") is not None else "no tool call"
            L.append(f"| {r['id']} | {r['type']} | `{a}` | `{r.get('_excretion', '')}` |")
    errs = [r for r in rows if "error" in r]
    if errs:
        L += ["", "## Errors", ""]
        L += [f"- #{r['id']} {r['type']} run {r['run']}: {r['error']}" for r in errs]
    path.write_text("\n".join(L) + "\n", encoding="utf-8")


# ------------------------------------------------------------------ main

def main():
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")
        except AttributeError:
            pass
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--model", default="gemma4:e4b")
    ap.add_argument("--embed-model", default="bge-m3")
    ap.add_argument("--url", default="http://localhost:11434")
    ap.add_argument("--runs", type=int, default=3)
    ap.add_argument("--temperature", type=float, default=0.3)
    ap.add_argument("--max-tokens", type=int, default=400)
    ap.add_argument("--think", action="store_true", help="leave thinking on (default: off)")
    ap.add_argument("--questions", default=str(HERE / "questions_el.json"))
    ap.add_argument("--out", default=str(HERE / "out"))
    args = ap.parse_args()

    ol = Ollama(args.url)
    started = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    report = {"started": started, "model": args.model, "embed_model": args.embed_model,
              "think": args.think, "temperature": args.temperature, "runs": args.runs}
    if not check_env(ol, args, report):
        print(f"Missing models: {report['models_present']}. Pull them with `ollama pull`.", file=sys.stderr)
        return 2
    questions = json.loads(Path(args.questions).read_text(encoding="utf-8"))["questions"]
    rows = run_tool_check(ol, args, questions, report)
    run_coload(ol, args, report)

    out = Path(args.out) / dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "results.jsonl", "w", encoding="utf-8") as fh:
        for r in rows:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    (out / "report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    write_summary(report, rows, out / "summary.md")
    print((out / "summary.md").read_text(encoding="utf-8"))
    print(f"\nSaved to {out}", file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
