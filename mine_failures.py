#!/usr/bin/env python3
"""Failure miner + local semi-auto retrain proposer (no LLM, no ML model).

Every partial/failed parse appends one line to failures.jsonl (storage.log_failure).
Modes:
  mine_failures.py            report: missing-field counts + candidate labels
                              with locally suggested field (stemmed similarity)
  mine_failures.py --write    also write proposals.json (field-assigned only)
  mine_failures.py --apply    insert APPROVED proposals.json phrases into
                              app/ontology.py FIELD_PHRASES (dupes skipped)

ponytail: semi-auto by design — nothing lands in the ontology until a human
edits proposals.json and runs --apply, then gates (test_server + eval) run
before commit. Labels already matched by regex or fuzzy are excluded;
assignment is rapidfuzz token_sort over nltk-normalized ontology phrases.
"""
import ast
import json
import os
import re
import sys
from collections import Counter, defaultdict

from app.extraction import extract_pdf_text
from app.parser import FIELDS, _fuzzy_index, _label_before, amounts_in_line
from app.storage import _upload_dir
from app.ontology import FIELD_PHRASES, PHRASES_NORM, PHRASE_CHOICES, normalize_label

try:
    from rapidfuzz import fuzz
except ImportError:  # ponytail: no rapidfuzz -> report only, no assignments
    fuzz = None

ROOT = os.path.dirname(os.path.abspath(__file__))
LOG = os.path.join(ROOT, "failures.jsonl")
PROPOSALS = os.path.join(ROOT, "proposals.json")
ONTOLOGY = os.path.join(ROOT, "app", "ontology.py")
MAX_DOCS = 50
ASSIGN_MIN = 70  # token_sort vs best ontology phrase; below -> unassigned

_PATTERNS = [re.compile(v, re.I) if isinstance(v, str) else v for v in FIELDS.values()]


def _regex_matched(label):
    return any(p.search(label) for p in _PATTERNS)


_PROFIT_FIELDS = {"revenue", "gross_profit", "operating_income", "net_income", "ebitda"}
_EXPENSE_TOKENS = {"biaya", "beban", "expens", "cost"}  # stemmed; expense words never assign to profit fields


def assign_field(label):
    """(field, score): best ontology phrase by token containment, then score.

    Containment ranks first: plain token_sort lets 'total kewajiban lancar'
    score higher vs 'kewajiban tidak lancar' (wrong polarity). field is None
    when best score < ASSIGN_MIN (or rapidfuzz missing)."""
    if fuzz is None:
        return None, 0
    nl = normalize_label(label)
    ct = set(nl.split())
    if ct <= {"sub", "total"}:  # generic subtotal labels match everything
        return None, 0
    best = (False, 0, None)
    for (_, f), pn in zip(PHRASE_CHOICES, PHRASES_NORM):
        pt = set(pn.split())
        key = (ct <= pt or pt <= ct, fuzz.token_sort_ratio(nl, pn))
        if key > best[:2]:
            best = key + (f,)
    if best[2] in _PROFIT_FIELDS and ct & _EXPENSE_TOKENS:
        return None, best[1]
    return (best[2] if best[1] >= ASSIGN_MIN else None), int(round(best[1]))


def insert_phrase(src, field, phrase, seen_norms=()):
    """Insert phrase into FIELD_PHRASES[field] tuple in ontology source text.

    Returns new src, or src unchanged when the field is missing or the
    normalized phrase already exists (in this field or in seen_norms)."""
    m = re.search(rf'(    "{re.escape(field)}": \()(.*?)(\))(?=,\n)', src, re.S)
    if not m:
        return src
    try:
        existing = ast.literal_eval("(" + m.group(2) + ")") if m.group(2).strip() else ()
    except Exception:
        return src
    norms = {normalize_label(p) for p in existing} | set(seen_norms)
    if normalize_label(phrase) in norms:
        return src
    body = m.group(2).rstrip()
    if "\n" in body:
        if not body.endswith(","):
            body += ","
        new = body + f'\n        {json.dumps(phrase, ensure_ascii=False)},\n    '
    else:
        new = body + f', {json.dumps(phrase, ensure_ascii=False)}'
    return src[:m.start(2)] + new + src[m.end(2):]


def collect():
    rows = [json.loads(l) for l in open(LOG, encoding="utf-8") if l.strip()]
    errors = [r for r in rows if r.get("error")]
    docs = {r["stored_as"] for r in rows if r.get("stored_as")}
    miss = Counter(f for r in rows for f in r.get("missing", []))
    count, docsof, display, where = Counter(), defaultdict(set), {}, {}
    for name in sorted(docs)[:MAX_DOCS]:
        path = os.path.join(_upload_dir(), name)
        if not os.path.exists(path):
            continue
        try:
            t = extract_pdf_text(open(path, "rb").read())
            text = t[0] if isinstance(t, tuple) else t
        except Exception as e:
            print(f"  skip {name}: {e}")
            continue
        lines = text.splitlines()
        known = {i for (_, i) in _fuzzy_index(lines)}
        for i, ln in enumerate(lines):
            if i in known or not amounts_in_line(ln):
                continue
            lab = _label_before(ln).strip()
            if not lab or len(lab) > 60 or len(lab.split()) < 2 or _regex_matched(lab):
                continue
            key = normalize_label(lab)
            count[key] += 1
            docsof[key].add(name)
            display.setdefault(key, lab)
            where.setdefault(key, name)
    cands = []
    for key, n in count.items():
        if n < 2:
            continue
        field, score = assign_field(display[key])
        cands.append({"label": display[key], "field": field, "score": score,
                      "count": n, "docs": len(docsof[key]), "example": where[key]})
    cands.sort(key=lambda r: (-r["score"], -r["count"]))
    return rows, errors, miss, cands


def apply_proposals(path=PROPOSALS):
    if not os.path.exists(path):
        print(f"no {path} — run with --write first")
        return
    props = json.load(open(path, encoding="utf-8"))
    src = open(ONTOLOGY, encoding="utf-8").read()
    seen = {normalize_label(p) for ph in FIELD_PHRASES.values() for p in ph}
    added, skipped = [], []
    for e in props:
        phrase, field = e.get("label") or e.get("phrase"), e.get("field")
        if not phrase or field not in FIELD_PHRASES:
            skipped.append((phrase, field, "invalid"))
            continue
        new = insert_phrase(src, field, phrase, seen)
        if new == src:
            skipped.append((phrase, field, "duplicate"))
            continue
        src, added = new, added + [(phrase, field)]
        seen.add(normalize_label(phrase))
    if added:
        open(ONTOLOGY, "w", encoding="utf-8").write(src)
    print(f"applied {len(added)} phrase(s) to app/ontology.py:")
    for p, f in added:
        print(f"  + {f}: {p!r}")
    for p, f, why in skipped:
        print(f"  skipped ({why}): {p!r} -> {f}")
    if added:
        print("next: python3 test_server.py && python3 eval_reports.py, then commit")


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    if "--apply" in argv:
        i = argv.index("--apply")
        apply_proposals(argv[i + 1] if i + 1 < len(argv) else PROPOSALS)
        return
    if not os.path.exists(LOG):
        print("no failures.jsonl yet — upload something partial first")
        return
    rows, errors, miss, cands = collect()
    print(f"entries={len(rows)} errors={len(errors)}")
    for r in errors:
        print(f"  error: stored_as={r.get('stored_as')} {r['error']}")
    print("missing fields (entry count):")
    for f, n in miss.most_common():
        print(f"  {n:4d}x {f}")
    assigned = [c for c in cands if c["field"]]
    print(f"candidate phrases with suggested field (score>={ASSIGN_MIN}):")
    for c in assigned[:30]:
        print(f"  score={c['score']:3d} {c['count']:4d}x/{c['docs']}d -> {c['field']}: {c['label']!r} ({c['example']})")
    if not assigned:
        print("  (none)")
    print(f"unassigned candidates: {len(cands) - len(assigned)} (top by count):")
    for c in [c for c in cands if not c["field"]][:10]:
        print(f"  {c['count']:4d}x {c['label']!r} ({c['example']})")
    if "--write" in argv:
        props = [{"label": c["label"], "field": c["field"], "score": c["score"],
                  "count": c["count"], "docs": c["docs"], "example": c["example"]} for c in assigned]
        with open(PROPOSALS, "w", encoding="utf-8") as fh:
            json.dump(props, fh, ensure_ascii=False, indent=2)
        print(f"wrote {len(props)} proposal(s) to proposals.json — edit/reject, then: mine_failures.py --apply")


if __name__ == "__main__":
    main()
