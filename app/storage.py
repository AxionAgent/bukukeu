"""Upload validation (active-content scan, ClamAV) + training-corpus archive."""
import datetime
import hashlib
import io
import json
import os
import re
import shutil
import subprocess


# --- upload validation + archive (training corpus) ---
# ponytail: stored PDFs are inert here (pypdf parses, never executes); defense is
# structured active-content scan + optional ClamAV when installed. Upgrade: serve
# quarantined files only after clean scan, add ClamAV daemon for large volumes.
_REJECT_KEYS = frozenset({"/JavaScript", "/JS", "/Launch"})


def _upload_dir():
    return os.environ.get("UPLOAD_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "uploads")


def _slug(s, fallback="report", limit=48):
    s = re.sub(r"[^a-z0-9]+", "-", (s or "").lower()).strip("-")
    return s[:limit].strip("-") or fallback


def _pdf_active_content(data):
    """Structured scan of PDF object tree (raw byte scan false-positives on compressed streams)."""
    hits = set()
    try:
        from pypdf import PdfReader
        from pypdf.generic import ArrayObject, DictionaryObject, IndirectObject
        reader = PdfReader(io.BytesIO(data))
    except Exception:
        return {"structure_unreadable_by_pypdf"}
    seen = set()

    def walk(obj, depth=0):
        if depth > 100:
            hits.add("structure_too_deep")
            return
        if isinstance(obj, IndirectObject):
            key = (obj.idnum, obj.generation)
            if key in seen:
                return
            seen.add(key)
            try:
                obj = obj.get_object()
            except Exception:
                hits.add("scan_failed")
                return
        if isinstance(obj, DictionaryObject):
            if str(obj.get("/S", "")) == "/JavaScript":
                hits.add("/JavaScript")
            for k, v in obj.items():
                ks = str(k)
                if ks in ("/JavaScript", "/JS", "/Launch", "/EmbeddedFiles", "/EmbeddedFile", "/RichMedia", "/XFA"):
                    hits.add(ks)
                walk(v, depth + 1)
        elif isinstance(obj, (list, tuple, ArrayObject)):
            for v in obj:
                walk(v, depth + 1)

    try:
        walk(reader.trailer.get("/Root"))
    except Exception:
        hits.add("scan_failed")
    for p in reader.pages:
        try:
            walk(p.get_object())
        except Exception:
            hits.add("scan_failed")
    return hits


def _clamscan(data):
    exe = shutil.which("clamscan")
    if not exe:
        return {"engine": None, "status": "unavailable"}
    try:
        proc = subprocess.run([exe, "--no-summary", "-"], input=data, capture_output=True, timeout=120)
    except Exception:
        return {"engine": "clamav", "status": "error"}
    if proc.returncode == 0:
        return {"engine": "clamav", "status": "clean"}
    if proc.returncode == 1:
        return {"engine": "clamav", "status": "infected"}
    return {"engine": "clamav", "status": "error"}


def validate_upload(data):
    active = _pdf_active_content(data)
    bad = active & _REJECT_KEYS
    scan = _clamscan(data)
    info = {"scan": scan["status"], "scan_engine": scan["engine"], "active_content": sorted(active)}
    if bad:
        return {**info, "ok": False, "code": 422, "error": f"Rejected: PDF contains active content ({', '.join(sorted(bad))}); uploads must be passive documents"}
    if "structure_unreadable_by_pypdf" in active:
        return {**info, "ok": False, "code": 422, "error": "Rejected: could not read PDF structure"}
    if active & {"scan_failed", "structure_too_deep"}:
        return {**info, "ok": False, "code": 422, "error": "Rejected: PDF structure too complex to scan safely"}
    if scan["status"] == "infected":
        return {**info, "ok": False, "code": 400, "error": "Rejected: malware detected (ClamAV)"}
    if scan["status"] == "error":
        return {**info, "ok": False, "code": 502, "error": "Rejected: virus scan failed; try again later"}
    return {**info, "ok": True}


def _content_fingerprint(parsed):
    """Hash of parsed statement content (company+period+currency+fields).

    Byte sha256 differs on visual-only changes (font/color); this groups
    same-statement uploads for dataset dedupe without dropping layout variants.
    None when no fields parsed (avoids colliding all no-text PDFs).
    """
    if not parsed or not parsed.get("fields"):
        return None
    canon = {
        "company": re.sub(r"\s+", " ", (parsed.get("company") or "").strip().lower()),
        "currency": (parsed.get("currency") or {}).get("code"),
        "period": parsed.get("period"),
        "fields": parsed["fields"],
    }
    return hashlib.sha256(json.dumps(canon, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

def archive_upload(data, filename, parsed, pages, verdict):
    """Store validated PDF under a content-derived name + sidecar metadata JSON. Dedupes by sha256."""
    sha = hashlib.sha256(data).hexdigest()
    fp = _content_fingerprint(parsed)
    folder = _upload_dir()
    os.makedirs(folder, exist_ok=True)
    existing = next((n for n in os.listdir(folder) if n.endswith(f"_{sha[:12]}.pdf")), None)
    if existing:
        return {"stored_as": existing, "sha256": sha, "duplicate": True, "content_fingerprint": fp}
    parsed = parsed or {}
    company = parsed.get("company")
    stem_src = company or os.path.splitext(os.path.basename(filename or ""))[0]
    year = (parsed.get("period") or {}).get("year") or "na"
    ccy = ((parsed.get("currency") or {}).get("code") or "na").lower()
    now = datetime.datetime.now()
    stored_as = f"{_slug(stem_src)}_{year}_{ccy}_{now:%Y%m%d-%H%M%S}_{sha[:12]}.pdf"
    try:
        with open(os.path.join(folder, stored_as), "xb") as fh:
            fh.write(data)
    except FileExistsError:
        return {"stored_as": stored_as, "sha256": sha, "duplicate": True, "content_fingerprint": fp}
    meta = {
        "original_filename": os.path.basename(filename or ""),
        "stored_as": stored_as,
        "sha256": sha,
        "content_fingerprint": fp,
        "size_bytes": len(data),
        "pages": pages,
        "uploaded_at": now.isoformat(timespec="seconds"),
        "company": company,
        "currency": (parsed.get("currency") or {}).get("code"),
        "period": parsed.get("period"),
        "fields": parsed.get("fields"),
        "scan": verdict,
    }
    _sidecar = os.path.join(folder, stored_as[:-4] + ".json")
    with open(_sidecar + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)
    os.replace(_sidecar + ".tmp", _sidecar)
    return {"stored_as": stored_as, "sha256": sha, "duplicate": False, "content_fingerprint": fp}


def log_failure(stored_as, missing, balance_ok=None, low_score=None, error=None):
    """Append one JSONL line per partial/failed parse (failure-mining corpus).

    ponytail: append-only, never raises — logging must not fail an upload.
    Read by mine_failures.py; proposals reviewed by a human before
    phrases land in app/ontology.py."""
    entry = {"ts": datetime.datetime.now(datetime.timezone.utc).isoformat(),
             "stored_as": stored_as, "missing": missing, "balance_ok": balance_ok,
             "low_score": low_score or {}, "error": error}
    try:
        path = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "failures.jsonl")
        with open(path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(entry, ensure_ascii=False) + "\n")
    except OSError:
        pass
