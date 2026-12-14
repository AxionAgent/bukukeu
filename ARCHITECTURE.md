# Architecture — BukuKeu

Single-page frontend (`index.html`) + Flask backend (`app/` package, entrypoint
`server.py`; `Flask` + `pypdf`), served on port 3000. No build step, no
database. See [README.md](README.md) for usage and [PROJECT.md](PROJECT.md)
for roadmap/limits.

## Data flow

```mermaid
flowchart LR
  U[Browser: index.html<br/>drag-drop / browse] -->|POST /api/upload multipart pdf| S[Flask app.routes]
  S --> V{Validate<br/>%PDF- magic, ≤25MB}
  V -->|invalid| E[400 / 413 JSON error]
  V --> X[extraction._extract_paged<br/>pypdf, layout mode, OCR fallback]
  X -->|text < 50 chars after OCR| E2[422 no extractable text]
  X --> P[parse_financials<br/>labels, numbers, scale, currency]
  P --> M[compute_metrics<br/>margins, ROA/ROE, DER, turnover]
  M --> T[template_summary]
  M -.->|OPENAI_API_KEY set| L[llm_summary<br/>extracted JSON only]
  L -->|failure| T
  T --> R[JSON: fields, evidence, metrics,<br/>currency, summary, excerpt]
  L --> R
  R --> F[Frontend renders via DOM<br/>textContent only]
```

## Components (`app/` package)

| Piece | Role |
|---|---|
| `extract_pdf_text(data)` | `pypdf.PdfReader` text per page; fallback `pdftotext -layout - -`; OCR fallback (`pdftoppm` + `tesseract`, ENG, ≤50pp) when extracted text is near-empty. |
| `parse_number(token)` | ID `1.234.567,89`, EN `1,234,567.89`, thousands, decimals, `(1,234)` negatives. Single-separator 3-digit (`1.234`) = ID thousands (documented misread risk for EN decimals). |
| `first_value_in_line(line)` | First number after a label; skips a leading year column. |
| `detect_scale(text)` | `dalam jutaan/miliaran/triliunan/ribuan`, `in millions/billions/trillions/thousands` → multiplier. EPS is never scaled. |
| `FIELDS` / `SKIP_IF` | ID+EN label regexes (revenue … EPS); lines containing `lain-lain`/`other` skipped. |
| `compute_metrics(f)` | Net/gross/operating margin, ROA, ROE, debt/equity, asset turnover (4dp, `None` on missing/0 denominator). |
| `template_summary` / `llm_summary` | Deterministic summary always available; LLM (OpenAI-compatible, 30s timeout) only rephrases extracted JSON, falls back to template with `llm_error`. Dormant in the current deployment (no key configured; no-external-LLM directive 2026-12-14). |
| `storage.validate_upload` / `archive_upload` | Active-content object-tree scan (fail-closed), optional ClamAV; validated PDFs archived under `uploads/` with JSON sidecar. `uploads/` is gitignored runtime state, never committed. |
| `routes` (Flask blueprint) | HTTP endpoints (index, health, upload, archived-file viewer/delete); `config.MAX_CONTENT_LENGTH` bounds request size. `server.py` is only the entrypoint + re-export shim. |

## Currency detection (`detect_currency`)

Returns `{code, name, symbol, confidence, source, evidence[]}`; also exports
per-field overrides via `currency_in_line` → `field_currency[field]`.

Priority:

1. **Presentation/functional currency statement** (`mata uang
   penyajian/fungsional/pelaporan`, `presentation/functional/reporting
   currency`) → `high`.
2. **Scale/presentation phrase** (`disajikan dalam jutaan Rupiah`,
   `expressed in millions of US dollars`) → `high`.
3. **Document voting** over currency mentions in the first 30k chars →
   `medium` (≥3 hits and ≥2× runner-up) or `low`; tie or no evidence →
   `code: null`, `confidence: "none"` (never guess).

Supported: IDR, USD, EUR, SGD, HKD, AUD, GBP, JPY, CNY, MYR. Specific dollar
currencies (`S$`, `A$`, `HK$`) are matched before USD with lookbehinds so
`US$` cannot misfire as SGD. Bare `$`/`Dollar` vote weakly (0.5) for USD.

## API contract

`GET /` → `index.html`; `GET /api/health` → `{ok, version, llm}`;
`POST /api/upload` (multipart `pdf`) → `{filename, pages, chars, company,
years, scale, currency, field_currency, fields, evidence, period,
field_meta, components, comparatives, metrics, summary, summary_source,
stored_as, sha256, duplicate, content_fingerprint, scan, excerpt}`
(`archive_error`/`llm_error` when applicable). `GET /api/files/<stored_as>`
serves an archived PDF (report viewer); `DELETE /api/files/<stored_as>`
removes PDF + sidecar JSON. Errors: `400` non-PDF/missing field/invalid
Content-Length, `413` >25MB, `422` validation/scan failure, no extractable
text, or >500 pages, `502` ClamAV error.

## Parser engine

Regex `FIELDS` patterns (primary) + rapidfuzz fuzzy label matching
(`token_sort_ratio`, cutoff 88) against canonical ID/EN phrases in
`app/ontology.py` (second opinion for synonyms/typos/word order).
Labels and phrases are normalized with NLTK tokenize + Porter stemming
(`normalize_label`) so hyphen/apostrophe and singular/plural variants
compare equal; structure-aware scoring (statement regions, year
headers, canonical labels) picks winners. Fuzzy-only wins carry
`"match": "fuzzy"` in `field_meta`; without rapidfuzz/nltk installed
the parser degrades gracefully (regex-only / stdlib normalization).

## Security notes

- PDF magic-byte + size validation before parsing; parser errors → 422.
- Frontend never injects PDF text as HTML (DOM `textContent` only) — report
  text is untrusted input.
- LLM prompt contains only extracted fields/ratios/currency + excerpt, with
  an explicit no-invented-numbers instruction; failure degrades safely.

## Known limits

- Scanned/image PDFs: OCR fallback (`pdftoppm` + `tesseract`, ENG only, ≤50pp@200dpi) when tools installed; otherwise 422.
- Comparative tables: period column picked when header years detected
  (prior column captured as `comparatives` for average balances); otherwise
  first amount column. Full per-year field sets not extracted.
- Mixed-currency consolidated columns: document currency + per-line
  `field_currency` only, no column-level handling.
