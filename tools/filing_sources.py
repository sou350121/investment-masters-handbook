"""Balance-sheet snapshots from allowlisted, first-party public disclosures."""
import calendar
from datetime import date, datetime, timezone, timedelta
from decimal import Decimal
from hashlib import sha256
import json
import re
from urllib.parse import urljoin, urlsplit
import urllib.request

from bs4 import BeautifulSoup

TW = "https://openapi.twse.com.tw/v1/opendata/t187ap07_L_ci"
MS_HOME = "https://www.microsoft.com/en-us/investor/default"
MS_PATH = r"/en-us/investor/earnings/fy-(20\d\d)-q([1-4])/press-release-webcast"
DATE = r"[A-Z][a-z]+ \d{1,2}, 20\d\d"


def require(condition, error):
    if not condition:
        raise ValueError(error)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def fetch(url):
    parsed = urlsplit(url)
    require(url in (TW, MS_HOME) or (
        parsed.scheme == "https" and parsed.netloc == "www.microsoft.com"
        and re.fullmatch(MS_PATH, parsed.path) and not parsed.query and not parsed.fragment
    ), "source_not_allowed")
    opener = urllib.request.build_opener(NoRedirect())
    req = urllib.request.Request(url, headers={
        "User-Agent": "Investment Masters Handbook research https://github.com/sou350121/investment-masters-handbook"
    })
    with opener.open(req, timeout=18) as reply:
        require(reply.status == 200 and reply.url == url, "unexpected_origin")
        raw = reply.read(5_000_001)
    require(0 < len(raw) <= 5_000_000, "response_size")
    return raw


def current_date():
    return datetime.now(timezone(timedelta(hours=8))).date()


def quarter_end(year, quarter):
    month = 3 * quarter
    return date(year, month, calendar.monthrange(year, month)[1])


def next_end(end):
    return quarter_end(end.year + int(end.month == 12), (end.month // 3) % 4 + 1)


def _snapshot(issuer, company, period, issued, url, payload, values, unit):
    a, debt, equity, ca, cl = values
    require(2000 <= period.year and period <= issued <= current_date(), "invalid_dates")
    require(a > 0 and 0 <= debt and 0 <= ca <= a and 0 < cl <= debt and a == debt + equity,
            "balance_mismatch")
    return dict(issuer=issuer, company=company, period=period.isoformat(),
                source_date=issued.isoformat(), source=url, raw_sha256=sha256(payload).hexdigest(),
                unit=unit, assets=a, liabilities=debt, equity=equity, current_assets=ca,
                current_liabilities=cl)


def _unique(pairs):
    obj = dict(pairs)
    require(len(obj) == len(pairs), "duplicate_field")
    return obj


def taiwan(raw, issuer):
    rows = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_unique)
    require(re.fullmatch(r"TW:[0-9]{4}", issuer) and isinstance(rows, list), "invalid_issuer")
    row, = [x for x in rows if x["公司代號"] == issuer[3:]]
    require(row["公司名稱"].strip() and re.fullmatch(r"\d{3}", row["年度"]) and
            re.fullmatch("[1-4]", row["季別"]) and re.fullmatch(r"\d{7}", row["出表日期"]),
            "twse_identity")
    stamp = row["出表日期"]
    issued = date(int(stamp[:3]) + 1911, int(stamp[3:5]), int(stamp[5:]))
    end = quarter_end(int(row["年度"]) + 1911, int(row["季別"]))

    def amount(label):
        text = row[label]
        require(re.fullmatch(r"-?[0-9]{1,20}(?:\.0{1,4})?", text), "twse_amount")
        return int(Decimal(text))

    values = [amount(k) for k in ("資產總計", "負債總計", "權益總計", "流動資產", "流動負債")]
    require(values[0] == values[3] + amount("非流動資產")
            and values[1] == values[4] + amount("非流動負債"), "twse_subtotals")
    return _snapshot(issuer, row["公司名稱"].strip(), end, issued, TW, raw, values, "TWSE as filed")


def _text(tag):
    return " ".join(tag.get_text(" ", strip=True).replace("’", "'").split())


def microsoft_url(year, quarter):
    return f"https://www.microsoft.com/en-us/investor/earnings/fy-{year}-q{quarter}/press-release-webcast"


def microsoft_latest(raw):
    periods = set()
    for link in BeautifulSoup(raw, "html.parser").select("a[href]"):
        p = urlsplit(urljoin(MS_HOME, link["href"]))
        key = re.fullmatch(MS_PATH, p.path.lower().rstrip("/"))
        if p.scheme == "https" and p.netloc == "www.microsoft.com" and key:
            periods.add(tuple(map(int, key.groups())))
    require(periods, "missing_release_link")
    return max(periods)


def microsoft(raw, year, quarter):
    doc = BeautifulSoup(raw.decode("utf-8-sig"), "html.parser")
    require(doc.title and re.fullmatch(
        rf"FY{year % 100:02d} Q{quarter} - Press Releases - Investor Relations - Microsoft",
        _text(doc.title)), "unexpected_release")
    text = _text(doc)
    release, = re.findall(r"REDMOND, Wash\.\s*[—–-]\s*(" + DATE +
                          r")\s*[—–-]\s*Microsoft Corp\. today announced the following results "
                          r"for the quarter ended (" + DATE + ")", text)
    end = quarter_end(year - int(quarter <= 2), (quarter + 1) % 4 + 1)
    require(end == datetime.strptime(release[1], "%B %d, %Y").date(), "unexpected_quarter")
    issued = datetime.strptime(release[0], "%B %d, %Y").date()
    require(re.search(r"BALANCE SHEETS \(In millions\) (?:\(Unaudited\) )?" +
                      re.escape(release[1]) + " " + DATE + " Assets ", text), "wrong_units_or_period")
    table, = [t for t in doc.select("table") if "Total assets" in _text(t)
              and "Total current liabilities" in _text(t)]
    rows = [[_text(x) for x in tr.find_all(["td", "th"])] for tr in table.find_all("tr")]
    dates = [x for x in rows[0] if x]
    require(len(dates) == 2 and dates[0] == release[1] and
            datetime.strptime(dates[1], "%B %d, %Y").date() < end, "column_order")

    def amount(label):
        row, = [r for r in rows if r and r[0] == label]
        require(len(row) == 3 and all(re.fullmatch(r"\$?\s*\d{1,3}(?:,\d{3})*", x)
                                      for x in row[1:]), "bad_dollar_value")
        return int(row[1].replace(",", "").replace("$", "").strip())

    values = [amount(label) for label in ("Total assets", "Total liabilities",
              "Total stockholders' equity", "Total current assets", "Total current liabilities")]
    require(values[0] == amount("Total liabilities and stockholders' equity"), "msft_subtotals")
    return _snapshot("MSFT", "Microsoft", end, issued, microsoft_url(year, quarter),
                     raw, values, "USD millions")


class Sources:
    """Use a single version of each official feed within one sweep."""

    def __init__(self, read=fetch):
        self.read = read
        self.cache = {}

    def get(self, url):
        if url not in self.cache:
            try:
                self.cache[url] = self.read(url)
            except Exception as exc:
                self.cache[url] = exc
        result = self.cache[url]
        if isinstance(result, Exception):
            raise result
        return result

    def latest(self, issuer):
        if issuer == "MSFT":
            y, q = microsoft_latest(self.get(MS_HOME))
            result = microsoft(self.get(microsoft_url(y, q)), y, q)
        else:
            result = taiwan(self.get(TW), issuer)
        require((current_date() - date.fromisoformat(result["period"])).days <= 185,
                "stale_source")
        return result
