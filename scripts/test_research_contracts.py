"""Offline consistency checks. No HTTP, market feed, vector model or credentials."""
import asyncio
from datetime import date
from pathlib import Path
import re

import pandas as pd
import pytest
from fastapi.testclient import TestClient

from services import backtest_platform as bp, rag_service as rs
from services.realtime_data import RealTimeDataPipeline
from tools.backtest_engine import BacktestEngine
from tools.rule_query import filter_by_keyword, load_rules

ROOT = Path(__file__).resolve().parents[1]

tw='''這家公司有護城河嗎？競爭優勢能持續嗎？
這個成長股貴不貴？值得買嗎？
這個便宜的股票是機會還是陷阱？
如何避免買到價值陷阱？
現在經濟在週期的哪個位置？該進攻還是防守？
流動性在擴張還是收縮？對市場有什麼影響？
有貨幣交易機會嗎？匯率有失衡嗎？
Fed 要轉向了嗎？該如何調整？
我的決策有偏誤嗎？
市場情緒在哪個極端？該貪婪還是恐懼？
這是泡沫嗎？會崩盤嗎？
該認錯止損嗎？
該如何配置股/債/商品/現金？
該持有多少現金？
該集中持股還是分散？
確信度和倉位該如何匹配？'''.splitlines()

text = (ROOT / 'decision_router.md').read_text(encoding="utf8")
rows = re.findall(r'### ([^\n]+)\n\*\*问题\*\*：(.*?)\n(.*?)\n\n\*\*决策规则',text,re.S)
assert len(rows) == len(tw) == 16


@pytest.mark.parametrize("row,traditional", list(zip(rows,tw)), ids=[r[0].split()[0] for r in rows])
def test_route_both_scripts(row, traditional):
    _, question, table = row
    preferred = {s.strip() for s in re.findall(r'^\| *([^|]*)\|',table,re.M)[2:] if s.strip()}
    client = TestClient(rs.app)
    answers = []
    for query in (question, traditional):
        result = client.post("/api/route", json={"text":query,"top_k":3})
        assert result.status_code == 200
        answers.append([(a["full_name"],a["score"]) for a in result.json()])
        assert answers[-1][0][0] in preferred
        assert all(score > 0 for _,score in answers[-1])
    assert answers[0] == answers[1]


def test_no_padding_and_keyword():
    assert rs._route_investors("明天有雨嗎？") == []
    rules = load_rules()
    assert filter_by_keyword(rules, "護城河") == filter_by_keyword(rules, "护城河") != []


def test_features_and_missing_evidence():
    score = lambda **x: rs._score_regimes(rs._load_policy(), x)
    assert score(inflation=6) == score(inflation_yoy=.06)
    assert score(credit_spread=3.5) == score(credit_spread_bps=350)
    assert score(vix=24)["id"] == "neutral"
    assert score(vix=24, inflation=6, gdp_growth=.2)["id"] == "stagflation"
    assert score(vix=24, inflation=1, gdp_growth=.2)["id"] != "stagflation"
    assert score(vix=24, inflation=6, gdp_growth=4)["id"] != "stagflation"
    assert score(vix=17, inflation=6)["id"] != "risk_on"
    with pytest.raises(rs.HTTPException):
        score(inflation=6, inflation_yoy=.5)


def test_scenarios(tmp_path, monkeypatch):
    async def no_network(*a):
        pytest.fail("scenario tests cannot mix live and historical inputs")
    monkeypatch.setattr(rs,"_auto_fill_features",no_network)
    monkeypatch.setattr(rs,"vectorstore",object())
    from types import SimpleNamespace
    sample = load_rules()[0]
    evidence = SimpleNamespace(page_content=sample["when"], metadata=sample)
    monkeypatch.setattr(rs,"query_vectorstore",lambda *a,**kw:[(evidence,0.1)])
    monkeypatch.setattr(rs,"AUDIT_PATH",tmp_path/"audit.jsonl")
    report = asyncio.run(rs.validate_all_scenarios())
    assert report.passed_count == report.total == 3, report
    import yaml
    d=yaml.safe_load(rs.SCENARIOS_PATH.read_text(encoding="utf8"))
    for s in d["scenarios"]:
        s["features"] = {"vix":s["features"]["vix"]}
    stripped = tmp_path/"stripped.yaml"
    stripped.write_text(yaml.safe_dump(d),encoding="utf8")
    monkeypatch.setattr(rs,"SCENARIOS_PATH",stripped)
    assert asyncio.run(rs.validate_all_scenarios()).failed_count == 3
    monkeypatch.setattr(rs, "SCENARIOS_PATH", ROOT / "config/scenarios.yaml")
    monkeypatch.setattr(rs, "query_vectorstore",lambda *a,**kw:[])
    assert asyncio.run(rs.validate_all_scenarios()).failed_count == 3


def test_fred_and_ttl(tmp_path):
    from datetime import timedelta, datetime
    def row(n,val):
        t=date.today()
        y,m=divmod(t.year*12 + t.month-1-n,12)
        return dict(date=date(y,m+1,1).isoformat(),value=str(val))
    class Session:
        def get(self,url,params,**kwargs):
            assert params['sort_order']=='desc' and params['limit']>=13 and not kwargs['allow_redirects']
            self.series=params["series_id"]
            return self
        async def __aenter__(self):
            self.status=200
            return self
        async def __aexit__(self,*args):pass
        async def json(self):
            if self.series=="CPIAUCSL":
                return {"observations":[row(12,100),row(0,106),row(1,99)]}
            return {"observations":[row(3,4.25),row(1,"."),row(0,5.)]}
    p = RealTimeDataPipeline(cache_dir=tmp_path)
    p.fred_api_key="offline"
    p.session=Session()
    assert asyncio.run(p.get_inflation_rate())==6
    assert asyncio.run(p.get_federal_funds_rate())==5
    assert p._get_from_cache("rate_change_3m_bps")==75
    assert asyncio.run(p.get_sp500_pe_ratio()) is None
    p._save_to_cache("test",9,timedelta(minutes=5))
    assert p._cache_timestamps["test"] < datetime.now()+timedelta(minutes=6)
    async def missing(*a,**kw):return {date.today():106.}
    p._cache.clear()
    p._fred=missing
    assert asyncio.run(p.get_inflation_rate()) is None


def frame(values):
    return pd.DataFrame({k:values for k in ("Open","High","Low","Close")},
                        index=pd.bdate_range("2020-01-01",periods=len(values)))


class Long(bp.BaseStrategy):
    def init(self):self.seen=[]
    def next(self):
        self.seen.append(len(self.data))
        self.position = float(len(self.data) < 4)


def test_accounting():
    cfg=bp.BacktestConfig(commission=.002)
    s=Long(cfg)
    r=bp.BacktestEngine(cfg).run(s,frame([90,100,110,120,130,140]),False)
    assert s.seen==[1,2,3,4,5,6]
    assert r.fills["index"].tolist()==[1,4]
    assert r.total_trades==1
    end=10000*1.30*.998/1.002
    assert r.equity_curve.iloc[-2:].to_list()==pytest.approx([end,end])
    assert r.trades.iloc[0]["pnl"]==pytest.approx((end/10000-1)*100)


def test_terminal_signal():
    v=[100,99,98,97,96,106]
    def run(values,close):
        cfg=bp.BacktestConfig(commission=0,trade_on_close=close)
        return bp.BacktestEngine(cfg).run(bp.SmaCrossStrategy(cfg,2,3),frame(values),False)
    assert run(v,False).fills.empty
    assert run(v,True).fills["index"].tolist()==[5]
    assert run(v+[110],False).fills["index"].tolist()==[6]
    assert run(v+[90],False).equity_curve.iloc[:6].to_list()==run(v,False).equity_curve.to_list()


@pytest.mark.parametrize("mode", ["A","B"])
def test_drift(tmp_path,mode):
    prices=pd.DataFrame({"SPY":[100,110,121],"SHY":100,"BIL":100,"GLD":100},
                        index=pd.bdate_range("2020-01-01",periods=3))
    sig=pd.DataFrame([dict(as_of_date="2020-01-01",risk_bias=1.,brief_text="fixture")])
    e=BacktestEngine(results_dir=str(tmp_path))
    if mode=="B":
        curve,_=e.run_backtest_B("test",prices,sig)
    else:
        e.committee_decide_allocation=lambda *a:{"primary":{"target_allocation":dict(stocks=80,bonds=10,gold=5,cash=5)}}
        curve,_=e.run_backtest_A("test",prices,sig,None)
    assert curve.iloc[-1]==pytest.approx(1.168)


def test_edition_matches_evidence():
    import json
    import yaml
    rules = load_rules()
    people = yaml.safe_load((ROOT / "config/investor_index.yaml").read_text(encoding="utf8"))["investors"]
    assert len({r["rule_id"] for r in rules}) == len(rules)
    assert {r["investor_id"] for r in rules} == {person["id"] for person in people}
    snapshot = ROOT / "tools/investment-expert/references/rules.json"
    assert json.loads(snapshot.read_text(encoding="utf8"))["rules"] == rules
    anti = json.loads((ROOT / "config/rule_challenges.json").read_text(encoding="utf8"))
    assert set(anti) == {r["rule_id"] for r in rules if r["evidence_level"] == "numeric_hypothesis"}
    assert len({v["challenge"] for v in anti.values()}) == len(anti)
    for r in rules:
        lines = (ROOT / r["source_file"]).read_text(encoding="utf8").splitlines()
        source = re.fullmatch(r"IF\s+(.+)", lines[r["source_line"]-1].strip(), re.I)
        assert source and r["when"].startswith(source[1].strip()), r["rule_id"]
        assert r["reading_url"].startswith("https://") and r["because"] and r["challenge"]
        if r["rule_id"] in anti:
            assert r["challenge_scope"] == "rule" and r["challenge"] == anti[r["rule_id"]]["challenge"]


@pytest.mark.parametrize("query,expected", [("客戶續約率下滑", "philip_fisher"),
                                          ("指數基金追蹤誤差", "john_bogle")])
def test_new_profiles(query, expected):
    top = rs._route_investors(query, top_k=1)
    assert top and top[0]["investor_id"] == expected, top


def test_lookup_cli():
    import sys, subprocess, json
    script = ROOT / "tools/investment-expert/scripts/lookup.py"
    def run(q):
        return json.loads(subprocess.check_output([sys.executable, "-B", str(script), q, "--limit", "1"]))
    assert run("火星降水觀測") == []
    assert run("費率")[0]["investor_id"] == "john_bogle"
    assert run("客戶續約率")[0]["investor_id"] == "philip_fisher"
    assert run("護城河") == run("护城河")


def test_vector_fingerprint(tmp_path):
    (tmp_path / "investors").mkdir()
    (tmp_path / "config").mkdir()
    p = tmp_path / "config/decision_rules.generated.json"
    p.write_bytes(b"{}\r\n")
    initial = rs._index_version(tmp_path)
    p.write_bytes(b"{}\n")
    assert initial == rs._index_version(tmp_path)
    (tmp_path / "investors/x.md").write_bytes(b"new")
    assert rs._index_version(tmp_path) != initial


def test_reading_list_preserves_previous_copy(tmp_path):
    from scripts.update_research_watch import refresh, SOURCES
    path = tmp_path / "list.md"
    def source(url, start=2026):
        def row(y):
            if url == SOURCES["reports"]:
                return f'<a href="{y}ar/linksannual{y%100}.html">report</a>'
            if url == SOURCES["letters"]:
                return f'<a href="{y}ltr.pdf">{y}</a>'
            return f'<div>Feb 10, {y} <a href="/insights/memo/topic-{y}">Memo {y}</a></div>'
        return ("".join(row(y) for y in range(start,start-8,-1)) +
                '<a href="https://example.org/not-official">wrong</a>').encode()
    def run(fetch):
        return refresh(fetch, path, date(2026,12,1))
    assert run(source) and not run(source)
    ok = path.read_bytes()
    assert b"example.org" not in ok and b"2026ltr" not in ok and ok.count(b"\n- ") == 18
    for bad in (lambda url: b"unavailable", lambda url: source(url, 2024)):
        with pytest.raises(ValueError):
            run(lambda url: bad(url) if url == SOURCES["reports"] else source(url))
        assert path.read_bytes() == ok


def test_investor_blend_retrieves_actual_position_terms():
    from examples.example_1_rag_backtest import InvestorBlendStrategy
    from examples._research_fixture import compare
    results = compare(InvestorBlendStrategy)
    assert len(results) == 1


def test_text_only_service(monkeypatch):
    monkeypatch.setenv("IMH_TEXT_ONLY","1")
    monkeypatch.setattr(rs,"VECTORSTORE_STATUS", dict(rs.VECTORSTORE_STATUS))
    monkeypatch.setattr(rs,"vectorstore",None)
    with TestClient(rs.app) as client:
        health = client.get("/api/health").json()
        assert health["search_mode"] == "text" and not health["vectorstore_ready"]
        for query, person in [("客戶續約與實際回款","philip_fisher"),
                              ("指数基金费率与换手成本","john_bogle"),("凯利比例","ed_thorp")]:
            hit = client.post("/api/rag/query",json={"query":query,"top_k":1}).json()[0]
            assert hit["metadata"]["investor_id"] == person
            assert hit["metadata"]["retrieval"] == "text"
        assert not client.post("/query",json={"query":"火星降水觀測"}).json()
        assert client.post("/query",json={"query":"  "}).status_code == 422
        assert client.post("/query",json={"query":"现金","top_k":0}).status_code == 422
        assert client.post("/api/policy/gate",json={"text":"risk"}).status_code == 503
        args = dict(query="凯利比例",source_type="rule",investor_id="ed_thorp",kind="other")
        rows = client.post("/query",json=args).json()
        assert rows[0]["metadata"]["rule_id"] == "ed_thorp:other:001"
        assert all(r["metadata"]["kind"]=="other" for r in rows)
        assert client.post("/query",json={**args,"investor_id":"philip_fisher"}).json() == []


def test_hybrid_uses_live_text_and_deduplicates(monkeypatch):
    from types import SimpleNamespace
    rid = "ed_thorp:other:001"
    class Store:
        def similarity_search_with_score(self, query, k, filter):
            return [(SimpleNamespace(page_content=rule,
                        metadata={"investor_id":owner,"rule_id":rule,"source_type":"rule"}), .1)
                        for rule,owner in [(rid,"ed_thorp"),("other","ed_thorp"),("excluded","wrong")]]
    monkeypatch.setattr(rs,"vectorstore",Store())
    req = rs.QueryRequest(query=rid,investor_id="ed_thorp",source_type="rule",top_k=3)
    rows = asyncio.run(rs.query(req))
    assert [r.metadata["rule_id"] for r in rows] == [rid, "other"]
    assert [r.metadata["retrieval"] for r in rows] == ["text", "vector"]


def _small_store_data():
    import numpy as np
    from types import SimpleNamespace
    from tools.local_vectors import DIM
    docs = [SimpleNamespace(page_content=text, metadata=dict(
        source_type="rule", investor_id=owner, kind="other", rule_id=owner+":other:001"))
        for text, owner in [("客户续约和实际回款", "philip_fisher"), ("仓位与风险", "ed_thorp")]]
    def encode(texts):
        return np.stack([np.eye(1, DIM, k=int(text != docs[0].page_content), dtype=np.float32)[0]
                         for text in texts])
    return docs, encode


def test_exact_vector_roundtrip_and_filters(tmp_path):
    from tools.local_vectors import LocalVectors
    docs, encode = _small_store_data()
    store = LocalVectors(docs, tmp_path, encode)
    assert store.cache == "built"
    exact = store.similarity_search_with_score(docs[0].page_content)
    assert exact[0][1] == 0 and exact[1][1] == 1
    loaded = LocalVectors(docs, tmp_path, encode)
    assert loaded.cache == "loaded"
    subset = {"$and":[{"investor_id":"ed_thorp"},{"source_type":"rule"}]}
    assert loaded.similarity_search_with_score(docs[0].page_content, filter=subset) == [exact[1]]
    assert loaded.similarity_search_with_score("test", filter={"kind":"entry"}) == []
    with pytest.raises(ValueError):
        loaded.similarity_search_with_score("test", filter={"bad":1})
    assert loaded.research_rules("客戶續約和實際回款",1)[0][0].metadata["investor_id"]=="philip_fisher"
    assert loaded.research_rules("客戶續約和實際回款",2)==loaded.research_rules("客户续约和实际回款",2)
    with pytest.raises(ValueError):
        loaded.similarity_search_with_score("test", filter={"$and":[None]})
    docs.reverse()
    assert LocalVectors(docs,tmp_path,encode).cache == "rebuilt"


def test_damaged_store_repaired_only_after_query_check(tmp_path):
    from tools.local_vectors import LocalVectors
    docs, encode = _small_store_data()
    LocalVectors(docs,tmp_path,encode)
    f = next(tmp_path.glob("*.npz"))
    f.write_bytes(b"interrupted")
    def mismatch(texts):
        return encode(texts) if len(texts)>1 else encode([docs[0].page_content])
    with pytest.raises(ValueError, match="disagrees"):
        LocalVectors(docs, tmp_path, mismatch)
    assert f.read_bytes()==b"interrupted"
    assert LocalVectors(docs,tmp_path,encode).cache=="rebuilt"
    assert LocalVectors(docs,tmp_path,encode).cache=="loaded"
    with pytest.raises(ValueError, match="duplicate"):
        LocalVectors([docs[0],docs[0]], tmp_path, encode)


@pytest.mark.parametrize("fault", ["nan", "zero", "dimension", "length"])
def test_vector_integrity(fault,tmp_path):
    from tools.local_vectors import LocalVectors
    docs, encode = _small_store_data()
    def bad(texts):
        data=encode(texts)
        if fault=="nan":
            data[0,0]=float("nan")
        if fault=="zero":
            data[0]=0.
        if fault=="dimension":
            return data[:,1:]
        if fault=="length":
            return data[:1]
        return data
    with pytest.raises(ValueError):
        LocalVectors(docs,tmp_path,bad)
    assert not list(tmp_path.glob("*.npz"))


@pytest.mark.parametrize("fault", ["cross", "missing", "unknown", "nan", "duplicate", "out_of_range", "empty", "no_counter", "same_counter", "inline_conflict"])
def test_unsupported_committee_rejected(fault):
    from tools.rag_core import _check_opinions
    people=["john_bogle","philip_fisher"]
    hits=[{"metadata":{"investor_id":p,"rule_id":p+":other:001"}} for p in people]
    ops=[dict(expert=p,summary="recheck",falsifier="原始账单显示回款已恢复",citations=[i+1],confidence=.7,impact=0.) for i,p in enumerate(people)]
    data=dict(experts=people,expert_opinions=ops,consensus="x",synthesis="y",conflicts="z")
    _check_opinions(data,people,hits)
    if fault=="cross": ops[1]["citations"]=[1]
    if fault=="missing": ops[0]["citations"]=[]
    if fault=="unknown": ops[1]["citations"]=[3]
    if fault=="nan": ops[1]["impact"]=float("nan")
    if fault=="duplicate": ops[1]=ops[0]
    if fault=="out_of_range": ops[1]["confidence"]=1.1
    if fault=="empty": data["consensus"]=" "
    if fault=="inline_conflict": ops[0]["summary"]="与来源无关的断言[2]"
    if fault=="no_counter": del ops[0]["falsifier"]
    if fault=="same_counter": ops[0]["falsifier"]=ops[0]["summary"]
    with pytest.raises(ValueError):
        _check_opinions(data,people,hits)


def test_deepseek_selection_and_incomplete_response(monkeypatch):
    import json
    from tools.llm_bridge import LLMBridge, LLMBridgeError
    monkeypatch.setenv("LLM_PROVIDER","deepseek")
    monkeypatch.setenv("LLM_BASE_URL","https://example.invalid")
    for k in ("DEEPSEEK_API_KEY","LLM_API_KEY"):
        monkeypatch.delenv(k,raising=False)
    monkeypatch.setenv("OPENAI_API_KEY","unused")
    b=LLMBridge()
    assert not b.is_configured() and b._build_url()=="https://api.deepseek.com/chat/completions"
    for reason in ["length", "content_filter", None]:
        payload={"choices":[{"finish_reason":reason,"message":{"content":"{}"}}]}
        with pytest.raises(LLMBridgeError):
            b._parse_response(json.dumps(payload).encode())

# Keep the focused journal suite in the existing offline CI entry point.
from scripts.test_filing_review import (  # noqa: E402,F401
    test_append_only_and_retry, test_bad_watch, test_broken_source_never_becomes_clear,
    test_duplicate_and_redirect, test_http_private_ledger, test_issuer_and_boundary,
    test_no_backdating_or_proxies, test_recording_policy, test_release_table, test_source_rejects,
)
