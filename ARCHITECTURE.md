# Architecture — LapKeu

Single-page frontend (`index.html`) + stdlib Python backend (`server.py`,
stdlib + `pypdf`), served on port 3000. No framework, no build step, no
database. See [README.md](README.md) for usage and [PROJECT.md](PROJECT.md)
for roadmap/limits.

## Data flow

```mermaid
flowchart LR
  U[Browser: index.html<br/>drag-drop / browse] -->|POST /api/upload multipart pdf| S[server.py Handler]
  S --> V{Validate<br/>%PDF- magic, ≤25MB}
  V -->|invalid| E[400 / 413 JSON error]
  V --> X[extract_pdf_text<br/>pypdf, fallback pdftotext]
  X -->|text < 50 chars| E2[422 scanned PDF, needs OCR]
  X --> P[parse_financials<br/>labels, numbers, scale, currency]
  P --> M[compute_metrics<br/>margins, ROA/ROE, DER, turnover]
  M --> T[template_summary]
  M -.->|OPENAI_API_KEY set| L[llm_summary<br/>extracted JSON only]
  L -->|failure| T
  T --> R[JSON: fields, evidence, metrics,<br/>currency, summary, excerpt]
  L --> R
  R --> F[Frontend renders via DOM<br/>textContent only]
```

## Components (`server.py`)

| Piece | Role |
|---|---|
| `extract_pdf_text(data)` | `pypdf.PdfReader` text per page; fallback `pdftotext -layout - -`. |
| `parse_number(token)` | ID `1.234.567,89`, EN `1,234,567.89`, thousands, decimals, `(1,234)` negatives. Single-separator 3-digit (`1.234`) = ID thousands (documented misread risk for EN decimals). |
| `first_value_in_line(line)` | First number after a label; skips a leading year column. |
| `detect_scale(text)` | `dalam jutaan/miliaran/triliunan/ribuan`, `in millions/billions/trillions/thousands` → multiplier. EPS is never scaled. |
| `FIELDS` / `SKIP_IF` | ID+EN label regexes (revenue … EPS); lines containing `lain-lain`/`other` skipped. |
| `compute_metrics(f)` | Net/gross/operating margin, ROA, ROE, debt/equity, asset turnover (4dp, `None` on missing/0 denominator). |
| `template_summary` / `llm_summary` | Deterministic summary always available; LLM (OpenAI-compatible, 30s timeout) only rephrases extracted JSON, falls back to template with `llm_error`. |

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
years, scale, currency, field_currency, fields, evidence, metrics, summary,
summary_source, excerpt}` (+ `llm_error` when the LLM failed). Errors:
`400` non-PDF/missing field, `413` >25MB, `422` no extractable text.

## Security notes

- PDF magic-byte + size validation before parsing; parser errors → 422.
- Frontend never injects PDF text as HTML (DOM `textContent` only) — report
  text is untrusted input.
- LLM prompt contains only extracted fields/ratios/currency + excerpt, with
  an explicit no-invented-numbers instruction; failure degrades safely.

## Known limits

- Scanned/image PDFs → 422 (no OCR pipeline yet).
- Comparative tables: period column picked when header years detected
  (prior column captured as `comparatives` for average balances); otherwise
  first amount column. Full per-year field sets not extracted.
- Mixed-currency consolidated columns: document currency + per-line
  `field_currency` only, no column-level handling.
