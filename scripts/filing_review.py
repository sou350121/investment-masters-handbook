"""Scheduled release checks or an entirely separate historical replay. No LLM."""
import argparse
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools.filing_sources import Sources, microsoft, microsoft_url
from tools.research_journal import Watch, compare, evaluate, sweep


def replay():
    # A retrospective illustration with a known answer, never a live forecast.
    src = Sources()
    start, end = [microsoft(src.get(microsoft_url(y, q)), y, q)
                  for y, q in ((2026, 4), (2027, 1))]
    watch = Watch(issuer="MSFT", metric="liabilities_pct", op="lt", threshold="40")
    case = dict(id="historical-example", created="2026-08-15T00:00:00+00:00",
                watch=watch.model_dump(), baseline=start)
    then = compare(watch, start)
    result = evaluate(case, start, end)
    if (then["verdict"] != "not_triggered" or result["verdict"] != "triggered"
            or evaluate(case, end, end) is not None):
        raise RuntimeError("Historical validation failed")
    return {"mode": "retrospective_only", "prior": start, "prior_ratio": then["value"],
            "event": result, "duplicate_events": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--replay", action="store_true", help="Two actual Microsoft releases, no journal writes")
    args = parser.parse_args()
    result = replay() if args.replay else sweep()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    sys.exit(1 if result.get("failed") else 0)
