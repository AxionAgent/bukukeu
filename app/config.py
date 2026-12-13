"""Runtime settings: paths, upload limits, version label."""
import os

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BYTES = 25 * 1024 * 1024
MAX_PAGES = 500  # audit: bound cost (corpus max ~85pp)


def _load_version():
    try:
        return open(os.path.join(BASE_DIR, "VERSION")).read().strip()
    except OSError:
        return "0.0.0"


VERSION = _load_version()
INDEX_HTML = os.path.join(BASE_DIR, "index.html")
