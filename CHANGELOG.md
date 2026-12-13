# Changelog

All notable changes to LapKeu are documented here. Format follows
[Keep a Changelog](https://keepachangelog.com/); versions follow
[Semantic Versioning](https://semver.org/) — `MAJOR.MINOR.PATCH`:
PATCH = fixes/docs, MINOR = backward-compatible features,
MAJOR = breaking changes. Single source of truth: [`VERSION`](VERSION).

## [Unreleased]

## [0.1.0] - 2026-12-13

### Added

- Currency detection: reports whether figures are in Rupiah (IDR), USD, or
  another currency (EUR, SGD, HKD, AUD, GBP, JPY, CNY, MYR), with
  `confidence` and `evidence[]`. Priority: presentation-currency statement →
  scale phrase (`disajikan dalam jutaan Rupiah`) → document voting; unknown
  instead of guessing. Per-field `field_currency` overrides from the
  evidence line. API keys `currency` + `field_currency`; summary prefixes
  amounts (`IDR 1.23T`); frontend shows currency in the result meta line.
- SemVer: `VERSION` file as single source (server `/api/health` reads it),
  git tags `vX.Y.Z`, and this changelog.
- Project docs: `README.md`, `AGENTS.md`, `ARCHITECTURE.md`, `PROJECT.md`.

### Fixed

- Stray build/runtime artifacts (`__pycache__/`, `server.log`) removed from
  version control; `.gitignore` added.

## [0.0.1] - 2026-12-12

### Added

- PDF upload screen: drag-drop and tap/click browse, PDF-only + 25MB client
  validation, responsive/mobile-first, accessible status announcements.
- Backend `POST /api/upload`: PDF text extraction (`pypdf`, `pdftotext`
  fallback), ID+EN label NLP extraction (revenue, profits, EBITDA, assets,
  liabilities, equity, cash, EPS), ID/EN number parsing, presentation-scale
  detection, ratios (margins, ROA, ROE, debt/equity, asset turnover).
- Summary: deterministic template from extracted fields; optional
  OpenAI-compatible LLM summary (`OPENAI_API_KEY`) with template fallback.
- Results panel: financials + ratios tables, evidence, excerpt.
- Self-check `test_server.py` (number parsing, extraction, HTTP E2E).

[Unreleased]: https://example.invalid/lapkeu/compare/v0.1.0...HEAD
[0.1.0]: https://example.invalid/lapkeu/compare/v0.0.1...v0.1.0
[0.0.1]: https://example.invalid/lapkeu/releases/tag/v0.0.1
