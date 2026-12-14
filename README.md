# LapKeu

Upload a stock financial report (PDF) and get extracted financials, ratios, and
the reporting currency — processed locally by deterministic NLP, with an
optional LLM summary.

Current version: **V1.0.0-alpha.11** (see [CHANGELOG.md](CHANGELOG.md)). Versioning
follows [Semantic Versioning](https://semver.org/): see
[Versioning](#versioning).

## Run

Requirements: Python 3.12+ (developed on Termux / Python 3.14), `pypdf`
installed (`pip install pypdf`). `pdftotext` (poppler) is used as a fallback
extractor when available.

```sh
PORT=3000 python3 server.py
# open http://localhost:3000/
```

## Test

```sh
python3 test_server.py   # unit + HTTP end-to-end self-check, expects ALL CHECKS PASS
```

## API

| Endpoint | Description |
|---|---|
| `GET /` | Upload page (`index.html`) |
| `GET /api/health` | `{"ok": true, "version": "V1.0.0-alpha.11", "llm": <bool>}` |
| `POST /api/upload` | Multipart field `pdf` → JSON result (below) |

`POST /api/upload` returns extracted fields, evidence lines, ratios,
`scale`, `currency` + `field_currency`, a summary, and a text excerpt:

```json
{
  "filename": "sample.pdf", "pages": 1, "chars": 295,
  "company": "PT Sample", "years": [2024], "scale": "millions",
  "currency": {"code": "IDR", "name": "Indonesian Rupiah", "symbol": "Rp",
               "confidence": "high", "source": "scale/presentation phrase",
               "evidence": ["disajikan dalam jutaan Rupiah"]},
  "field_currency": {},
  "fields": {"revenue": 1234567000000.0, "net_income": 123456000000.0, "eps": 123.45},
  "evidence": {"revenue": "Pendapatan usaha 1.234.567"},
  "metrics": {"net_margin": 0.1, "gross_margin": 0.37, "liabilities_to_equity": 1.3457},
  "summary": "PT Sample (2024) revenue: IDR 1.23T [millions]. …",
  "summary_source": "nlp-template",
  "excerpt": "…"
}
```

Errors: non-PDF → `400`, >25MB → `413`, no extractable text (scanned PDF) →
`422` (OCR not implemented yet).

Uploaded PDFs are validated (magic, 25MB + 500-page caps, fail-closed PDF
object-tree scan rejecting `/JavaScript`/`/JS`/`/Launch`, unreadable or
too-deep structures, ClamAV when installed — `error` status → 502) and
archived to `uploads/` (override with `UPLOAD_DIR`) for corpus/training
use — storage is always on. Files are renamed
`{company}_{year}_{currency}_{timestamp}_{sha256-12}.pdf` with
a sidecar `.json` (original name, sha256, pages, parsed fields, scan
verdict). Duplicates (same sha256) are not stored twice. Response adds
`stored_as`, `sha256`, `duplicate`, `scan`, `content_fingerprint` (sha256 of
company+period+currency+parsed fields; groups visually-different copies of
same statement for dataset dedupe). Rejected files are never stored.
`DELETE /api/files/<stored_as>` removes a stored PDF and its sidecar.
`/EmbeddedFiles`/`/RichMedia`/`/XFA` are flagged in `active_content`, not
rejected.
Bank P&L reports without sales/COGS lines map interest income to revenue and net interest income to gross profit (fallback only).

### Optional LLM summary

Without a key, summaries come from a deterministic NLP template built only
from extracted fields. With an OpenAI-compatible key, the LLM writes the
summary using only the extracted JSON (failure falls back to the template,
reported as `llm_error`):
The `llm_summary` form field is ignored; there is no opt-out.

```sh
OPENAI_API_KEY=… OPENAI_MODEL=gpt-4o-mini OPENAI_BASE_URL=https://api.openai.com/v1 PORT=3000 python3 server.py
```

## How extraction works

1. PDF text extraction (`pypdf`, fallback `pdftotext -layout`).
2. ID + EN label regexes for revenue, gross/operating profit, EBITDA, net
   income, assets, liabilities, equity, cash, EPS; numbers parsed in ID
   (`1.234.567,89`) and EN (`1,234,567.89`) formats; presentation scale
   (`dalam jutaan`/`in millions`, billions, trillions, thousands) applied —
   EPS is never scaled.
3. Currency detection (IDR/USD/EUR/…): explicit presentation-currency
   statement, then scale phrase, then document voting; unknown instead of
   guessing. See [ARCHITECTURE.md](ARCHITECTURE.md).
4. Ratios: margins, ROA, ROE, debt/equity, asset turnover.

## Eval corpus (golden set)

`eval_reports.py` scores the parser against hand-checked ground truth —
use it when adding reports in other languages/currencies/scales/layouts:

    cp path/to/report.pdf corpus/<name>.pdf
    python3 eval_reports.py --init <name> corpus/<name>.pdf  # skeleton from parser
    # edit corpus/<name>.expected.json with TRUE statement values, then:
    python3 eval_reports.py            # all reports (exit 1 on any FAIL)
    python3 eval_reports.py <name>...  # subset

Expected JSON: `fields` (null = expect absent, omit = unchecked), `currency`,
`period_year`, `period_months`, `balance`, `metrics`, `tolerance`, `strict`.
PDFs are gitignored fixtures; missing PDF = SKIP. Seeded entry: TOSK H1 2025.

## Versioning

`MAJOR.MINOR.PATCH` (SemVer), single source of truth in [`VERSION`](VERSION):

- **PATCH** — bug fixes, docs, non-feature updates.
- **MINOR** — new backward-compatible features (pre-1.0, also signals
  significant change).
- **MAJOR** — breaking API/behavior changes; `1.0.0` when stable.

Every update: bump `VERSION` in the same commit, update the displayed
version in `index.html`, add a [CHANGELOG.md](CHANGELOG.md) entry, keep
`test_server.py` green, commit, and tag `vX.Y.Z`.

## Docs

- [ARCHITECTURE.md](ARCHITECTURE.md) — system design and data flow
- [PROJECT.md](PROJECT.md) — goals, status, roadmap, known limits
- [AGENTS.md](AGENTS.md) — instructions for AI agents working in this repo
- [CHANGELOG.md](CHANGELOG.md) — release history
