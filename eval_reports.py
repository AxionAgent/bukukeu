#!/usr/bin/env python3
"""Golden-set eval harness for the BukuKeu parser.

The extractor is rule/scoring based (no trainable weights), so instead of ML
training this harness measures field accuracy against hand-checked ground
truth: parser label/scoring fixes stay regression-proof across languages,
currencies, scales, annual/interim periods, and table layouts.

Add a report:
  cp path/to/report.pdf corpus/<name>.pdf
  python3 eval_reports.py --init <name> corpus/<name>.pdf
  # edit corpus/<name>.expected.json — replace values with the TRUE numbers
  # from the statements (currency, period_year, period_months, metrics)
  python3 eval_reports.py            # all corpus reports
  python3 eval_reports.py <name>...  # subset

expected.json schema:
  fields:        {field: number|null}  null = expect absent; omit key = unchecked
  currency:      "IDR" | ... | null     (code from detect_currency)
  period_year:   int
  period_months: int | null             (null = expect undetected)
  balance:       true -> assert total_assets == total_liabilities + equity
  metrics:       {key: number}          compared with abs tolerance 0.0011
  tolerance:     relative field tolerance (default 1e-6)
  strict:        true -> also fail on fields the parser found but expected omits

Missing .pdf -> SKIP (listed, not a failure; PDFs are gitignored fixtures).
Exit code 1 iff any report FAILs.
"""
import json
import os
import shutil
import sys

from app.extraction import extract_pdf_text
from app.metrics import compute_metrics
from app.parser import parse_financials

HERE = os.path.dirname(os.path.abspath(__file__))
CORPUS = os.path.join(HERE, "corpus")
METRICS_TOL = 0.0011


def _close(got, want, tol):
    return got is not None and want is not None and abs(got - want) <= tol * max(1.0, abs(want))


def evaluate(parsed, exp):
    """Pure check: parse_financials output vs expected dict -> failure strings."""
    fails = []
    tol = exp.get("tolerance", 1e-6)
    fields = parsed["fields"]
    for key, want in exp.get("fields", {}).items():
        got = fields.get(key)
        if want is None:
            if got is not None:
                fails.append(f"{key}: expected absent, got {got:g}")
        elif got is None:
            fails.append(f"{key}: MISSING, want {want:g}")
        elif not _close(got, want, tol):
            fails.append(f"{key}: got {got:g}, want {want:g}")
    if exp.get("strict"):
        extra = sorted(set(fields) - set(exp.get("fields", {})))
        if extra:
            fails.append(f"unexpected fields: {extra}")
    if "currency" in exp and parsed["currency"]["code"] != exp["currency"]:
        fails.append(f"currency: got {parsed['currency']['code']}, want {exp['currency']}")
    if "period_year" in exp and parsed["period"]["year"] != exp["period_year"]:
        fails.append(f"period_year: got {parsed['period']['year']}, want {exp['period_year']}")
    if "period_months" in exp and parsed["period"].get("months") != exp["period_months"]:
        fails.append(f"period_months: got {parsed['period'].get('months')}, want {exp['period_months']}")
    if exp.get("balance"):
        a, l, e = fields.get("total_assets"), fields.get("total_liabilities"), fields.get("equity")
        if None in (a, l, e):
            fails.append("balance: total_assets/total_liabilities/equity not all present")
        elif not _close(a, l + e, tol):
            fails.append(f"balance: assets {a:g} != liab+equity {l + e:g}")
    if exp.get("metrics"):
        m = compute_metrics(fields, parsed.get("comparatives"), parsed["period"].get("months"))
        for key, want in exp["metrics"].items():
            got = m.get(key)
            if got is None or abs(got - want) > METRICS_TOL:
                fails.append(f"metrics.{key}: got {got}, want {want}")
    return fails


def run_one(name):
    pdf = os.path.join(CORPUS, name + ".pdf")
    if not os.path.exists(pdf):
        return "SKIP", [f"pdf missing: {pdf}"], None
    with open(os.path.join(CORPUS, name + ".expected.json")) as fh:
        exp = json.load(fh)
    with open(pdf, "rb") as fh:
        text, _ = extract_pdf_text(fh.read())
    parsed = parse_financials(text)
    fails = evaluate(parsed, exp)
    return ("FAIL" if fails else "PASS"), fails, parsed


def init(name, pdf_src):
    os.makedirs(CORPUS, exist_ok=True)
    dst = os.path.join(CORPUS, name + ".pdf")
    exp_path = os.path.join(CORPUS, name + ".expected.json")
    same = os.path.exists(dst) and os.path.isfile(pdf_src) and os.path.samefile(dst, pdf_src)
    if os.path.exists(exp_path) or (os.path.exists(dst) and not same):
        print(f"refusing to overwrite existing {name} (delete corpus/{name}.* first)")
        return 2
    if not same:
        shutil.copyfile(pdf_src, dst)
    with open(dst, "rb") as fh:
        text, _ = extract_pdf_text(fh.read())
    parsed = parse_financials(text)
    exp = {
        "fields": parsed["fields"],
        "currency": parsed["currency"]["code"],
        "period_year": parsed["period"]["year"],
        "period_months": parsed["period"].get("months"),
        "balance": True,
        "tolerance": 1e-6,
    }
    with open(exp_path, "w") as fh:
        json.dump(exp, fh, indent=2, ensure_ascii=False)
        fh.write("\n")
    print(f"wrote {exp_path} from current parser output — EDIT values to ground truth")
    print(f"from the statements, then run: python3 eval_reports.py {name}")
    return 0


def main(argv):
    if "--init" in argv:
        i = argv.index("--init")
        return init(argv[i + 1], argv[i + 2])
    names = [a for a in argv if not a.startswith("-")]
    if not names:
        if not os.path.isdir(CORPUS):
            print("corpus/ empty — add reports: python3 eval_reports.py --init <name> <file.pdf>")
            return 0
        names = sorted(f[: -len(".expected.json")] for f in os.listdir(CORPUS) if f.endswith(".expected.json"))
    if not names:
        print("corpus/ empty — add reports: python3 eval_reports.py --init <name> <file.pdf>")
        return 0
    counts = {"PASS": 0, "FAIL": 0, "SKIP": 0}
    for name in names:
        status, fails, parsed = run_one(name)
        counts[status] += 1
        tag = ""
        if parsed:
            tag = (f"  ({parsed['period']['year']}, {parsed['period'].get('months')}mo,"
                   f" {parsed['currency']['code']}, {len(parsed['fields'])} fields)")
        print(f"{status} {name}{tag}")
        for f in fails:
            print(f"    - {f}")
    print(f"\n{counts['PASS']} passed, {counts['FAIL']} failed, {counts['SKIP']} skipped ({len(names)} reports)")
    return 1 if counts["FAIL"] else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
