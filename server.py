#!/usr/bin/env python3
"""BukuKeu entrypoint: `python3 server.py` (PORT env, default 3000).

Web layer is Flask (`app/` package — config/parser/metrics/summary/
extraction/storage/routes). This module keeps the runnable entrypoint and
re-exports the symbols used by test_server.py and other tooling.
"""
import os

from app import create_app
from app.config import MAX_BYTES, MAX_PAGES, VERSION
from app.extraction import _extract_paged, _join_pages, _ocr_pdf, extract_pdf_text
from app.metrics import _ratio, compute_metrics
from app.parser import (
    CANONICAL, CURRENCIES, FIELDS, FIELD_REGION, NUM_RE, SCALE_PATTERNS, SKIP_IF,
    STATEMENT_HEADINGS, _label_before, _level, amounts_in_line, currency_in_line,
    detect_currency, detect_period, detect_period_months, detect_scale,
    first_value_in_line, parse_financials, parse_number, statement_regions,
)
from app.storage import (
    _REJECT_KEYS, _clamscan, _content_fingerprint, _pdf_active_content, _slug,
    _upload_dir, archive_upload, log_failure, validate_upload,
)
from app.summary import fmt, llm_summary, template_summary

app = create_app()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", "3000"))
    print(f"BukuKeu server at http://localhost:{port}/", flush=True)
    app.run(host="", port=port, threaded=True)
