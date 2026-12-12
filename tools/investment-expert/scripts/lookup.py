"""Offline rule lookup for Investment Expert. Standard library only."""
import argparse
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parents[1]
BASE = "https://github.com/sou350121/investment-masters-handbook/blob/main/"
sys.path.insert(0, str(HERE / "references"))
from query_text import search_text

TOPICS = (
    (("续约","续费","订单","回款","成长质量","客户流失","研发效率"), "philip_fisher"),
    (("指数","主动管理","管理费","费率","跟踪","基准成本"), "john_bogle"),
    (("安全边际","护城河","内在价值","定价权"), "warren_buffett"),
    (("清算","净资产折价","安全边际"), "seth_klarman"),
    (("信用","利差","被迫抛售","偿债"), "howard_marks"),
    (("凯利","胜率","赔率"), "ed_thorp"),
)


def lookup(text="", investor=None, repo=None, limit=5):
    path = (Path(repo) if repo else HERE.parents[1]) / "config/decision_rules.generated.json"
    if not repo and (HERE.parent.name != "tools" or not path.is_file()):
        path = HERE / "references/rules.json"
    rules = json.loads(path.read_text(encoding="utf8"))["rules"]
    text = search_text(text).casefold()
    found = []
    for r in rules:
        person = r["investor_id"]
        if investor and investor != person:
            continue
        terms = {t for ts,who in TOPICS if person == who for t in ts if t in text}
        body = search_text(" ".join(r[k] for k in ("when","then","because","rule_id"))).casefold()
        exact = bool(text and text in body)
        score = 10 * exact + 2 * bool(terms) + sum(t in body for t in terms)
        if not score and (text or not investor):
            continue
        link = BASE + r["source_file"] + "?plain=1#L" + str(r["source_line"])
        found.append((score, dict(r, handbook=link)))
    return [row for _,row in sorted(found,key=lambda item:-item[0])[:limit]]


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("text", nargs="?", default="")
    p.add_argument("--investor")
    p.add_argument("--repo", type=Path)
    p.add_argument("--limit", type=int, default=5, choices=range(1,21))
    args = p.parse_args()
    if not args.text.strip() and not args.investor:
        p.error("Give a research topic or --investor ID.")
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(lookup(**vars(args)),ensure_ascii=False,indent=2))
