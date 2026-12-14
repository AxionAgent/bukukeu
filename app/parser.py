"""Parser engine: regex FIELDS patterns (primary) + rapidfuzz fuzzy label
matching against app/ontology.py phrases (second opinion) + scoring."""
import re

try:
    from rapidfuzz import process as _rf_process, fuzz as _rf_fuzz
except ImportError:  # ponytail: regex-only fallback; install via requirements.txt
    _rf_process = None

FIELDS = {
    "revenue": r"(pendapatan\s+usaha\s+bersih|pendapatan\s+bersih|penjualan\s+bersih|total\s+pendapatan|pendapatan\s+usaha|total\s+(net\s+)?sales|net\s+sales|revenues?|total\s+revenue|\bsales\b)",
    "gross_profit": r"(laba\s+kotor|gross\s+profit)",
    "operating_income": r"(laba\s+(?:\(\s*rugi\s*\)\s*)?(?:usaha|operasi|operasional)|operating\s+(income|profit))",
    "ebitda": r"\bebitda\b",
    "net_income": r"(laba\s+(?:\(\s*rugi\s*\)\s*)?bersih|laba\s+(?:tahun|periode)\s+berjalan|rugi\s+(?:bersih|tahun\s+berjalan|periode\s+berjalan)|net\s+(income|profit|earnings|loss)|profit\s+for\s+the\s+(?:year|period))",
    "total_assets": r"(total\s+aset(?!\s+(?:lancar|tidak\s+lancar))|jumlah\s+aset(?!\s+(?:lancar|tidak\s+lancar))|total\s+assets(?!\s+(?:current|non[-\s]?current)))",
    "total_liabilities": r"(total\s+liabilitas(?!\s+(?:jangka|dan\s+ekuitas))|jumlah\s+liabilitas(?!\s+(?:jangka|dan\s+ekuitas))|total\s+liabilities(?!\s+(?:current|non[-\s]?current|and\s+equity)))",
    "equity": r"(total\s+ekuitas|total\s+equity|ekuitas\s+yang\s+dapat\s+diatribusikan|jumlah\s+ekuitas|shareholders?['’]?\s*equity|total\s+shareholders?['’]?\s*(?:equity|deficit))",
    "cash": r"(kas\s+dan\s+setara\s+kas|kas\s+dan\s+bank|cash\s+and\s+cash\s+equivalents|cash\s+on\s+hand\s+and\s+cash\s+in\s+banks?|\bkas\b)",
    "eps": r"(laba\s+(bersih\s+)?per\s+saham\s+(dasar|dilusian)|laba\s+per\s+saham|earnings\s+per\s+share|net income per share|basic\s+eps|diluted\s+eps|\beps\b)",
    # hierarchy components (extracted for derivation, reported under "components")
    "current_assets": r"(total\s+aset\s+lancar|jumlah\s+aset\s+lancar|total\s+current\s+assets)",
    "noncurrent_assets": r"(total\s+aset\s+tidak\s+lancar|jumlah\s+aset\s+tidak\s+lancar|total\s+non[-\s]?current\s+assets)",
    "current_liabilities": r"(jumlah\s+liabilitas\s+jangka\s+pendek|total\s+liabilitas\s+jangka\s+pendek|total\s+current\s+liabilities)",
    "noncurrent_liabilities": r"(jumlah\s+liabilitas\s+jangka\s+panjang|total\s+liabilitas\s+jangka\s+panjang|total\s+non[-\s]?current\s+liabilities)",
    "nci": r"(kepentingan\s+nonpengendali|non[-\s]?controlling\s+interests?)",
    "operating_cash_flow": r"(net\s+cash\s+(?:flows?\s+)?(?:provided\s+by|used\s+in|from|generated\s+from)\s+(?:operating\s+activities|operations)|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari\s*\(digunakan\s+untuk\)|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk|digunakan\s+untuk|dari)\s+aktivitas\s+operasi|arus\s+kas\s+bersih\s+(?:dari|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk)\s+aktivitas\s+operasi|(?:net\s+cash\s+flows?\s+(?:provided\s+by|used\s+in|generated\s+from)|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari|(?:yang\s+)?digunakan\s+untuk))\s+(?:\S+\s+){1,8}?(?:operating\s+activities|aktivitas\s+operasi))",
    "investing_cash_flow": r"(net\s+cash\s+(?:flows?\s+)?(?:used\s+in|provided\s+by|from|generated\s+from)\s+investing\s+activities|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari\s*\(digunakan\s+untuk\)|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk|digunakan\s+untuk|dari)\s+aktivitas\s+investasi|arus\s+kas\s+bersih\s+(?:dari|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk)\s+aktivitas\s+investasi|(?:net\s+cash\s+flows?\s+(?:provided\s+by|used\s+in|generated\s+from)|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari|(?:yang\s+)?digunakan\s+untuk))\s+(?:\S+\s+){1,8}?(?:investing\s+activities|aktivitas\s+investasi))",
    "financing_cash_flow": r"(net\s+cash\s+(?:flows?\s+)?(?:used\s+in|provided\s+by|from|generated\s+from)\s+financing\s+activities|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari\s*\(digunakan\s+untuk\)|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk|digunakan\s+untuk|dari)\s+aktivitas\s+pendanaan|arus\s+kas\s+bersih\s+(?:dari|(?:yang\s+)?diperoleh\s+dari|yang\s+digunakan\s+untuk)\s+aktivitas\s+pendanaan|(?:net\s+cash\s+flows?\s+(?:provided\s+by|used\s+in|generated\s+from)|kas\s+(?:bersih|neto)\s+(?:(?:yang\s+)?diperoleh\s+dari|(?:yang\s+)?digunakan\s+untuk))\s+(?:\S+\s+){1,8}?(?:financing\s+activities|aktivitas\s+pendanaan))",
}
# Wrapped CF totals in bilingual ID reports: the activity word lands on the
# amount line alone ("operasi (Dipindahkan) 111.728.941"), so the full phrase
# never matches one line — bilingual columns also interleave the joined lines.
# Fragment candidates score -15 in parse_financials, so a full-phrase section
# total still outranks a fragment subtotal when both exist.
CF_FRAGMENTS = {
    "operating_cash_flow": r"(operasi\s*\(dipindahkan\)|operations\s*\(brought\s+forward\)|operating\s+activities\s*\(brought\s+forward\))",
    "investing_cash_flow": r"(investasi\s*\(dipindahkan\)|investing\s+activities\s*\(brought\s+forward\))",
    "financing_cash_flow": r"(pendanaan\s*\(dipindahkan\)|financing\s+activities\s*\(brought\s+forward\)|^\s*pendanaan\s+(?:\(|\d))",
}
# reject "other income" style lines for main fields
SKIP_IF = {
    "revenue": ("lain-lain", "other", "general and administrative", "of units", "cost of", "costs of", "beban pokok", "harga pokok"),
    "net_income": ("lain-lain", "other", "per saham", "per share"),
    "gross_profit": ("lain-lain", "other"),
    "operating_income": ("underlying", "segment", "lain", "other"),
    "eps": ("underlying",),
    "cash": ("kenaikan", "awal tahun", "akhir tahun", "increase in", "beginning of", "at end of", "fluktuasi"),
}
SCALE_PATTERNS = [
    (r"(dalam\s+triliun(?:an)?(?:\s+rupiah)?|in\s+trillions)", 1e12, "trillions"),
    (r"(dalam\s+miliar(?:an)?(?:\s+rupiah)?|in\s+billions)", 1e9, "billions"),
    (r"(dalam\s+juta(?:an)?(?:\s+rupiah)?|in\s+millions)", 1e6, "millions"),
    (r"(dalam\s+ribu(?:an)?(?:\s+rupiah)?|in\s+thousands)", 1e3, "thousands"),
    (r"(trillions?\s+(?:of\s+)?(?:yen|rupiah|dollars?|usd|eur|chf|sgd|hkd|aud|rm)\b)", 1e12, "trillions"),
    (r"(billions?\s+(?:of\s+)?(?:yen|rupiah|dollars?|usd|eur|chf|sgd|hkd|aud|rm)\b)", 1e9, "billions"),
    (r"(millions?\s+(?:of\s+)?(?:yen|rupiah|dollars?|usd|eur|chf|sgd|hkd|aud|rm)\b)", 1e6, "millions"),
    (r"(thousands?\s+(?:of\s+)?(?:yen|rupiah|dollars?|usd|eur|chf|sgd|hkd|aud|rm)\b)", 1e3, "thousands"),
]
NUM_RE = re.compile(r"\(?-?\d[\d.,]*\d\)?|\(?-?\d\)?")


def parse_number(token):
    token = token.strip()
    negative = token.startswith("(") or token.startswith("-")
    token = token.strip("()").replace("-", "")
    token = token.rstrip(".,")
    if "." in token and "," in token:
        # last separator is decimal: ID 1.234.567,89 or EN 1,234,567.89
        dec = "." if token.rfind(".") > token.rfind(",") else ","
        other = "," if dec == "." else "."
        token = token.replace(other, "").replace(dec, ".")
    elif "," in token or "." in token:
        sep = "," if "," in token else "."
        parts = token.split(sep)
        if len(parts) > 2:
            token = "".join(parts)  # repeated separator = thousands
        elif len(parts[1]) == 3 and len(parts[0]) <= 3 and parts[0].strip("0"):
            token = "".join(parts)  # 1.234 ID-thousands (ponytail: EN 1.234 decimal misreads; EPS only). All-zero head (0.125) stays decimal.
        else:
            token = parts[0] + "." + parts[1]  # decimal
    if token.count(".") > 1:  # mixed separators left repeated points (39,873.063.858)
        head, tail = token.rsplit(".", 1)
        token = head.replace(".", "") + "." + tail
    try:
        value = float(token)
    except ValueError:
        return None
    return -value if negative else value


def first_value_in_line(line):
    tokens = list(NUM_RE.finditer(line))
    for i, m in enumerate(tokens):
        raw = m.group()
        value = parse_number(raw)
        # skip a leading year column header (2024 2023 ...) when numbers follow
        if re.fullmatch(r"(19|20)\d\d", raw.strip("()")) and i + 1 < len(tokens):
            continue
        return value
    return None

_MONTHS = {
    "januari": 1, "january": 1, "jan": 1, "februari": 2, "february": 2, "feb": 2,
    "maret": 3, "march": 3, "mar": 3, "april": 4, "apr": 4, "mei": 5, "may": 5,
    "juni": 6, "june": 6, "jun": 6, "juli": 7, "july": 7, "jul": 7,
    "agustus": 8, "august": 8, "agu": 8, "aug": 8, "september": 9, "sep": 9, "sept": 9,
    "oktober": 10, "october": 10, "okt": 10, "oct": 10, "november": 11, "nov": 11,
    "desember": 12, "december": 12, "des": 12, "dec": 12,
}


def detect_period(text, years):
    """Reporting period from first full date in the front matter (cover/statements)."""
    head = text[:20000]
    found = None
    m = re.search(r"\b(\d{1,2})\s+([A-Za-z]{3,9})\.?\s+(20\d\d)\b", head)
    if m and m.group(2).lower() in _MONTHS:
        found = {"year": int(m.group(3)), "date": m.group(0)}
    else:
        m = re.search(r"\b([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(20\d\d)\b", head)
        if m and m.group(1).lower() in _MONTHS:
            found = {"year": int(m.group(3)), "date": m.group(0)}
    counts = {}
    for y in re.findall(r"\b(20\d\d)\b", text[:8000]):
        counts[int(y)] = counts.get(int(y), 0) + 1
    if counts:
        best, bestn = max(counts.items(), key=lambda kv: (kv[1], kv[0]))
        # stray first date (Toyota message "April 1, 2024" while cover years are 2025)
        if found and best != found["year"] and bestn >= 2 and counts.get(found["year"], 0) < bestn:
            return {"year": best, "date": None}
        if not found:
            return {"year": best, "date": None}
    if found:
        return found
    return {"year": years[0] if years else None, "date": None}

def _spaced_paren_neg(line, m):
    """Wide-spaced accounting negative '( 56.349.866 )': NUM_RE sees the bare
    token (with or without adjacent ')'), so check '(' before with only
    spaces between, and ')' right after the token or after spaces."""
    b = m.start() - 1
    while b >= 0 and line[b] == " ":
        b -= 1
    if b < 0 or line[b] != "(":
        return False
    if line[m.end() - 1] == ")":
        return True
    e = m.end()
    while e < len(line) and line[e] == " ":
        e += 1
    return e < len(line) and line[e] == ")"


def amounts_in_line(line, expected=None):
    """Ordered amount-column values: thousand-grouped (9.999.999 / 1,234,567 / 91 354) or plain >=6-digit ints.
    Excludes years, page/note refs (5,31,32), decimals like EPS 0.86. Isolated dash tokens are
    None sentinels (dash-for-zero column) so column indices do not shift."""
    tagged, spans, first = [], [], []
    for m in re.finditer(r"(?<![\d.,])\(?-?\d{1,3}(?: \d{3})+(?:[.,]\d{1,2})?\)?(?!\d)(?![.,]\d)", line):
        spans.append(m.span())
        first.append(m)
    if expected and 0 < len(first) < expected and len(first) == 1 and not re.search(r"(?<!\S)(?:—|–|−)(?!\S)|(?<=\s)-(?=\s)", line):
        # ponytail: one space-grouped match spanning every column (+leading note ref).
        # Split into `expected` chunks; drop a leading <=2-digit group as the note ref
        # when the remainder splits evenly. Only when no dash column is present.
        raw = first[0].group().strip("()")
        neg = raw.startswith("-")
        raw = raw.lstrip("-")
        if not re.search(r"[.,]\d{1,2}$", raw):
            g = raw.split(" ")
            chunks = None
            if len(g) >= 2 * expected and len(g) % expected == 0:
                k = len(g) // expected
                chunks = [g[i * k:(i + 1) * k] for i in range(expected)]
            elif len(g) >= 2 * expected + 1 and (len(g) - 1) % expected == 0 and len(g[0]) <= 2:
                k = (len(g) - 1) // expected
                chunks = [g[1 + i * k:1 + (i + 1) * k] for i in range(expected)]
            if chunks:
                tagged.extend((first[0].start(), (-1 if neg else 1) * float("".join(c))) for c in chunks)
    if not tagged:
        for m in first:
            _v = parse_number(m.group().replace(" ", ""))
            if _v is not None and _v > 0 and _spaced_paren_neg(line, m):
                _v = -_v
            tagged.append((m.start(), _v))
    for m in NUM_RE.finditer(line):
        if any(s <= m.start() < e for s, e in spans):
            continue
        raw = m.group()
        t = raw.strip("()")
        if re.fullmatch(r"(19|20)\d\d", t):
            continue
        if re.fullmatch(r"\d{1,3}([.,]\d{3})+([.,]\d{1,2})?", t) or (t.isdigit() and len(t) >= 6):
            _v = parse_number(raw)
            if _v is not None and _v > 0 and _spaced_paren_neg(line, m):
                _v = -_v
            tagged.append((m.start(), _v))
    if tagged:
        for m in re.finditer(r"(?<!\S)(?:—|–|−)(?!\S)|(?<=\s)-(?=\s)", line):
            tagged.append((m.start(), None))
    return [v for _, v in sorted(tagged, key=lambda t: t[0])]


STATEMENT_HEADINGS = [
    ("balance", r"(laporan\s+posisi\s+keuangan|statement\s+of\s+financial\s+position|balance\s+sheets?)"),
    ("income", r"(laporan\s+(laba\s+rugi|penghasilan\s+komprehensif)|statement\s+of\s+(profit\s+or\s+loss|comprehensive\s+income|operations)|statements?\s+of\s+(income|laba rugi)|income\s+statement)"),
    ("cashflow", r"(laporan\s+arus\s+kas|statements?\s+of\s+cash\s+flows?)"),
    ("changes", r"(laporan\s+perubahan\s+ekuitas|statement\s+of\s+changes\s+in\s+(equity|shareholders?\s+equity)|statements?\s+of\s+shareholders?\s+equity)"),
]
FIELD_REGION = {
    "total_assets": "balance", "total_liabilities": "balance", "equity": "balance", "cash": "balance",
    "current_assets": "balance", "noncurrent_assets": "balance",
    "current_liabilities": "balance", "noncurrent_liabilities": "balance", "nci": "balance",
    "revenue": "income", "gross_profit": "income", "operating_income": "income",
    "net_income": "income", "ebitda": "income", "eps": "income",
    "operating_cash_flow": "cashflow", "investing_cash_flow": "cashflow", "financing_cash_flow": "cashflow",
}
CANONICAL = {
    "total_assets": {"total aset", "jumlah aset", "total assets"},
    "total_liabilities": {"total liabilitas", "jumlah liabilitas", "total liabilities"},
    "equity": {"total ekuitas", "jumlah ekuitas", "total equity", "total shareholders' equity", "total shareholders’ equity"},
    "cash": {"kas dan setara kas", "kas dan bank", "cash and cash equivalents", "cash on hand and cash in banks", "kas"},
}
_PROSE_WORDS = ("merupakan", "menunjukkan", "adalah", "dibagi", "persentase", "sebesar", "represents", "defined as")


def statement_regions(lines):
    """Per-line statement-table region + detected column years per region.
    Region runs from a statement heading to the next heading or notes section."""
    region_of = [None] * len(lines)
    columns = {}
    heads = [(name, re.compile(pat, re.I)) for name, pat in STATEMENT_HEADINGS]
    notes_rx = re.compile(r"(catatan atas laporan|notes to (the )?financial)", re.I)
    current = None
    for i, line in enumerate(lines):
        hit = next((name for name, rx in heads if rx.search(line)), None)
        if hit and len(line) < 160:
            current = hit
        elif notes_rx.search(line) and len(line) < 160:
            current = None
        region_of[i] = current
        if current and current not in columns:
            years = [int(y) for y in re.findall(r"\b(20\d\d)\b", line)]
            if years and not amounts_in_line(line):
                seen = []
                for y in years:
                    if y not in seen:
                        seen.append(y)
                if len(seen) >= 2 or re.search(r"(tahun|year|periode|period|as\s+of)", line, re.I):
                    columns[current] = seen
    return region_of, columns


def _label_before(line):
    m = NUM_RE.search(line)
    text = line[:m.start()] if m else line
    return re.sub(r"\s+", " ", text).strip(" .:*-–—").lower()


def _level(field, low):
    if field in ("current_assets", "noncurrent_assets", "current_liabilities", "noncurrent_liabilities"):
        return "subtotal"
    if field == "nci":
        return "component"
    if field == "equity" and ("diatribusikan" in low or "attributable" in low):
        return "subtotal"
    if field in ("total_assets", "total_liabilities", "equity"):
        return "grand_total"
    if field == "cash":
        return "component"
    return "line_item"


def detect_scale(text):
    # statement-header scale wins over prose mentions elsewhere (audit: "in trillions" prose vs table "in millions")
    lines = text.splitlines()
    head_rx = [re.compile(p, re.I) for _, p in STATEMENT_HEADINGS] + [re.compile(r"key figures", re.I)]
    for i, ln in enumerate(lines[:6000]):
        if any(rx.search(ln) for rx in head_rx):
            near = "\n".join(lines[i:i + 4]).lower()
            for pattern, mult, name in SCALE_PATTERNS:
                if re.search(pattern, near):
                    return mult, name
    low = text[:30000].lower()  # expanded from 8000 to cover full front matter
    for pattern, mult, name in SCALE_PATTERNS:
        if re.search(pattern, low):
            return mult, name
    # ponytail: bare scale anywhere below; most-frequent wins (Toyota prose mentions trillions rarely)
    whole = text.lower()
    best = None
    for pattern, mult, name in SCALE_PATTERNS[4:]:
        ms = list(re.finditer(pattern, whole))
        if ms and (best is None or len(ms) > best[0]):
            best = (len(ms), mult, name)
    if best:
        return best[1], best[2]
    return 1.0, "units"

# code -> (name, symbol, pattern); specific dollar currencies checked before USD
CURRENCIES = {
    "IDR": ("Indonesian Rupiah", "Rp", r"\bIDR\b|\bRupiah\b|(?<![A-Za-z])Rp(?![A-Za-z])"),
    "SGD": ("Singapore Dollar", "S$", r"\bSGD\b|(?<![A-Za-z])S\$|Singapore\s+Dollars?|Dolar\s+Singapura"),
    "HKD": ("Hong Kong Dollar", "HK$", r"\bHKD\b|(?<![A-Za-z])HK\$|Hong\s+Kong\s+Dollars?"),
    "AUD": ("Australian Dollar", "A$", r"\bAUD\b|(?<![A-Za-z])A\$|Australian\s+Dollars?"),
    "USD": ("US Dollar", "$", r"\bUSD\b|(?<![A-Za-z])US\$|\bUS\s+Dollars?\b|\bDolar\s+AS\b"),
    "EUR": ("Euro", "€", r"\bEUR\b|\bEuros?\b|€"),
    "CHF": ("Swiss Franc", "CHF", r"\bCHF\b|Swiss\s+Francs?"),
    "GBP": ("Pound Sterling", "£", r"\bGBP\b|Poundsterling|Pound\s+Sterling|£"),
    "JPY": ("Japanese Yen", "¥", r"\bJPY\b|\bYen\b|¥"),
    "CNY": ("Chinese Yuan", "CNY", r"\bCNY\b|\bYuan\b"),
    "MYR": ("Malaysian Ringgit", "RM", r"\bMYR\b|\bRinggit\b|(?<![A-Za-z])RM(?=\s?\d)"),
}
_CURRENCY_ORDER = ["IDR", "SGD", "HKD", "AUD", "CHF", "USD", "EUR", "GBP", "JPY", "CNY", "MYR"]
_WEAK_USD = re.compile(r"(?<![A-Za-z])\$(?=\s?\d)|\bDollars?\b|\bDolar\b")


def _code_from_token(token):
    if not token:
        return None
    t = token.strip(" .,;:()[]")
    for code in _CURRENCY_ORDER:
        if re.search(CURRENCIES[code][2], t, re.I):
            return code
    m = re.search(r"\b([A-Z]{3})\b", t)
    return m.group(1) if m else None


def _currency_obj(code, confidence, source, evidence):
    if code is None:
        return {"code": None, "name": None, "symbol": None, "confidence": confidence, "source": source, "evidence": evidence}
    name, symbol = CURRENCIES.get(code, (code, ""))[:2]
    return {"code": code, "name": name, "symbol": symbol, "confidence": confidence, "source": source, "evidence": evidence}


def currency_in_line(line):
    for code in _CURRENCY_ORDER:
        if re.search(CURRENCIES[code][2], line, re.I):
            return code
    return "USD" if _WEAK_USD.search(line) else None


def detect_currency(text):
    head = text[:30000]
    wide = text  # explicit phrases are low-FP; scan whole doc (Toyota FS phrases sit >200k in)
    # 1) explicit presentation/functional currency statement wins over mere mentions
    m = re.search(r"(?:mata uang (?:penyajian|fungsional|pelaporan)|(?:presentation|functional|reporting) currency)\s*[:=\-]?\s*([^\n,;]{2,40})", wide, re.I)
    if m:
        code = _code_from_token(m.group(1))
        if code:
            return _currency_obj(code, "high", "presentation currency phrase", [m.group(0).strip()[:180]])
    # 2) scale/presentation phrase: "disajikan dalam jutaan Rupiah" / "expressed in millions of US dollars"
    m = re.search(r"(?:disajikan|dinyatakan|disusun|expressed|presented|stated)[^\n.]{0,100}?(?:dalam|in)\s+(?:jutaan|ribuan|miliaran|triliunan|millions?|thousands?|billions?|trillions?)?\s*(?:of\s+)?([A-Za-z$€£¥]{2,40}(?:\s+[A-Za-z]{1,20}){0,2})", wide, re.I)
    if m:
        code = _code_from_token(m.group(1))
        if code:
            return _currency_obj(code, "high", "scale/presentation phrase", [m.group(0).strip()[:180]])
    # 3) voting over currency mentions; tie -> unknown (never guess)
    def _vote(src):
        sc = {}
        for code, (_, _, pat) in CURRENCIES.items():
            n = len(re.findall(pat, src, re.I))
            if n:
                sc[code] = float(n)
        weak = len(_WEAK_USD.findall(src))
        if weak:
            sc["USD"] = sc.get("USD", 0) + weak * 0.5
        return sc
    scores = _vote(head)
    if not scores:
        scores, head = _vote(wide), wide
    if not scores:
        return _currency_obj(None, "none", "not detected", [])
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    top_code, top = ranked[0]
    second = ranked[1][1] if len(ranked) > 1 else 0
    rx = re.compile(CURRENCIES[top_code][2], re.I) if top_code in CURRENCIES else _WEAK_USD
    evidence = [ln.strip()[:180] for ln in head.splitlines() if rx.search(ln)][:3]
    if not evidence:
        evidence = [ln.strip()[:180] for ln in head.splitlines() if _WEAK_USD.search(ln)][:3]
    if top == second:
        return _currency_obj(None, "none", "ambiguous: " + ", ".join(c for c, _ in ranked[:2]), evidence)
    confidence = "medium" if top >= 3 and top >= 2 * second else "low"
    return _currency_obj(top_code, confidence, "document voting", evidence)


_PERIOD_PHRASES = (("periode satu bulan", 1), ("month ended", 1), ("one-month", 1), ("1 bulan", 1), ("enam bulan", 6), ("six-month", 6), ("six month", 6), ("6 bulan", 6),
                   ("tiga bulan", 3), ("three-month", 3), ("three month", 3), ("3 bulan", 3),
                   ("sembilan bulan", 9), ("nine-month", 9), ("9 bulan", 9),
                   ("dua belas bulan", 12), ("twelve-month", 12), ("12 bulan", 12),
                   ("satu tahun", 12), ("tahun yang berakhir", 12),
                   ("for the year ended", 12), ("year ended", 12), ("fiscal year", 12))


def detect_period_months(text):
    head = text[:30000].lower()
    best = None  # (index, months) — earliest period-length phrase wins
    for phrase, months in _PERIOD_PHRASES:
        i = head.find(phrase)
        if i >= 0 and (best is None or i < best[0]):
            best = (i, months)
    m = re.search(r"\b(\d{1,2})\s*-\s*months?\b", head)
    if m and 1 <= int(m.group(1)) <= 12 and (best is None or m.start() < best[0]):
        best = (m.start(), int(m.group(1)))
    # bare "bulanan" counts only on a statement-heading line (e.g. "NERACA BULANAN"), not prose like "gaji bulanan"
    off = 0
    for ln in head.splitlines():
        if "bulanan" in ln and any(k in ln for k in ("laporan", "neraca", "statement", "laba rugi", "posisi keuangan")):
            if best is None or off < best[0]:
                best = (off, 1)
            break
        off += len(ln) + 1
    return best[1] if best else None


def _fuzzy_index(lines):
    """(field, line_idx) -> token_sort score for amount-line labels that regex
    may miss (synonyms, word order, typos). Regex stays primary; fuzzy-only
    candidates get a small scoring bonus in parse_financials."""
    if _rf_process is None:
        return {}
    from app.ontology import PHRASE_CHOICES, PHRASES_NORM, FUZZY_CUTOFF, normalize_label
    phrases = PHRASES_NORM
    hits, cache = {}, {}
    for i, line in enumerate(lines):
        if not amounts_in_line(line):
            continue
        lab = normalize_label(_label_before(line))
        if not lab or len(lab) > 80:
            continue
        if lab not in cache:
            cache[lab] = _rf_process.extractOne(lab, phrases, scorer=_rf_fuzz.token_sort_ratio, score_cutoff=FUZZY_CUTOFF)
        m = cache[lab]
        if m:
            _, f_score, pidx = m
            hits[(PHRASE_CHOICES[pidx][1], i)] = f_score
    return hits
def parse_financials(text, line_pages=None):
    mult, scale_name = detect_scale(text)
    currency = detect_currency(text)
    fields, evidence, field_currency, field_meta = {}, {}, {}, {}
    priors = {}  # prior-column (comparative) values for point-in-time fields
    lines = text.splitlines()
    def _page(i):
        return line_pages[i] if line_pages and 0 <= i < len(line_pages) else None
    years = sorted({int(y) for y in re.findall(r"\b(20\d\d)\b", text[:8000])}, reverse=True)[:5]
    period = detect_period(text, years)
    period["months"] = detect_period_months(text)
    region_of, columns = statement_regions(lines)
    year_header = {}
    for _i, _l in enumerate(lines):
        _ys = [int(y) for y in re.findall(r"\b(20\d\d)\b", _l)]
        if len(_ys) < 2:
            continue
        if re.fullmatch(r"[\d\s]+", _l.strip()):  # pure year row, any padding width (Toyota 310ch)
            year_header[_i] = _ys
        elif len(_l) < 160 and re.search(r"\b(?:19|20)\d\d(?:[\s,]+(?:19|20)\d\d)+\b", _l):
            _rest = re.sub(r"\b(?:19|20)\d\d\b", " ", _l)
            if not re.search(r"\d{3,}|[.,]\d{3}|\d\s\d{3}", _rest):
                year_header[_i] = _ys
    def _hdr_at(eff_idx):
        for _j in range(eff_idx, max(-1, eff_idx - 31), -1):
            if _j in year_header:
                return year_header[_j]
        return None
    fuzzy_hits = _fuzzy_index(lines)
    for field, pattern in FIELDS.items():
        rx = re.compile(pattern, re.I)
        home = FIELD_REGION.get(field)
        best = None  # (score, value, line, meta) — hierarchy/table/period-aware candidate choice
        for idx, line in enumerate(lines):
            _frag = CF_FRAGMENTS.get(field)
            _frag_hit = bool(_frag and re.search(_frag, line, re.I))
            if not rx.search(line) and (field, idx) not in fuzzy_hits and not _frag_hit:
                if not (field.endswith("_cash_flow") and idx + 1 < len(lines) and not amounts_in_line(line) and rx.search(line + " " + lines[idx + 1])):
                    continue
            low = line.lower()
            if any(s in low for s in SKIP_IF.get(field, ())):
                continue
            region = region_of[idx]
            col_years = columns.get(region) if region else None
            _hx = _hdr_at(idx) if not col_years else None
            _expected = len(col_years) if col_years else (len(_hx) if _hx else None)
            # ponytail: EPS is a per-share decimal, never a space-grouped thousands
            # amount — "laba per saham dasar 125 100" merged both columns into 125100.
            amounts = [] if field == "eps" else amounts_in_line(line, _expected)
            eff_idx = idx
            if not amounts and field not in ("ebitda", "eps"):  # label split from amounts (Toyota/Nestlé wrapped labels); EPS is decimal-only
                for _k in range(1, 4):
                    if idx + _k < len(lines) and amounts_in_line(lines[idx + _k]):
                        amounts, eff_idx = amounts_in_line(lines[idx + _k]), idx + _k
                        break
                if not amounts:  # layout puts amounts above the wrapped label (Toyota equity)
                    for _k in range(1, 4):
                        if idx - _k >= 0 and amounts_in_line(lines[idx - _k]):
                            amounts, eff_idx = amounts_in_line(lines[idx - _k]), idx - _k
                            break
            hdr = _hdr_at(eff_idx) if not col_years else None
            value, col_year, prior = None, None, None
            pct_src = False
            if amounts:
                if col_years and period["year"] in col_years and col_years.index(period["year"]) < len(amounts):
                    ci = col_years.index(period["year"])
                    value, col_year = amounts[ci], period["year"]
                    others = [j for j in range(len(col_years)) if j != ci and j < len(amounts)]
                    if others:
                        prev = period["year"] - 1
                        prior = amounts[col_years.index(prev)] if prev in col_years and col_years.index(prev) < len(amounts) else amounts[others[0]]
                elif hdr and period["year"] in hdr and hdr.index(period["year"]) < len(amounts):
                    ci = hdr.index(period["year"])
                    value, col_year = amounts[ci], period["year"]
                    if ci > 0:
                        prior = amounts[ci - 1]
                    elif len(amounts) > 1 and len(hdr) > 1 and hdr[1] == period["year"] - 1:
                        prior = amounts[1]  # descending year columns (current first): prior is next column
                elif hdr and len(hdr) >= 4 and len(amounts) >= len(hdr):
                    value, prior = amounts[-1], amounts[-2]
                elif len(amounts) >= 4:  # multi-year highlight table, no year header captured
                    value, prior = amounts[-1], amounts[-2]
                else:
                    value = amounts[0]
            else:
                toks = [parse_number(m.group()) for m in NUM_RE.finditer(line) if not re.fullmatch(r"(19|20)\d\d", m.group().strip("()"))]
                if hdr and period["year"] in hdr and len(toks) >= len(hdr):
                    value = toks[hdr.index(period["year"])]
                    col_year = period["year"]
                elif hdr and len(hdr) >= 4 and len(toks) >= len(hdr):
                    value = toks[-1]
                    col_year = period["year"]
                else:
                    value = first_value_in_line(line)
                    if value is None and idx + 1 < len(lines) and field != "ebitda":
                        value = first_value_in_line(lines[idx + 1])
                        if "%" in lines[idx + 1]:
                            pct_src = True
            if value is None:
                continue
            if field == "ebitda" and not amounts:
                continue  # covenant prose ("EBITDA to interest at least 200%") / coverage ratios are not EBITDA amounts
            score = 0
            fuzzy_only = (field, idx) in fuzzy_hits and not rx.search(line)
            if fuzzy_only:
                score += (fuzzy_hits[(field, idx)] - 80) // 2  # fuzzy label bonus; exact regex candidates still win ties
            if _frag_hit and not rx.search(line):
                score -= 15  # wrapped-label fragment; full-phrase total outranks it
            if region is not None and home is not None:
                score += 50 if region == home else -40
            if amounts:
                score += 20  # grouped-amount table row beats %-table/prose decimal lines (NVDA MD&A)
            if col_year:
                score += 10  # period-column pick from a year header beats headerless tables
            if field == "total_assets" and (("lancar" in low and "tidak lancar" not in low) or "non-current" in low or "noncurrent" in low or re.search(r"\bcurrent\b", low)):
                score -= 70  # component subtotal, not grand total
            if field == "total_liabilities" and re.search(r"jangka\s+(pendek|panjang)|\bcurrent\b|non[-\s]?current", low):
                score -= 70
            if field == "equity" and ("diatribusikan" in low or "attributable" in low):
                score -= 80  # attributable-to-parent subtotal; total incl. NCI wins
            if field == "eps" and pct_src:
                score -= 40  # value is a % change (Nestlé margin chart), not per-share amount
            label = _label_before(line)
            if label in CANONICAL.get(field, ()):
                score += 40
            if any(w in label for w in _PROSE_WORDS):
                score -= 40  # prose sentence, not a table row
            if not label:
                score -= 40  # note-number header / amounts-only line, not a labelled row
            if len(label) > 60:
                score -= 40  # prose sentence; statement labels are short (NVDA H20, BCA MD&A)
            if field == "cash" and value < 0:
                score -= 70  # cash balance cannot be negative; fragments skip this
            if best is None or score > best[0]:
                best = (score, value, line, {"level": _level(field, low), "table": region, "column_year": col_year, "page": _page(eff_idx), "score": score, "match": "fuzzy" if fuzzy_only else "fragment" if (_frag_hit and not rx.search(line)) else "regex"}, prior)
        if best is not None:
            _, value, line, meta, prior = best
            fields[field] = value if field == "eps" else value * mult
            if prior is not None and field != "eps":
                priors[field] = prior * mult
            evidence[field] = line.strip()[:200]
            field_meta[field] = meta
            line_currency = currency_in_line(line)
            if line_currency:
                field_currency[field] = line_currency
    if "eps" not in fields:  # "Net income per share:" heading, values on Basic/Diluted sublines (NVDA)
        for _i, _ln in enumerate(lines):
            if not re.search(r"net income per share", _ln, re.I):
                continue
            for _want in ("diluted", "basic"):
                _hit = None
                for _c in range(_i, min(_i + 5, len(lines))):
                    if re.search(r"\b" + _want + r"\b", lines[_c], re.I):
                        _toks = [parse_number(_m.group()) for _m in NUM_RE.finditer(lines[_c]) if not re.fullmatch(r"(19|20)\d\d", _m.group().strip("()"))]
                        if _toks:
                            _hit = _toks[0]
                            break
                if _hit is not None:
                    fields["eps"] = _hit
                    evidence["eps"] = lines[_i].strip()[:200]
                    field_meta["eps"] = {"level": "line_item", "table": None, "column_year": period["year"], "page": _page(_i), "score": 0}
                    break
            if "eps" in fields:
                break

    # bank-format fallback: interest income is the top line, net interest income
    # the gross-profit analog (bank P&L / monthly publications have no sales/COGS lines).
    # ponytail: first label+amount match wins (P&L precedes notes); fills only missing fields.
    _BANK_PATTERNS = {
        "revenue": (r"jumlah\s+pendapatan\s+bunga(?:\s+dan\s+syariah)?",
                    r"pendapatan\s+bunga(?!\s+dan)",
                    r"pendapatan\s+bunga\s+dan\s+syariah(?!\s*-\s*bersih)"),
        "gross_profit": (r"pendapatan\s*\(beban\)\s*bunga\s*bersih",
                         r"pendapatan\s+bunga(?:\s+dan\s+syariah)?\s*-\s*bersih"),
    }
    for _field, _pats in _BANK_PATTERNS.items():
        if _field in fields:
            continue
        for _pat in _pats:
            _hit = None
            for _m in re.finditer(_pat, text, re.I):
                _am = re.search(r"\(?-?[\d][\d.,]*\)?", text[_m.end():_m.end() + 40])
                if not _am:
                    continue
                _val = parse_number(_am.group())
                if _val is None or re.fullmatch(r"20\d\d", _am.group().strip("()")):
                    continue
                _hit = (_val, _m)
                break
            if _hit:
                _val, _m = _hit
                fields[_field] = _val * mult
                evidence[_field] = re.sub(r"\s+", " ", text[max(0, _m.start() - 10):_m.end() + 30]).strip()[:200]
                field_meta[_field] = {"level": "bank_format", "table": None, "column_year": period["year"], "page": _page(text.count("\n", 0, _m.start())), "score": 0}
                break
    # hierarchy derivation: parent = sum of children when grand total line is absent
    for parent, a, b in (("total_assets", "current_assets", "noncurrent_assets"),
                         ("total_liabilities", "current_liabilities", "noncurrent_liabilities")):
        if parent not in fields and a in fields and b in fields:
            fields[parent] = fields[a] + fields[b]
            evidence[parent] = f"derived: {a} + {b}"
            field_meta[parent] = {"level": "derived_total", "table": field_meta.get(a, {}).get("table"), "column_year": period["year"], "page": field_meta.get(a, {}).get("page"), "score": field_meta.get(a, {}).get("score")}
            if a in priors and b in priors:
                priors[parent] = priors[a] + priors[b]
    if "equity" in fields and "nci" in fields and field_meta.get("equity", {}).get("level") == "subtotal":
        fields["equity"] += fields["nci"]
        if "equity" in priors and "nci" in priors:
            priors["equity"] += priors["nci"]
        evidence["equity"] += " + nci (derived total incl. NCI)"
        field_meta["equity"] = {**field_meta["equity"], "level": "derived_total"}
    # derived EBITDA: operating income + depreciation/amortization expense
    # notes (direct-method CF docs like WIKA state no EBITDA row).
    # ponytail: first amount column, deduped by value (bilingual ID/EN repeat
    # lines); balance/discount/unamortized lines excluded; no prior-year derivation.
    if "ebitda" not in fields and "operating_income" in fields:
        _da, _da_n, _seen = 0.0, 0, set()
        for _ln in lines:
            _low = _ln.lower()
            if not re.search(r"penyusutan|depresiasi|depreciation|amortisasi|amortization", _low):
                continue
            if any(w in _low for w in ("akumulasi", "accumulated", "diskonto", "discount", "unamortiz", "belum diamortisasi", "penurunan nilai")):
                continue
            if len(_label_before(_ln)) > 40:
                continue
            _amts = [a for a in amounts_in_line(_ln) if a]
            if not _amts or abs(_amts[0]) in _seen:
                continue
            _seen.add(abs(_amts[0]))
            _da += abs(_amts[0]) * mult
            _da_n += 1
        if _da_n:
            fields["ebitda"] = fields["operating_income"] + _da
            evidence["ebitda"] = f"derived: operating_income + depreciation/amortization notes ({_da_n} line{'s' if _da_n > 1 else ''})"
            field_meta["ebitda"] = {"level": "derived", "match": "derived", "table": field_meta.get("operating_income", {}).get("table"), "column_year": period["year"], "page": field_meta.get("operating_income", {}).get("page"), "score": field_meta.get("operating_income", {}).get("score")}
    components = {k: fields.pop(k) for k in ("current_assets", "noncurrent_assets", "current_liabilities", "noncurrent_liabilities", "nci") if k in fields}
    company = None
    m = re.search(r"\b(PT\s+[A-Z][A-Za-z0-9&.\- ()]{2,60}?)(?:\bTbk\b|\n|$)", text[:8000])
    if m:
        company = re.sub(r"\s+", " ", m.group(1)).strip()
    return {"fields": fields, "evidence": evidence, "scale": scale_name,
            "currency": currency, "field_currency": field_currency,
            "years": years, "company": company, "period": period,
            "field_meta": field_meta, "components": components,
            "comparatives": {k: priors[k] for k in ("total_assets", "total_liabilities", "equity", "revenue", "net_income", "gross_profit", "operating_income", "cash", "operating_cash_flow", "investing_cash_flow", "financing_cash_flow") if k in priors}}
