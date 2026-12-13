"""PDF text extraction (pypdf preferred, layout mode, OCR fallback)."""
import io
import os
import re
import shutil
import subprocess
import tempfile


def _join_pages(pages_text):
    lines, line_pages = [], []
    for _pi, _pt in enumerate(pages_text):
        for _ln in (_pt or "").splitlines():
            lines.append(_ln)
            line_pages.append(_pi + 1)
    return "\n".join(lines), line_pages


def _ocr_pdf(data):
    # ponytail: ENG-only, 200dpi, first 50 pages — scanned statements are usually short.
    # Upgrade: per-page language detection, higher DPI for small print.
    if not (shutil.which("pdftoppm") and shutil.which("tesseract")):
        return None
    try:
        with tempfile.TemporaryDirectory() as _td:
            _src = os.path.join(_td, "in.pdf")
            with open(_src, "wb") as _fh:
                _fh.write(data)
            _pre = os.path.join(_td, "p")
            _r = subprocess.run(["pdftoppm", "-png", "-r", "200", "-f", "1", "-l", "50", _src, _pre],
                                capture_output=True, timeout=180)
            if _r.returncode != 0:
                return None
            _imgs = sorted(f for f in os.listdir(_td) if f.startswith("p-") and f.endswith(".png"))
            _pages = []
            for _img in _imgs:
                _o = subprocess.run(["tesseract", os.path.join(_td, _img), "stdout", "-l", "eng"],
                                    capture_output=True, timeout=60)
                _pages.append(_o.stdout.decode("utf-8", "replace") if _o.returncode == 0 else "")
    except Exception:
        return None
    if not _pages or len("\n".join(_pages).strip()) < 50:
        return None
    _text, _lp = _join_pages(_pages)
    return _text, len(_pages), _lp


def _extract_paged(data):
    def _pdftotext():
        proc = subprocess.run(["pdftotext", "-layout", "-", "-"], input=data, capture_output=True, timeout=60)
        if proc.returncode != 0:
            return None
        return proc.stdout.decode("utf-8", "replace")

    def _layout_pages(layout):
        _parts = layout.split("\f")
        if _parts and not _parts[-1].strip():
            _parts.pop()
        return _join_pages(_parts)

    def _done(text, pages, line_pages):
        if len(text.strip()) < 50:
            _ocr = _ocr_pdf(data)
            if _ocr:
                return _ocr
        return text, pages, line_pages

    try:
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or "") for p in reader.pages]
        text, line_pages = _join_pages(pages)
    except Exception:
        layout = _pdftotext()
        if layout is None:
            raise ValueError("Could not read PDF (corrupt or unsupported?)")
        _t, _lp = _layout_pages(layout)
        return _done(_t, 0, _lp)
    # ponytail: pypdf splits label/amount columns into blocks on some bank PDFs (Mandiri IR);
    # symptom = long runs of amounts-only lines -> prefer -layout pairing. Upgrade: layout-aware table parse.
    _amt_only = re.compile(r"^[\d.(),\-–—\s/]+$")
    _run = _best = 0
    for _ln in text.splitlines():
        if _ln.strip() and any(c.isdigit() for c in _ln) and _amt_only.match(_ln.strip()):
            _run += 1
            _best = max(_best, _run)
        elif _ln.strip():
            _run = 0
    if _best >= 12:
        layout = _pdftotext()
        if layout and len(layout) > len(text) * 0.5:
            _t, _lp = _layout_pages(layout)
            return _done(_t, len(pages), _lp)
    return _done(text, len(pages), line_pages)


def extract_pdf_text(data):
    text, pages, _lp = _extract_paged(data)
    return text, pages
