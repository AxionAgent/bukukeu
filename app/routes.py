"""Flask routes: index page, health, PDF upload/parse, archived file viewer/delete."""
import os

from flask import Blueprint, jsonify, request, send_file

from .config import INDEX_HTML, MAX_BYTES, MAX_PAGES, VERSION
from .extraction import _extract_paged
from .metrics import compute_metrics
from .parser import FIELDS, parse_financials
from .storage import _upload_dir, archive_upload, log_failure, validate_upload
from .summary import llm_summary, template_summary

bp = Blueprint("main", __name__)


@bp.get("/")
@bp.get("/index.html")
def index():
    try:
        return send_file(INDEX_HTML, mimetype="text/html; charset=utf-8")
    except OSError:
        return jsonify(error="index.html not found"), 404


@bp.get("/api/health")
def health():
    return jsonify(ok=True, version="V" + VERSION, llm=bool(os.environ.get("OPENAI_API_KEY")))


@bp.post("/api/upload")
def upload():
    up = request.files.get("pdf")
    if up is None:
        return jsonify(error="Field 'pdf' is required"), 400
    filename = up.filename or "upload.pdf"
    data = up.read()
    if not data:
        return jsonify(error="Field 'pdf' is required"), 400
    if not data[:5].startswith(b"%PDF-"):
        return jsonify(error="File is not a PDF"), 400
    if len(data) > MAX_BYTES:
        return jsonify(error="File too large. Max 25MB"), 413
    verdict = validate_upload(data)
    if not verdict["ok"]:
        return jsonify(error=verdict["error"], filename=os.path.basename(filename),
                       scan=verdict["scan"], active_content=verdict["active_content"]), verdict["code"]

    def _try_archive(parsed_, pages_):
        try:
            return archive_upload(data, filename, parsed_, pages_, verdict)
        except Exception as e:
            print(f"archive failed: {e}", flush=True)
            return {"stored_as": None, "sha256": None, "duplicate": False,
                    "content_fingerprint": None, "archive_error": "storage unavailable"}

    try:
        text, pages, line_pages = _extract_paged(data)
    except Exception as e:
        print(f"extract failed: {e}", flush=True)
        return jsonify(error="Could not extract text from this PDF"), 422
    if pages > MAX_PAGES:
        return jsonify(error=f"Too many pages (max {MAX_PAGES})", filename=os.path.basename(filename),
                       pages=pages, scan=verdict["scan"]), 422
    if len(text.strip()) < 50:
        arch = _try_archive(None, pages)
        log_failure(arch["stored_as"], [], None, None, "no extractable text")
        return jsonify(error="No extractable text found (OCR unavailable or found no text).",
                       filename=os.path.basename(filename), pages=pages, stored_as=arch["stored_as"],
                       sha256=arch["sha256"], duplicate=arch["duplicate"],
                       content_fingerprint=arch.get("content_fingerprint"), scan=verdict["scan"],
                       **({"archive_error": arch["archive_error"]} if "archive_error" in arch else {})), 422
    try:
        parsed = parse_financials(text, line_pages)
    except Exception as e:
        log_failure(None, [], None, None, f"parse: {e}")
        raise
    arch = _try_archive(parsed, pages)
    metrics = compute_metrics({**parsed["fields"], **parsed["components"]},
                              parsed.get("comparatives"), parsed["period"].get("months"))
    _low = {f: m["score"] for f, m in parsed["field_meta"].items()
            if isinstance(m.get("score"), (int, float)) and m["score"] < 60}
    _missing = [f for f in FIELDS if f not in parsed["fields"] and f not in parsed["components"]]
    if _missing or _low or metrics.get("balance_ok") is False:
        log_failure(arch["stored_as"], _missing, metrics.get("balance_ok"), _low)
    source, summary, llm_error = "nlp-template", template_summary(parsed, metrics), None
    try:
        llm = llm_summary(parsed, metrics, text)
        if llm:
            source, summary = "llm:" + os.environ.get("OPENAI_MODEL", "gpt-4o-mini"), llm
    except Exception as e:
        print(f"llm failed: {e}", flush=True)
        llm_error = "AI summary failed; used NLP summary"
    return jsonify({
        "filename": os.path.basename(filename),
        "pages": pages,
        "chars": len(text),
        "company": parsed["company"],
        "years": parsed["years"],
        "scale": parsed["scale"],
        "currency": parsed["currency"],
        "field_currency": parsed["field_currency"],
        "fields": parsed["fields"],
        "evidence": parsed["evidence"],
        "period": parsed["period"],
        "field_meta": parsed["field_meta"],
        "components": parsed["components"],
        "comparatives": parsed["comparatives"],
        "metrics": metrics,
        "summary": summary,
        "summary_source": source,
        "stored_as": arch["stored_as"],
        "sha256": arch["sha256"],
        "duplicate": arch["duplicate"],
        "content_fingerprint": arch.get("content_fingerprint"),
        "scan": verdict["scan"],
        **({"archive_error": arch["archive_error"]} if "archive_error" in arch else {}),
        **({"llm_error": llm_error} if llm_error else {}),
        "excerpt": text[:4000],
    })


def _safe_target(name):
    """Resolve an archived filename inside the upload dir, or None (traversal guard)."""
    if not name.endswith(".pdf") or "/" in name or "\\" in name or ".." in name:
        return None
    folder = os.path.abspath(_upload_dir())
    target = os.path.abspath(os.path.join(folder, name))
    if os.path.dirname(target) != folder or not os.path.isfile(target):
        return None
    return target


@bp.get("/api/files/<name>")
def get_file(name):
    target = _safe_target(name)
    if target is None:
        return jsonify(error="not found"), 404
    try:
        return send_file(target, mimetype="application/pdf")
    except OSError:
        return jsonify(error="not found"), 404


@bp.delete("/api/files/<name>")
def delete_file(name):
    target = _safe_target(name)
    if target is None:
        return jsonify(error="not found"), 404
    os.remove(target)
    sidecar = target[:-4] + ".json"
    if os.path.isfile(sidecar):
        os.remove(sidecar)
    return jsonify(deleted=name)
