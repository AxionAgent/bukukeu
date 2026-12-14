#!/usr/bin/env python3
"""Failure miner: failures.jsonl + archived PDFs -> candidate phrase proposals.

Every partial/failed parse appends one line to failures.jsonl (storage.log_failure).
This script aggregates which fields go missing, then re-extracts the failed docs
and lists amount-line labels the fuzzy layer did NOT recognize — those are
candidate phrases for app/ontology.py.

ponytail: prints proposals only, never edits ontology. A human reviews, adds
phrases + a corpus golden pair, and gates run before ship. Labels already
matched by regex can appear as noise — filter by eye.
"""
import json
import os
from collections import Counter

from app.extraction import extract_pdf_text
from app.parser import _fuzzy_index, _label_before, amounts_in_line
from app.storage import _upload_dir

LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "failures.jsonl")
MAX_DOCS = 50


def main():
    if not os.path.exists(LOG):
        print("no failures.jsonl yet — upload something partial first")
        return
    rows = [json.loads(l) for l in open(LOG, encoding="utf-8") if l.strip()]
    errors = [r for r in rows if r.get("error")]
    docs = {r["stored_as"] for r in rows if r.get("stored_as")}
    miss = Counter(f for r in rows for f in r.get("missing", []))
    print(f"entries={len(rows)} errors={len(errors)} docs={len(docs)}")
    for r in errors:
        print(f"  error: stored_as={r.get('stored_as')} {r['error']}")
    print("missing fields (entry count):")
    for f, n in miss.most_common():
        print(f"  {n:4d}x {f}")

    cand, where = Counter(), {}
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
            if lab and len(lab) <= 60 and len(lab.split()) >= 2:
                cand[lab] += 1
                where.setdefault(lab, name)
    print("unknown amount-line labels >=2x (candidate phrases):")
    shown = 0
    for lab, n in cand.most_common():
        if n < 2:
            break
        print(f"  {n:4d}x {lab!r}  ({where[lab]})")
        shown += 1
        if shown >= 30:
            break
    if not shown:
        print("  (none)")


if __name__ == "__main__":
    main()
