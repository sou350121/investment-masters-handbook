"""End-to-end IMH check on a temporary loopback port. Paid synthesis is opt-in."""
import argparse
import http.client
import json
import os
from pathlib import Path
import secrets
import socket
import sys
import threading
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
QUESTION = "虚构研究案例：客户续约和实际回款走弱，保守估值与安全边际怎么复核？请给出相反解释和可核查依据，勿假设实时行情。"


def check(ok, message):
    if not ok:
        raise RuntimeError(message)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--committee", action="store_true", help="One real DeepSeek call using public handbook rules")
    args = parser.parse_args()
    import uvicorn
    import yaml
    token = secrets.token_urlsafe(32)
    os.environ.update(IMH_API_TOKEN=token, IMH_TEXT_ONLY="0", IMH_VECTOR_BACKEND="numpy",
                      HF_HUB_OFFLINE="1", TRANSFORMERS_OFFLINE="1", ANONYMIZED_TELEMETRY="false")
    if args.committee:
        check(os.getenv("DEEPSEEK_API_KEY"), "Missing DeepSeek configuration")
        os.environ.update(LLM_PROVIDER="deepseek", LLM_MODEL="deepseek-flash",
                          LLM_MAX_RETRIES="1", LLM_TIMEOUT_S="75", LLM_MAX_TOKENS="2800")
    from services import rag_service as service
    evidence = json.loads((ROOT / "config/decision_rules.generated.json").read_text(encoding="utf8"))
    rules = {x["rule_id"]: x for x in evidence["rules"]}
    def validate_source(meta, who):
        r = rules[meta["rule_id"]]
        check((r["investor_id"], r["source_file"], r["source_line"], r["evidence_level"]) ==
              (who, meta["source"], meta["source_line"], meta["evidence_level"]), "Citation mismatch")
        line = (ROOT / r["source_file"]).read_text(encoding="utf8").splitlines()[r["source_line"]-1]
        check(line.strip().startswith("IF ") and line.strip()[3:].strip() in r["when"], "Wrong source line")

    with socket.socket() as sock:
        sock.bind(("127.0.0.1",0))
        port = sock.getsockname()[1]
        config = uvicorn.Config(service.app, host="127.0.0.1", port=port, log_level="error", access_log=False)
        server = uvicorn.Server(config)
        worker = threading.Thread(target=server.run, kwargs={"sockets":[sock]}, daemon=True)
        worker.start()

        def request(path, data=None, *, auth=False, expected=200):
            connection = http.client.HTTPConnection("127.0.0.1",port,timeout=110)
            headers = {"Content-Type":"application/json"}
            if auth:
                headers["Authorization"] = "Bearer " + token
            try:
                connection.request("GET" if data is None else "POST", path,
                             json.dumps(data).encode() if data is not None else None, headers)
                resp = connection.getresponse()
                result = json.loads(resp.read())
                if resp.status != expected:
                    detail = result.get("detail","") if isinstance(result,dict) else ""
                    safe = str(detail) if str(detail).startswith(("LLM HTTPError ", "Committee response failed", "Incomplete model", "LLM network error")) else ""
                    raise RuntimeError(f"{path} HTTP {resp.status} {safe[:42]}")
                return result
            finally:
                connection.close()

        try:
            deadline = time.monotonic()+310
            while not server.started:
                check(worker.is_alive() and time.monotonic()<deadline, "Service failed to start")
                time.sleep(.1)
            while True:
                health = request("/health")
                state = health["vectorstore_status"]
                if health["vectorstore_ready"]:
                    break
                check(state["state"] != "failed" and time.monotonic()<deadline, f"Index not ready: {state.get('last_error')}")
                time.sleep(.4)
            count = health["vectorstore_doc_count"]
            check(health["vector_backend"]=="numpy" and count==state["expected_count"]
                  and state["rule_count"]==len(rules) and count>len(rules), "Index incomplete")
            print("vectors",state["cache"],count,"rules",len(rules),flush=True)
            for q, owner in [("客戶續約與實際回款","philip_fisher"),("指数基金费率与换手成本","john_bogle"),("凱利比例","ed_thorp")]:
                hits = request("/api/rag/query",dict(query=q,top_k=5),auth=True)
                check(hits[0]["metadata"]["investor_id"]==owner, "Top hit mismatch")
                check(any(x["metadata"]["retrieval"]=="vector" for x in hits), "No vector result")
                print("search",owner,"ok")
            hits = request("/query",dict(query="repeat customer payments", investor_id="philip_fisher",
                                          kind="other",source_type="rule",top_k=10))
            check(len(hits)==sum(r["investor_id"]=="philip_fisher" and r["kind"]=="other" for r in rules.values()), "Filter failed")
            for hit in hits:
                validate_source(hit["metadata"],"philip_fisher")
            check(not request("/query",dict(query="凱利比例", investor_id="missing_id", source_type="rule")),
                  "Unexpected unfiltered evidence")
            scenarios = yaml.safe_load(service.SCENARIOS_PATH.read_text(encoding="utf8"))["scenarios"]
            report = request("/api/policy/validate_all",{})
            check(report["total"]==report["passed_count"]==len(scenarios)>0,"Scenario expectations failed")
            for s in scenarios:
                gate = request("/api/policy/gate?auto_fill_features=false",
                               dict(text=s["description"],features=s["features"],portfolio_state=s["portfolio_state"]))
                check(gate["regime"]["id"]==s["expected_regime"] and gate["rule_hits"],"Regime or evidence lost")
                for h in gate["rule_hits"]:
                    validate_source(h["metadata"],h["metadata"]["investor_id"])
                print("risk",s["id"],gate["regime"]["id"],len(gate["rule_hits"]),gate["risk_overlay"]["multipliers"]["risk_multiplier"])
            request("/api/policy/gate?auto_fill_features=false",
                    dict(text="check",features={"inflation":6.0,"inflation_yoy":.5}),expected=422)
            from tools.rag_core import ensemble_reasoning
            prepared = ensemble_reasoning(service.vectorstore, QUESTION, top_n_rules=6, top_k_experts=2)
            check(len(prepared["experts"])==2 and prepared["experts"][0]=="philip_fisher",
                  "Unexpected committee selection")
            print("retrieved", prepared["experts"])
            body = dict(query=QUESTION,top_n_rules=6,top_k_experts=2,record=True)
            request("/api/rag/ensemble",body,expected=401)
            if args.committee:
                check(health["committee_configured"], "Missing committee configuration")
                decision = request("/api/rag/ensemble",body,auth=True)
                secondary = decision["secondary"]
                weights = decision["primary"]["target_allocation"]
                check(sum(weights.values())==100 and min(weights.values())>=0, "Allocation totals")
                check(secondary["metadata"]["llm_provider"]=="deepseek", "Unexpected provider")
                citations = {r["id"]:r for r in secondary["citations"]}
                views = secondary["expert_opinions"]
                check({r["expert"] for r in views}==set(prepared["experts"]), "Unexpected panel")
                for op in views:
                    check(op["citations"], "Empty citation")
                    for idx in op["citations"]:
                        validate_source(citations[idx],op["expert"])
                print("committee",secondary["metadata"]["llm_model"],
                      [(op["expert"],[citations[n]["rule_id"] for n in op["citations"]]) for op in views],
                      "allocation_total",sum(weights.values()))
            else:
                print("External synthesis NOT run. Authentication rejection verified.")
        finally:
            server.should_exit=True
            worker.join(60)
            check(not worker.is_alive(), "Server cleanup failed")


if __name__ == "__main__":
    main()
