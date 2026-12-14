# Project — BukuKeu

## Goal

Help users read stock financial reports fast: upload a PDF report, get the
key financials, ratios, and reporting currency extracted automatically —
locally, deterministically, without inventing numbers.

## Status

Current version **V1.0.0-alpha.13** (see [CHANGELOG.md](CHANGELOG.md)). Runs on
Termux (`PORT=3000 python3 server.py`, http://localhost:3000/).
Self-check: `python3 test_server.py` → `ALL CHECKS PASS`.
Post-cleanup state (2026-12-14): local PDFs removed (`corpus/*.pdf`,
`uploads/`, root TOSK fixture) and `corpus/` gitignored — folder is core
program only (~4M). Public remote: `codex31/bukukeu` (brand BukuKeu).
Golden eval is dormant (7 SKIP) until report PDFs are re-copied into `corpus/` locally; `test_server.py`
still passes (real-PDF/corpus checks skip when fixtures absent).

## Milestones

- [x] **0.0.1** — PDF upload screen (drag-drop/browse, mobile-first);
  backend PDF text extraction; ID+EN NLP extraction of financials; scale
  detection; ratios; template summary + optional LLM; results panel.
- [x] **0.1.0** — Currency detection (IDR/USD/EUR/… with evidence and
  confidence, never guessed); `VERSION` + SemVer policy; git repo + tags;
  project docs (README/AGENTS/ARCHITECTURE/PROJECT/CHANGELOG).
- [x] **0.1.1** — Real TOSK report (`LK TOSK 30 Jun 2025.pdf`, gitignored
  local fixture) used as regression test; fixed subtotal-label matching
  (assets/liabilities), `Kas dan bank` cash label, prose-EBITDA guard.
- [x] **0.1.2** — Equity prefers total incl. non-controlling interest over
  attributable-to-parent subtotal (attributable kept as fallback).
- [x] **0.2.0** — Structure-aware NLP: statement regions, hierarchy-aware
  candidate scoring, reporting-period + period-column picking, derived grand
  totals (current+non-current, attributable+NCI); `period`/`field_meta`/
  `components` API output.
- [x] **0.2.1** — Fix: upload API returns `period`/`field_meta`/`components`
**Version 0.9.0** — Stage C round 1 (no opt-out during NLP training phase): both consent checkboxes/gates removed, uploads always archived, LLM summary always attempted when configured; `DELETE /api/files/<stored_as>` retention endpoint; request logging restored; atomic sidecar writes; pinned `requirements.txt`.
- [x] **0.3.0** — Period-consistent ratios: prior-column comparatives
  captured (avg assets/equity), interim periods annualized (×12/months);
  `roa_period`/`roe_period`/`asset_turnover_period` + `comparatives` output.
- [x] **0.3.1** — Golden-set eval harness (`eval_reports.py` + `corpus/` pairs):
  field/currency/period/metrics accuracy vs hand-checked ground truth.
**0.9.0 (Stage C round 1)** — user decision: remove both checkboxes. Storage always on (PDF + sidecar per accepted upload, training corpus); LLM summary always attempted when `OPENAI_API_KEY` set. New `DELETE /api/files/<stored_as>` endpoint (basename-guarded, removes PDF + sidecar). `log_message` override removed (requests logged to server log). Sidecar written via tmp + `os.replace`. Deferred: subprocess parse isolation, LLM summary-number verification, module split, bind/auth (A2).

**0.10.0 (Stage D)** — audit Stage 2 leftovers: cost-of-sales / dash-for-zero / note-join / EPS-decimal accuracy fixes with regression tests; text-mixed year headers (pure rows any width, radius stays 30); negative-equity ratios → null; `debt_to_equity` → `liabilities_to_equity`; `balance_diff`/`balance_ok` metrics; frontend polish (`:focus-within` drop zone, fetch timeout, health version, balance row). Deferred to Stage E: per-row manual correction + ratio recalc, source viewer, export, multi-company compare, OCR, subprocess isolation, LLM-number verification.

**0.11.0 (Stage E)** — audit Stage 4 product features: source viewer (per-field `page`+`score` meta, `GET /api/files/<stored_as>`, evidence click → PDF page), editable fields + `POST /api/recalc` server-side ratio recompute, cash-flow fields + `current_ratio`/`revenue_growth`/`net_income_growth`, CSV/JSON export + previous-vs-current comparison, ENG OCR fallback (`pdftoppm`+`tesseract`, 50pp/200dpi) for scanned PDFs, confidence badges. Deferred: subprocess parse isolation, LLM summary-number verification, module split, bind/auth (A2).

**0.11.1** — field display fix: formatted M/B/T values by default; raw-number editing gated behind an "Edit values" toggle with a Reset-to-extracted button (0.11.0 inputs were always editable and unformatted).

**0.11.2** — hotfix: restore `tr`/`c1` creation in `fieldsTable` deleted by the 0.11.1 edit (upload crashed on result render). Runtime-verified with a DOM-stub execution of both display modes.

**0.12.0** — result layout: Ratios section moved above Source lines; Edit values/Reset manual-correction UI removed entirely (values display-only, formatted; server `/api/recalc` endpoint retained unused).

**0.13.0** — server `POST /api/recalc` endpoint removed (handler + dispatch + HTTP tests), completing manual-correction removal; `compute_metrics` now runs only at upload time.

**0.13.1** — CF extraction fix for Bumi-style bilingual statements (`Kas Neto …` / `Net Cash Flows …`, label split across lines via joined-pair fallback); regression unit added. Golden set unchanged 6/6.

**1.0.0-alpha.1** — Flask restructure (Pre-Alpha): `app/` package (config/parser/metrics/summary/extraction/storage/routes + `create_app` factory), `server.py` entrypoint shim; `http.server` Handler/`parse_multipart` removed, JSON 404/413 handlers preserve API shapes. Parser logic moved verbatim; golden set 6/6, `test_server.py` ALL CHECKS PASS. Known simplification: slow-client timeout dropped with stdlib server.

**1.0.0-alpha.2** — bugfix: prior-column value captured for descending year headers (current year first column); fixes `n/a` Net Income Growth on Bumi-style reports. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.3** — bugfix: `parse_number` no longer crashes (HTTP 500) on mixed-separator amounts like `39,873.063.858`; repeated decimal points collapse, unparseable tokens return `None`. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.4** — bugfixes from Wijaya Karya Q3-2026 report: parenthesized company names (`PT … (Persero) Tbk`) detected; `Jumlah … Jangka Pendek/Panjang` + `Jumlah Aset Tidak Lancar` component labels matched (current ratio computes); EBITDA requires amount row (covenant prose no longer yields bogus value). Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.5** — parser engine upgrade: regex + rapidfuzz + financial ontology (`app/ontology.py`). Fuzzy second-opinion label matching (token_sort, cutoff 88) catches synonyms/typos/word-order regex misses; regex remains primary, fuzzy-only wins tagged in field_meta. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.6** — NLTK joins parser combo (regex + rapidfuzz + nltk): `normalize_label` tokenize+stem both sides of fuzzy match (hyphen/apostrophe variants, singular/plural), no nltk_data needed, stdlib fallback. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.7** — Derived EBITDA when report has no EBITDA amount row (Wijaya Karya Q3-2026: only covenant-ratio mentions, direct-method CF): operating income + D&A expense-note amounts (first column, value-deduped, accumulated/discount/unamortized excluded), tagged `match: derived`; absent D&A notes → stays `n/a`. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.8** — Failure mining: partial/failed parses logged to `failures.jsonl` (missing/low-score fields, balance mismatch, errors); `mine_failures.py` aggregates and proposes unknown amount-line labels as candidate ontology phrases. No auto-retraining — human approves phrases before they land. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.9** — Local semi-auto retrain: miner suggests a field per candidate label (stemmed token containment + token_sort, polarity-safe), `--write` emits `proposals.json`, human-approved `--apply` inserts phrases into the ontology. No LLM, no auto-apply. Golden set 6/6, `test_server.py` ALL CHECKS PASS.

**1.0.0-alpha.10** — Frontend upload progress bar (XHR upload % then indeterminate analyzing state) and refresh-proof results: last analysis persists in `localStorage` and restores on reload. `test_server.py` ALL CHECKS PASS.
**1.0.0-alpha.11** — Baramulti Suksessarana parse fixes: wrapped `(Dipindahkan)` cash-flow fragments, spaced-paren negatives, `laba periode berjalan`, other-operating-income guard. Golden set 7/7 PASS; `test_server.py` ALL CHECKS PASS.
**1.0.0-alpha.12** — Brand renamed LapKeu → BukuKeu; repo cleanup before first push (local PDFs removed, `corpus/` gitignored, golden eval dormant 7 SKIP until PDFs re-copied locally); first public GitHub release `codex31/bukukeu`. Docs corrected to post-cleanup state; `test_server.py` ALL CHECKS PASS.
**1.0.0-alpha.13** — Fix #1: README opening paragraph still advertised V1.0.0-alpha.11 (missed in the alpha.12 bump); corrected, all version displays unified on alpha.13. `test_server.py` ALL CHECKS PASS.

- [x] **0.4.0** — Dataset variety tuning (BCA/NVDA/Toyota/Nestle/Mandiri IR): layout preference, space-grouped amounts, CHF, scoring bonuses, bare-Sales, scale-by-frequency, period override. Golden set 6/6 PASS.
- [x] **0.5.0** — Upload archive for training corpus: validated PDFs stored in `uploads/` renamed `{company}_{year}_{currency}_{ts}_{sha12}.pdf` + sidecar JSON; object-tree active-content rejection, optional ClamAV, sha256 dedupe. Rejected files never stored.
- [x] **0.6.0** — `content_fingerprint` (company+period+currency+fields hash) in sidecar/response: visually-different copies of same statement both stored, grouped for dataset dedupe.
- [x] **0.7.0** — Bank-format fallback: `Pendapatan Bunga` → revenue, `Pendapatan (Beban) Bunga Bersih` → gross_profit when sales/COGS labels absent (monthly publications); EPS stays absent (no per-share line).
- [x] **0.7.1** — Audit Stage A: Content-Length rejection + handler timeout; scale ±`-an` + header-priority; net-loss labels; heading-anchored `bulanan`; frontend upload lock / stale-clear / evidence / privacy notice. (Localhost bind deferred by decision.)
- [x] **0.8.0** — Audit Stage B: storage consent opt-in (`save_consent` / `LAPKEU_ARCHIVE=1`), LLM opt-out checkbox + untrusted-excerpt prompt delimiters, fail-closed structure scan (depth 100; BCA corpus depth 43), ClamAV-error 502, generic error messages, 500-page cap. Embedded files flagged not rejected. Deferred Stage C: retention/delete, parse isolation, summary-number verification, localhost bind.

## Roadmap (backlog, unordered)

- Per-year field sets (full multi-year extraction beyond the period column).
- Mixed-currency statements at column level.
- External LLM: out of scope by user directive (2026-12-14) — deterministic local pipeline only; dormant `llm_summary` code retained untouched.
- Auth/multi-user — only if deployment scope demands it (YAGNI until then).

### Stage E plan (audit Stage 4: product features)
- Source viewer: evidence line → jump to source page/region in the uploaded PDF.
- Per-row manual correction: edit any extracted field, ratios recomputed client-side (`compute_metrics` parity) or via re-POST.
- Export: CSV/JSON download of fields+metrics; multi-company comparison view (two uploads side by side).
- Cash-flow figures (operating/investing/financing), YoY growth, current ratio — new fields/metrics once labels verified on corpus.
- OCR for scanned PDFs (currently 422); confidence badge per field.
- Infra: subprocess parse isolation, LLM summary-number verification, module split, bind/auth (A2, only if deployment demands).

## Known limits

- Scanned PDF → ENG OCR fallback when `pdftoppm`+`tesseract` installed (first 50 pages); otherwise 422. Multi-year tables take first number after label.
- `1.234` treated as ID thousands (EN decimal misreads; main impact EPS).
- LLM is optional and off without `OPENAI_API_KEY` (dormant in the current deployment); template summary is the guaranteed path.

## Principles

- Boring over clever: Flask + `pypdf` (+ rapidfuzz/nltk parser layers), single-file frontend, no build step.
- Deterministic extraction first; LLM only summarizes extracted data.
- Every change: SemVer bump + CHANGELOG entry + green self-check (see
  [AGENTS.md](AGENTS.md)).
