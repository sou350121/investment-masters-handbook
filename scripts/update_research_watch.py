"""Read public issuer indexes. Only refresh a bounded reading list after validation."""
import datetime as dt
import re
import unicodedata
from pathlib import Path
from urllib.parse import urljoin
from bs4 import BeautifulSoup
import requests

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"docs/research-watch.md"
SOURCES = {
    "marks": "https://www.oaktreecapital.com/insights/memos",
    "reports": "https://www.berkshirehathaway.com/reports.html",
    "letters": "https://www.berkshirehathaway.com/letters/letters.html",
}


def get(url):
    headers = {"User-Agent": "Investment-Masters-Handbook/1.0 (+https://github.com/sou350121/investment-masters-handbook)"}
    with requests.get(url, headers=headers, timeout=(8,20), stream=True, allow_redirects=False) as r:
        if r.status_code != 200 or "text/html" not in r.headers.get("Content-Type", ""):
            raise ValueError(f"Expected public HTML at {url}, HTTP {r.status_code}")
        parts = bytearray()
        for chunk in r.iter_content(65536):
            parts.extend(chunk)
            if len(parts) > 2500000:
                raise ValueError("Oversized index")
        return bytes(parts)


def parse(key, raw, today):
    html = BeautifulSoup(raw, "html.parser")
    rows = {}
    for a in html.select('a[href]'):
        href = a["href"].strip()
        if key == "marks":
            if not re.fullmatch(r"/insights/memo/[a-z0-9-]+", href):
                continue
            title = " ".join(a.stripped_strings).strip()
            date = re.match(r"^([A-Z][a-z]{2} \d{1,2}, \d{4})",a.parent.get_text(" ",strip=True))
            if not date or not 3 <= len(title) <= 160:
                continue
            if any(unicodedata.category(c).startswith("C") or c in "<>[]\\\x60*|" for c in title):
                continue
            title = title.replace("@","＠")
            day = dt.datetime.strptime(date[1],"%b %d, %Y").date()
            if day > today:
                continue
            stamp = day.isoformat()
        elif key == "reports":
            q = re.fullmatch(r"qtrly/links(1st|2nd|3rd)qtr(\d{2})\.html",href)
            y = re.fullmatch(r"(20\d{2})ar/linksannual(\d{2})\.html",href)
            if q:
                year, quarter = 2000+int(q[2]), int(q[1][0])
            elif y and y[1][-2:] == y[2]:
                year, quarter = int(y[1]),4
            else:
                continue
            if year > today.year or (year == today.year and quarter*3 >= today.month):
                continue
            stamp = f"{year} Q{quarter}" if quarter != 4 else f"{year} 年报"
            title = "伯克希尔报告入口"
        else:
            y = re.fullmatch(r"((?:19|20)\d{2})(?:ltr\.pdf|\.html)",href)
            if not y or a.get_text(strip=True)!=y[1] or int(y[1])>=today.year:
                continue
            stamp, title = y[1], "伯克希尔股东信"
        url = urljoin(SOURCES[key], href)
        if url in rows and rows[url] != (stamp,title):
            raise ValueError("Conflicting dates or titles")
        rows[url] = stamp,title
    if len(rows)<6:
        raise ValueError(f"{key}: partial or unreadable source index")
    return sorted(((stamp,title,url) for url,(stamp,title) in rows.items()),reverse=True)[:6]


def render(groups):
    lines = ["# 本周原始资料书架", "",
             "每周对照三份官方目录，各列最近六个入口。备忘录按发表日，报告与股东信按所属期。目录收录不代表全文核验或观点背书。无变化时保留上次版本。", "",
             "读之前先写下自己的判断，再看作者的新论据会改变哪一个假设。追踪 AI 时，区分技术可行、客户愿意付费和现价仍有回报空间这三个问题。", ""]
    for k,label in (("marks","霍华德·马克斯的备忘录"),("reports","伯克希尔年报与季报"),("letters","伯克希尔股东信档案")):
        lines += [f"## [{label}]({SOURCES[k]})",""]
        for day,title,url in groups[k]:
            lines.append(f"- {day}　[{title}]({url})")
        lines.append("")
    lines += ["[投资方法地图](../README.md) · [案例与原文核查](research-cases.md)"]
    return "\n".join(lines)+"\n"


def refresh(fetch=get, path=OUT, today=None):
    today = today or dt.datetime.now(dt.timezone.utc).date()
    candidate=render({key:parse(key,fetch(url),today) for key,url in SOURCES.items()})
    previous=path.read_text(encoding="utf8") if path.exists() else ""
    if previous==candidate:
        return False
    def latest(body):
        return re.findall(r"^## .*\n\n- ([^　]+)　",body,re.M)
    if previous and (len(latest(previous))!=3 or any(n<o for n,o in zip(latest(candidate),latest(previous)))):
        raise ValueError("Source regression. Keep previous watch intact.")
    tmp=path.with_suffix(".tmp")
    tmp.write_bytes(candidate.encode("utf8"))
    tmp.replace(path)
    return True


if __name__ == "__main__":
    print("Updated" if refresh() else "No change")
