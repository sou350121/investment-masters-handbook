"""Verify the live loopback instance. No model call without --committee."""
import argparse
import http.client
import json
import os
from pathlib import Path
import sys
import time

import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import research_journal as j


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def request(path, data=None, auth=True, expected=200):
    connection = http.client.HTTPConnection("127.0.0.1", 8001, timeout=125)
    headers = {"Content-Type": "application/json"}
    if auth:
        headers["Authorization"] = "Bearer " + os.environ["IMH_API_TOKEN"]
    try:
        connection.request("GET" if data is None else "POST", path,
                           json.dumps(data).encode() if data is not None else None, headers)
        reply = connection.getresponse()
        body = reply.read()
        code = reply.getheader("X-IMH-Check", "")
        require(reply.status == expected, f"{path} HTTP {reply.status} {code}")
        return json.loads(body)
    finally:
        connection.close()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--committee", choices=["MSFT", "TW:2330"],
                        help="Create one marked example, using one paid call on first run")
    args = parser.parse_args()
    request("/api/research", auth=False, expected=401)
    request("/api/rag/ensemble", {}, auth=False, expected=401)
    deadline = time.monotonic() + 180
    h = request("/health")
    while not h["vectorstore_ready"] and h["vectorstore_status"]["state"] in ("idle", "loading"):
        require(time.monotonic() < deadline, "Startup deadline")
        time.sleep(1)
        h = request("/health")
    rules = json.loads((ROOT / "config/decision_rules.generated.json").read_text(encoding="utf8"))["rules"]
    index = {x["rule_id"]: x for x in rules}
    state = h["vectorstore_status"]
    require(h["vectorstore_ready"] and h["committee_configured"] and
            h["vectorstore_doc_count"] == state["expected_count"] > len(index) == state["rule_count"],
            "Unready vector or committee")
    print("retrieval", h["vector_backend"], state["cache"], state["expected_count"], len(index))
    for query, who in [("客戶續約與實際回款", "philip_fisher"), ("指数基金费率与换手成本", "john_bogle"),
                       ("凱利比例", "ed_thorp")]:
        hits = request("/api/rag/query", dict(query=query, top_k=5))
        require(hits[0]["metadata"]["investor_id"] == who and
                any(x["metadata"]["retrieval"] == "vector" for x in hits), "Search mismatch")
        print("search", who, "ok")
    matrix = yaml.safe_load((ROOT / "config/scenarios.yaml").read_text(encoding="utf8"))["scenarios"]
    verdicts = request("/api/policy/validate_all", {})
    require(verdicts["passed_count"] == verdicts["total"] == len(matrix) > 0, "Risk tests failed")
    for scenario in matrix:
        risk = request("/api/policy/gate?auto_fill_features=false",
                       dict(text=scenario["description"], features=scenario["features"],
                            portfolio_state=scenario["portfolio_state"]))
        require(risk["regime"]["id"] == scenario["expected_regime"] and risk["rule_hits"], "Risk mismatch")
        for hit in risk["rule_hits"]:
            meta = hit["metadata"]
            rule = index[meta["rule_id"]]
            require((rule["source_file"], rule["source_line"], rule["investor_id"], rule["evidence_level"]) ==
                    (meta["source"], meta["source_line"], meta["investor_id"], meta["evidence_level"]),
                    "Misattributed risk evidence")
        print("risk", scenario["id"], risk["regime"]["id"], len(risk["rule_hits"]))
    request("/api/policy/gate?auto_fill_features=false",
            dict(text="check", features={"inflation": 6, "inflation_yoy": .5}), expected=422)
    rows = request("/api/research")
    if args.committee:
        issuer = args.committee
        marker = "[IMH 示例 01] " + issuer + " "
        existing = [r for r in rows if r["question"].startswith(marker)]
        if existing:
            print("existing example, no call")
            key = existing[0]["id"]
        else:
            payload = {"query": marker + "研究假设：下一季总负债占总资产的比例不超过40%。这项界线是演示设定。"
                       "请说明它对偿债风险的局限，并分别列出会改变看法的财报证据。不推测未知数字。",
                       "top_n_rules": 6, "top_k_experts": 2,
                       "watch": dict(issuer=issuer, metric="liabilities_pct", op="gt", threshold="40")}
            resp = request("/api/rag/ensemble", payload)
            key = resp["review"]["id"]
            require(any(r["id"] == key for r in request("/api/research")), "Case not listed")
        case = request("/api/research/" + key)
        sec = case["decision"]["secondary"]
        require(case["watch"]["issuer"] == issuer == case["baseline"]["issuer"] and
                sec["metadata"]["llm_provider"] == "deepseek" and len(sec["expert_opinions"]) == 2 and
                j.basis(sec) == case["evidence"] and
                sum(case["decision"]["primary"]["target_allocation"].values()) == 100,
                "Journal content mismatch")
        require(j.digest({k: v for k, v in case.items() if k not in ("checksum", "reviews", "poll")})
                == case["checksum"], "Receipt mismatch")
        print("example", issuer, case["baseline"]["period"], sec["metadata"]["llm_model"],
              [v["rule"]["rule_id"] for v in case["evidence"].values()],
              "counterevidence", len(sec["expert_opinions"]), "checks", len(case["reviews"]))
    print("resident verified")


if __name__ == "__main__":
    main()
