"""Strictly offline. Test both attribution and timing, not just a 'ready' flag."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from tools import filing_sources as src, research_journal as j

TW_ROW = {"公司代號": "2330", "公司名稱": "測試公司", "出表日期": "1141115", "年度": "114",
          "季別": "3", "資產總計": "200", "負債總計": "80", "權益總計": "120", "流動資產": "105.00",
          "流動負債": "70", "非流動資產": "95", "非流動負債": "10"}


def snapshot(**kw):
    return src.taiwan(json.dumps([{**TW_ROW, **kw}]).encode(), "TW:2330")


def watch(**kw):
    return j.Watch(**dict({"issuer": "TW:2330", "metric": "liabilities_pct",
                           "op": "lt", "threshold": "40"}, **kw))


def sample_decision():
    row = next(r for r in json.loads((j.ROOT / "config/decision_rules.generated.json")
               .read_text(encoding="utf8"))["rules"] if r["rule_id"] == "philip_fisher:other:001")
    view = dict(expert=row["investor_id"], summary="复核客户回款", impact=0.1, confidence=0.3,
                citations=[1], falsifier="同批续约客户回款连续改善")
    citation = dict(expert=view["expert"], id=1, rule_id=row["rule_id"], source=row["source_file"],
                    source_line=row["source_line"], evidence_level=row["evidence_level"])
    return dict(primary=dict(target_allocation=dict(stocks=40, bonds=20, gold=20, cash=20),
                             one_liner="test", confidence=0.3),
                secondary=dict(experts=[view["expert"]], consensus="review", conflicts="unknown",
                               synthesis="pending", citations=[citation], expert_opinions=[view],
                               ensemble_adjustment=dict(final_multiplier_offset=0, primary_expert=view["expert"],
                                                        conflict_detected=False, resolution="pending")))


@pytest.mark.parametrize("bad", [
    {"公司代號": "2331"}, {"年度": "199"}, {"季別": "0"}, {"出表日期": "1140801"},
    {"資產總計": "0"}, {"權益總計": "119"}, {"流動負債": "0"},
    {"非流動負債": "12"}, {"資產總計": "NaN"}, {"流動資產": "1,05"},
])
def test_source_rejects(bad):
    with pytest.raises(ValueError):
        snapshot(**bad)


def test_duplicate_and_redirect():
    with pytest.raises(ValueError):
        src.taiwan(json.dumps([TW_ROW, TW_ROW]).encode(), "TW:2330")
    with pytest.raises(ValueError):
        src.fetch("https://www.microsoft.com.other.invalid/en-us/investor/default")
    with pytest.raises(ValueError):
        src.microsoft_latest(b'<a href="https://bad.invalid/en-us/investor/earnings/fy-2027-q1/press-release-webcast">')


def microsoft_html():
    labels = ["Total assets", "Total liabilities", "Total stockholders' equity",
              "Total current assets", "Total current liabilities", "Total liabilities and stockholders' equity"]
    rows = "".join(f"<tr><td>{name}</td><td>{n}</td><td>20</td></tr>"
                   for name, n in zip(labels, [200, 80, 120, 105, 70, 200]))
    return ("<title>FY26 Q1 - Press Releases - Investor Relations - Microsoft</title>"
            "<p>REDMOND, Wash. — October 28, 2025 — Microsoft Corp. today announced the following results "
            "for the quarter ended September 30, 2025</p><p>BALANCE SHEETS (In millions) (Unaudited)</p>"
            "<table><tr><td>September 30, 2025</td><td>June 30, 2025</td></tr>"
            "<tr><td>Assets</td></tr>" + rows + "</table>")


@pytest.mark.parametrize("before,after", [
    ("FY26 Q1", "FY25 Q1"), ("In millions", "In thousands"), ("June 30, 2025", "June 30, 2026"),
    ("<td>September", "<td>June"), ("<td>80", "<td>79"), ("Microsoft Corp.", "Other Corp."),
])
def test_release_table(before, after):
    s = microsoft_html()
    assert src.microsoft(s.encode(), 2026, 1)["liabilities"] == 80
    with pytest.raises(ValueError):
        src.microsoft(s.replace(before, after).encode(), 2026, 1)


@pytest.mark.parametrize("change", [dict(issuer="TW:12345"), dict(threshold="NaN"),
                                    dict(threshold=0.2), dict(metric="revenue"),
                                    dict(op=None), dict(issuer="MSFT?"), dict(other=True)])
def test_bad_watch(change):
    with pytest.raises(ValueError):
        watch(**change)


def test_issuer_and_boundary():
    assert j.resolve_watch("台積電", None).issuer == "TW:2330"
    assert j.resolve_watch("MSFT and TW:2330", None) is None
    assert j.resolve_watch("a simple question", None) is None
    with pytest.raises(ValueError):
        j.resolve_watch("MSFT", watch())
    assert j.compare(watch(), snapshot())["verdict"] == "not_triggered"
    assert j.compare(watch(op="lte"), snapshot())["verdict"] == "triggered"
    assert j.compare(watch(metric="current_ratio", threshold="1.5", op="gt"), snapshot())["verdict"] == "not_triggered"
    with pytest.raises(ValueError):
        j.guard("Bearer " + "x" * 30)


def test_append_only_and_retry(tmp_path, monkeypatch):
    monkeypatch.setattr(j, "now", lambda: "2025-11-20T00:00:00+00:00")
    db = tmp_path / "private.sqlite"
    start = snapshot()
    saved = j.record("a", "研究", sample_decision(), watch(), start, db)
    key = saved["id"]
    assert not j.history("b", key, db)
    assert not j.history("b", path=db)
    changed = snapshot(季別="4", 出表日期="1150217", 負債總計="79", 非流動負債="9", 權益總計="121")
    def poll(s):
        return j.sweep(db, SimpleNamespace(latest=lambda _: s))
    assert poll(start)["unchanged"] == 1
    assert poll({**start, "source_date": "2025-11-17", "raw_sha256": "new"})["unchanged"] == 1
    assert poll(changed)["new"] == 1
    assert poll(changed)["unchanged"] == 1
    assert poll(start)["failed"] == 1
    case = j.history("a", key, db)
    assert case["poll"]["status"].startswith("retry") and case["poll"]["last_ok"]
    assert case["reviews"][0]["verdict"] == "triggered"
    assert case["reviews"][0]["decision_sha256"] == saved["checksum"]
    assert poll({**changed, "assets": 202, "equity": 123})["manual"] == 1
    case = j.history("a", key, db)
    assert case["reviews"][-1]["verdict"] == "revision_review"
    assert len(case["reviews"]) == 2 and case["baseline"] == start
    with pytest.raises(sqlite3.IntegrityError), j.connect(db) as c:
        c.execute("DELETE FROM reviews")
    with pytest.raises(sqlite3.IntegrityError), j.connect(db) as c:
        c.execute("UPDATE decisions SET body='{}'")


def test_no_backdating_or_proxies():
    s = snapshot()
    case = dict(id="test", watch=watch().model_dump(), created="2025-12-01")
    event = j.evaluate(case, s, {**s, "period": "2026-03-31"})
    assert event["verdict"] == "period_gap"
    new = {**s, "period": "2025-12-31", "source_date": "2026-02-03"}
    assert j.evaluate({**case, "watch": {"issuer": "TW:2330"}}, s, new)["verdict"] == "manual_review"
    assert j.evaluate({**case, "created": "2026-01-01"}, s, new)["verdict"] == "date_review"
    case.update(watch=watch(issuer="MSFT").model_dump(), created="2026-02-03")
    assert j.evaluate(case, {**s, "issuer": "MSFT"}, {**new, "issuer": "MSFT"})["verdict"] == "date_review"
    with pytest.raises(ValueError):
        j.evaluate(case, s, new)


def test_broken_source_never_becomes_clear(tmp_path):
    db = tmp_path / "db"
    j.record("a", "Q", sample_decision(), watch(), snapshot(), db)
    j.record("a", "P", sample_decision(), None, None, db)
    def offline(_):
        raise TimeoutError
    assert j.sweep(db, SimpleNamespace(latest=offline)) == dict(tracked=1, new=0, unchanged=0, failed=1, manual=0)
    assert {x["status"] for x in j.history("a", path=db)} == {"manual_review", "retry:TimeoutError"}


def test_http_private_ledger(monkeypatch, tmp_path):
    from services import rag_service as api
    from tools import rag_core
    monkeypatch.setenv("IMH_PRIVATE", "1")
    monkeypatch.setenv("IMH_API_TOKEN", "test-instance-only")
    monkeypatch.setenv("IMH_JOURNAL", str(tmp_path / "journal"))
    monkeypatch.setattr(api, "vectorstore", object())
    monkeypatch.setattr(src.Sources, "latest", lambda *_: snapshot())
    d = sample_decision()
    monkeypatch.setattr(rag_core, "run_ensemble_committee", lambda *a: deepcopy(d))
    client = TestClient(api.app)
    assert client.get("/review").status_code == 200
    assert client.get("/api/research").status_code == 401
    assert client.get("/api/research", headers={"Authorization": "Bearer sk-fake"}).status_code == 401
    client.headers["Authorization"] = "Bearer test-instance-only"
    payload = dict(query="台積電", watch=watch().model_dump())
    resp = client.post("/api/rag/ensemble", json=payload)
    assert resp.status_code == 200, resp.text
    key = resp.json()["review"]["id"]
    response = client.get("/api/research/" + key)
    assert response.headers["cache-control"] == "no-store"
    assert response.json()["evidence"]["1"]["rule"]["investor_id"] == "philip_fisher"
    assert "test-instance-only" not in response.text
    d["secondary"]["citations"][0]["source_line"] += 1
    assert client.post("/api/rag/ensemble", json=payload).status_code == 502
    assert len(client.get("/api/research").json()) == 1
    monkeypatch.setattr(src.Sources, "latest", lambda *_: 1/0)
    assert client.post("/api/rag/ensemble", json=payload).status_code == 503
    assert len(client.get("/api/research").json()) == 1


def test_recording_policy(monkeypatch, tmp_path):
    from services import rag_service as api
    from tools import rag_core
    monkeypatch.delenv("IMH_PRIVATE", raising=False)
    monkeypatch.delenv("IMH_JOURNAL", raising=False)
    (tmp_path / "config").mkdir()
    rules = Path("config/decision_rules.generated.json")
    (tmp_path / rules).write_bytes((j.ROOT / rules).read_bytes())
    monkeypatch.setattr(j, "ROOT", tmp_path)
    monkeypatch.setenv("IMH_API_TOKEN", "sample-local-only")
    monkeypatch.setattr(api, "vectorstore", object())
    decision = sample_decision()
    decision["secondary"]["expert_opinions"][0].pop("falsifier")
    flags = []
    def legacy(*args):
        flags.append(args[-1])
        return deepcopy(decision)
    monkeypatch.setattr(rag_core, "run_ensemble_committee", legacy)
    client = TestClient(api.app)
    client.headers["Authorization"] = "Bearer sample-local-only"
    q = dict(query="general question")
    reply = client.post("/api/rag/ensemble", json=q)
    assert reply.json()["review"] == {"status": "not_recorded"}
    assert not (tmp_path / "logs").exists()
    assert client.post("/api/rag/ensemble", json={**q, "record": True}).status_code == 502
    monkeypatch.setenv("IMH_PRIVATE", "1")
    assert client.post("/api/rag/ensemble", json={**q, "record": False}).status_code == 502
    monkeypatch.delenv("IMH_PRIVATE")
    monkeypatch.setenv("IMH_JOURNAL", str(tmp_path / "private.sqlite"))
    assert client.post("/api/rag/ensemble", json=q).status_code == 502
    assert flags == [False, True, True, True]
    assert client.get("/api/research").json() == []
