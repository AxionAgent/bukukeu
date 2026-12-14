# AGENTS.md — working in BukuKeu

## Ground rules

- Frontend work: follow the design-skill rules in the global `~/AGENTS.md`
  before touching `index.html`.
- Internet research: Firecrawl first (global rules). Never plain curl/scrape
  for web content.
- Read `skill://lapkeu-termux-dev` before Termux run/test work — its pitfalls
  are binding (port 3000 TIME_WAIT, kill server by explicit PID with simple
  separate commands, no `/tmp` scratch, `node --check` needs a real file).

## Stack constraints (don't regress)

- Backend: Flask + `pypdf` (`requirements.txt` also pins `rapidfuzz`/`nltk`
  parser layers). No new dependencies without explicit approval.
  Single-file frontend, no build step.
- Deterministic NLP regex extraction (ID + EN labels) runs **before** any
  LLM. LLM summary may use only extracted fields/ratios/currency — never
  invent numbers — and must fall back to the template on failure. The
  existing `llm_summary` code is dormant (no key configured; user
  directive 2026-12-14: no external LLM — do not wire one up).
- Frontend renders PDF-derived text via DOM `textContent`/`createElement`
  only. **Never `innerHTML`** (XSS from document text).
- Currency: never guess. No evidence or a tie → `code: null`,
  `confidence: "none"`. See `detect_currency` in `app/parser.py`
  (re-exported via the `server.py` shim).
- Known limits: scanned PDF → ENG OCR fallback (`pdftoppm` + `tesseract`)
  when installed, else 422; multi-year tables take the first
  number after the label; `1.234` is treated as ID thousands.
- Repo hygiene: `corpus/*.pdf`, `uploads/`, `failures.jsonl`,
  `proposals.json`, and `server.log` are gitignored local/runtime files —
  never commit PDFs or big binaries. Tracked `corpus/*.expected.json`
  pins stay tracked; new files under `corpus/` are ignored unless forced.

## Versioning (every update)

SemVer `MAJOR.MINOR.PATCH`, single source of truth: [`VERSION`](VERSION).

1. Decide bump: PATCH = fixes/docs, MINOR = features, MAJOR = breaking.
2. Update `VERSION`, the displayed `V<x.y.z>` in `index.html`
   (title + `<h1>`), and add a dated entry at the top of
   [CHANGELOG.md](CHANGELOG.md) (move `## [Unreleased]` content into it).
3. Update the version asserts in `test_server.py` if the version changed.
4. Run `python3 test_server.py` — must print `ALL CHECKS PASS`.
5. Commit only your own changes (eval `commit` namespace, not
   `git add`/`git commit -a`), then tag: `git tag vX.Y.Z`.
6. Restart the port-3000 server and verify `GET /api/health` reports the
   new version.

## Run / test

```sh
PORT=3000 python3 server.py > server.log 2>&1 &   # background, then curl /api/health
python3 test_server.py                            # self-check (ephemeral port)
```

Optional LLM via `OPENAI_API_KEY` / `OPENAI_MODEL` / `OPENAI_BASE_URL`;
without a key `summary_source` is `nlp-template`.

## Docs to keep current

`README.md` (run/API), `ARCHITECTURE.md` (design), `PROJECT.md`
(status/roadmap), `CHANGELOG.md` (history). Update them in the same commit
as the behavior change they describe.
