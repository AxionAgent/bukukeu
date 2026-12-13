"""Financial-statement label ontology: normalized canonical phrases per field (ID + EN).

Second opinion beside the regex FIELDS patterns in app/parser.py: line labels
that regex misses (synonyms, word order, typos) are fuzzy-matched against these
phrases with rapidfuzz token_sort_ratio. Single-token fields (ebitda, eps) are
regex-only by design — one-word fuzzy matching is all false positives.
"""
import re as _re

try:
    from nltk.stem import PorterStemmer as _PorterStemmer
    from nltk.tokenize import RegexpTokenizer as _RegexpTokenizer
    _TOKENIZER = _RegexpTokenizer(r"[a-z0-9]+")
    _STEMMER = _PorterStemmer()
except ImportError:  # ponytail: stdlib fallback; pip install -r requirements.txt
    _TOKENIZER = _STEMMER = None


def normalize_label(s):
    """NLTK tokenize + stem → canonical label, applied to BOTH query labels
    and ontology phrases. Hyphens/apostrophes/parens become token boundaries
    (`non-current` == `non current`); ID words pass the EN stemmer unchanged.
    Algorithmic only — no nltk_data download needed."""
    if _TOKENIZER is not None:
        return " ".join(_STEMMER.stem(t) for t in _TOKENIZER.tokenize(s.lower()))
    return " ".join(_re.findall(r"[a-z0-9]+", s.lower()))

FUZZY_CUTOFF = 88  # token_sort_ratio threshold; subset labels like
# "total aset lancar" vs phrase "total aset" score ~77 and stay rejected.

FIELD_PHRASES = {
    "revenue": (
        "pendapatan bersih", "pendapatan usaha bersih", "pendapatan usaha",
        "penjualan bersih", "total pendapatan",
        "net revenues", "net revenue", "net sales", "total revenue", "revenues",
    ),
    "gross_profit": ("laba kotor", "gross profit"),
    "operating_income": (
        "laba usaha", "laba operasi", "laba operasional",
        "operating income", "operating profit",
    ),
    "net_income": (
        "laba bersih", "laba tahun berjalan", "rugi bersih",
        "rugi tahun berjalan", "net income", "net profit", "net loss",
        "net earnings", "profit for the year",
    ),
    "total_assets": ("total aset", "jumlah aset", "total assets"),
    "total_liabilities": ("total liabilitas", "jumlah liabilitas", "total liabilities"),
    "equity": (
        "total ekuitas", "jumlah ekuitas", "total equity",
        "shareholders equity", "shareholders' equity",
        "total shareholders equity", "total shareholders' equity",
    ),
    "cash": (
        "kas dan setara kas", "kas dan bank",
        "cash and cash equivalents", "cash on hand and cash in banks",
    ),
    "current_assets": (
        "jumlah aset lancar", "total aset lancar", "aset lancar",
        "total current assets", "current assets",
    ),
    "noncurrent_assets": (
        "jumlah aset tidak lancar", "total aset tidak lancar", "aset tidak lancar",
        "total non-current assets", "total noncurrent assets",
        "non-current assets", "noncurrent assets",
    ),
    "current_liabilities": (
        "jumlah liabilitas jangka pendek", "total liabilitas jangka pendek",
        "liabilitas jangka pendek", "kewajiban lancar", "kewajiban jangka pendek",
        "total current liabilities", "current liabilities",
    ),
    "noncurrent_liabilities": (
        "jumlah liabilitas jangka panjang", "total liabilitas jangka panjang",
        "liabilitas jangka panjang", "kewajiban tidak lancar",
        "kewajiban jangka panjang",
        "total non-current liabilities", "total noncurrent liabilities",
        "non-current liabilities", "noncurrent liabilities",
    ),
    "nci": (
        "kepentingan nonpengendali",
        "non-controlling interests", "noncontrolling interests",
        "non controlling interests",
    ),
    "operating_cash_flow": (
        "kas bersih dari aktivitas operasi", "kas neto dari aktivitas operasi",
        "arus kas bersih dari aktivitas operasi",
        "net cash from operating activities",
        "net cash provided by operating activities",
        "net cash used in operating activities",
    ),
    "investing_cash_flow": (
        "kas bersih dari aktivitas investasi", "kas neto dari aktivitas investasi",
        "arus kas bersih dari aktivitas investasi",
        "net cash from investing activities",
        "net cash used in investing activities",
        "net cash provided by investing activities",
    ),
    "financing_cash_flow": (
        "kas bersih dari aktivitas pendanaan", "kas neto dari aktivitas pendanaan",
        "arus kas bersih dari aktivitas pendanaan",
        "net cash from financing activities",
        "net cash used in financing activities",
        "net cash provided by financing activities",
    ),
}

# Flat [(phrase, field)] choice list for rapidfuzz process.extractOne.
PHRASE_CHOICES = [(p, f) for f, phrases in FIELD_PHRASES.items() for p in phrases]

# Normalized phrase strings, index-aligned with PHRASE_CHOICES.
PHRASES_NORM = [normalize_label(p) for p, _ in PHRASE_CHOICES]
