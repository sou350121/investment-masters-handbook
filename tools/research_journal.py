"""Private, append-only committee snapshots and deterministic filing reviews."""
from contextlib import closing, contextmanager
from datetime import date, datetime, timezone
from decimal import Decimal
from hashlib import sha256
import json
import operator
import os
from pathlib import Path
import re
import sqlite3
from typing import Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

from tools.filing_sources import Sources, next_end, require

ROOT = Path(__file__).resolve().parents[1]
OPS = {"lt": operator.lt, "lte": operator.le, "gt": operator.gt, "gte": operator.ge}
METRICS = {"current_ratio": ("current_assets", "current_liabilities", 1),
           "liabilities_pct": ("liabilities", "assets", 100)}
SENSITIVE = re.compile(r"(?i)(?:\b(?:sk-|or-|ghp_|github_pat_)[a-z0-9_-]{12,}|"
                       r"bearer\s+\S{8,}|(?:api[_ -]?key|password|access[_ -]?token)\s*[:=])")


class Watch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    issuer: str = Field(pattern=r"^(MSFT|TW:[0-9]{4})$")
    metric: Literal["current_ratio", "liabilities_pct"] | None = None
    op: Literal["lt", "lte", "gt", "gte"] | None = None
    threshold: str | None = Field(default=None, pattern=r"^(0|[1-9][0-9]{0,4})(\.[0-9]{1,6})?$")

    @model_validator(mode="after")
    def complete(self):
        if len({x is None for x in (self.metric, self.op, self.threshold)}) != 1:
            raise ValueError("Specify metric, operator and threshold together")
        return self


def resolve_watch(query, supplied):
    candidates = set(re.findall(r"(?<![A-Z0-9_:])(?:MSFT|TW:[0-9]{4})(?![A-Z0-9])", query.upper()))
    if "微軟" in query or "微软" in query or re.search(r"\bmicrosoft\b", query, re.I):
        candidates.add("MSFT")
    if "台積電" in query or "台积电" in query or "臺積電" in query:
        candidates.add("TW:2330")
    if supplied:
        require(not candidates or supplied.issuer in candidates, "issuer_conflict")
        return supplied
    if len(candidates) == 1:
        return Watch(issuer=candidates.pop())
    return None


def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def dump(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":"))


def digest(obj):
    return sha256(dump(obj).encode()).hexdigest()


def guard(data, *secrets):
    text = dump(data)
    if SENSITIVE.search(text) or any(key and len(key) >= 10 and key in text for key in secrets):
        raise ValueError("Remove credentials before review")


def owner(token):
    return "instance" if token == os.getenv("IMH_API_TOKEN") else sha256(
        ("imh-review-v1:" + token).encode()).hexdigest()


def describe(watch, base):
    if not watch:
        return ""
    line = f"\n登记公司 {watch.issuer}（{base['company']}），财报基准期 {base['period']}。"
    if watch.metric:
        label = {"current_ratio": "流动资产/流动负债（倍）", "liabilities_pct": "总负债/总资产（%）"}[watch.metric]
        sign = {"lt": "<", "lte": "<=", "gt": ">", "gte": ">="}[watch.op]
        line += f"研究者登记的反证条件是后续财报 {label} {sign} {watch.threshold}。只检验该项，不代表整份分析。"
    return line


def basis(secondary):
    """Freeze cited rules, not just positions in a future, mutable rule list."""
    rules = json.loads((ROOT / "config/decision_rules.generated.json").read_text(encoding="utf8"))["rules"]
    index = {r["rule_id"]: r for r in rules}
    cites = {c["id"]: c for c in secondary["citations"]}
    saved = {}
    for view in secondary["expert_opinions"]:
        counter = view.get("falsifier")
        require(view["citations"] and isinstance(counter, str) and len(counter.strip()) >= 8
                and counter.strip() != view["summary"].strip(), "missing_evidence")
        for pos in view["citations"]:
            c = cites[pos]
            r = index[c["rule_id"]]
            path = Path(r["source_file"])
            require((r["investor_id"], path.as_posix(), r["source_line"], r["evidence_level"])
                    == (view["expert"], c["source"].replace("\\", "/"), c["source_line"], c["evidence_level"])
                    and c["expert"] == view["expert"], "source_mismatch")
            raw = (ROOT / path).read_bytes()
            line = raw.decode("utf8").splitlines()[r["source_line"] - 1].strip()
            require(line.startswith("IF ") and line[3:].strip() in r["when"], "source_rule_changed")
            saved[str(pos)] = {"rule": r, "file_sha256": sha256(raw).hexdigest()}
    return saved


def fingerprint(snap):
    return digest({key: val for key, val in snap.items() if key not in {"source_date", "raw_sha256"}})


def compare(watch, snap):
    if not watch.metric:
        return {"verdict": "manual_review"}
    num, den, scale = METRICS[watch.metric]
    left, right = snap[num] * scale, snap[den]
    require(right > 0, "zero_denominator")
    triggered = OPS[watch.op](left, Decimal(watch.threshold) * right)
    return {"value": str(Decimal(left) / right), "numerator": snap[num], "denominator": right,
            "scale": scale, "verdict": "triggered" if triggered else "not_triggered"}


@contextmanager
def connect(path=None):
    target = Path(path or os.environ.get("IMH_JOURNAL", ROOT / "logs/research/decisions.sqlite3"))
    target.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
    with closing(sqlite3.connect(target, timeout=8)) as db, db:
        if os.name == "posix":
            target.chmod(0o600)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.executescript("""
            CREATE TABLE IF NOT EXISTS decisions(
                id TEXT PRIMARY KEY, owner TEXT NOT NULL, created TEXT NOT NULL,
                issuer TEXT, body TEXT NOT NULL, checksum TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_owner ON decisions(owner,created);
            CREATE TABLE IF NOT EXISTS reviews(
                seq INTEGER PRIMARY KEY, id TEXT NOT NULL REFERENCES decisions(id),
                period TEXT NOT NULL, fingerprint TEXT NOT NULL, body TEXT NOT NULL, checksum TEXT NOT NULL);
            CREATE INDEX IF NOT EXISTS by_case ON reviews(id,seq);
            CREATE TABLE IF NOT EXISTS poll(
                id TEXT PRIMARY KEY REFERENCES decisions(id), checked TEXT NOT NULL,
                status TEXT NOT NULL, last_ok TEXT);
        """)
        for table in ("decisions", "reviews"):
            for verb in ("update", "delete"):
                db.execute(f"""CREATE TRIGGER IF NOT EXISTS block_{table}_{verb}
                          BEFORE {verb} ON {table} BEGIN SELECT RAISE(ABORT, 'append only'); END""")
        yield db


def checked(row):
    obj = json.loads(row["body"])
    require(digest(obj) == row["checksum"], "record_integrity")
    return obj


def record(scope, question, decision, watch, baseline, path=None):
    require(bool(watch) == bool(baseline) and (not watch or baseline["issuer"] == watch.issuer),
            "baseline_mismatch")
    case = {"id": uuid4().hex, "created": now(), "question": question, "decision": decision,
            "watch": watch.model_dump() if watch else None, "baseline": baseline,
            "evidence": basis(decision["secondary"])}
    if watch and watch.metric:
        case["at_registration"] = compare(watch, baseline)
    guard(case, os.environ.get("DEEPSEEK_API_KEY"), os.environ.get("IMH_API_TOKEN"))
    with connect(path) as db:
        db.execute("INSERT INTO decisions VALUES(?,?,?,?,?,?)",
                   (case["id"], scope, case["created"], watch.issuer if watch else None,
                    dump(case), digest(case)))
    return {"id": case["id"], "created": case["created"], "checksum": digest(case),
            "watch": case["watch"], "baseline": baseline,
            "at_registration": case.get("at_registration"),
            "status": "watching" if watch else "manual_review"}


def history(scope, case_id=None, path=None, offset=0):
    with connect(path) as db:
        if case_id:
            row = db.execute("SELECT * FROM decisions WHERE owner=? AND id=?", (scope, case_id)).fetchone()
            if row is None:
                return None
            case = checked(row)
            case["checksum"] = row["checksum"]
            case["reviews"] = [checked(x) for x in db.execute(
                "SELECT * FROM reviews WHERE id=? ORDER BY seq", (case_id,))]
            poll = db.execute("SELECT checked,status,last_ok FROM poll WHERE id=?", (case_id,)).fetchone()
            case["poll"] = dict(poll) if poll else None
            return case
        rows = db.execute("""SELECT d.*,p.status,p.checked,p.last_ok,
                       (SELECT seq FROM reviews WHERE id=d.id ORDER BY seq DESC LIMIT 1) latest
                       FROM decisions d LEFT JOIN poll p ON p.id=d.id
                       WHERE d.owner=? ORDER BY d.created DESC,d.id DESC LIMIT 50 OFFSET ?""", (scope, offset))
        result = []
        for row in rows:
            case = checked(row)
            latest = checked(db.execute("SELECT * FROM reviews WHERE seq=?",
                                        (row["latest"],)).fetchone()) if row["latest"] else None
            result.append(dict(id=row["id"], created=row["created"], issuer=row["issuer"],
                               question=case["question"][:160], checked=row["checked"], last_ok=row["last_ok"],
                               status=row["status"] or ("watching" if row["issuer"] else "manual_review"),
                               last_verdict=latest["verdict"] if latest else None))
        return result


def evaluate(case, previous, snap):
    """A later snapshot can test only the registered condition, never the whole thesis."""
    watch = Watch.model_validate(case["watch"])
    require(snap["issuer"] == watch.issuer and snap["company"] == previous["company"]
            and snap["unit"] == previous["unit"], "issuer_or_unit_changed")
    period = date.fromisoformat(snap["period"])
    last = date.fromisoformat(previous["period"])
    require(period >= last, "regressed_period")
    if fingerprint(snap) == fingerprint(previous):
        return None
    entry = dict(recorded=now(), case_id=case["id"], decision_sha256=digest(case),
                 prior_sha256=fingerprint(previous), snapshot=snap)
    if period == last:
        return dict(entry, verdict="revision_review")
    if period != next_end(last):
        return dict(entry, verdict="period_gap")
    # Publishing time is unknown for a same-day release. TWSE's issue
    # date is a feed timestamp; it cannot date an earlier corporate disclosure.
    if (watch.issuer == "MSFT" and snap["source_date"] <= case["created"][:10]) or (
            watch.issuer.startswith("TW:") and period.isoformat() < case["created"][:10]):
        return dict(entry, verdict="date_review")
    return {**entry, **compare(watch, snap)}


def sweep(path=None, sources=None):
    source = sources or Sources()
    with connect(path) as db:
        work = db.execute("SELECT id,issuer FROM decisions WHERE issuer IS NOT NULL ORDER BY issuer").fetchall()
    counts = dict(tracked=len(work), new=0, unchanged=0, failed=0, manual=0)
    snapshots = {}
    for key, issuer in work:
        try:
            if issuer not in snapshots:
                snapshots[issuer] = source.latest(issuer)
            snap = snapshots[issuer]
            with connect(path) as db:
                db.execute("BEGIN IMMEDIATE")
                row = db.execute("SELECT * FROM decisions WHERE id=?", (key,)).fetchone()
                case = checked(row)
                last = db.execute("SELECT * FROM reviews WHERE id=? ORDER BY seq DESC LIMIT 1", (key,)).fetchone()
                previous = checked(last)["snapshot"] if last else case["baseline"]
                event = evaluate(case, previous, snap)
                if event:
                    db.execute("""INSERT INTO reviews(id,period,fingerprint,body,checksum)
                                  VALUES(?,?,?,?,?)""",
                               (key, snap["period"], fingerprint(snap), dump(event), digest(event)))
                stamp = now()
                db.execute("INSERT OR REPLACE INTO poll VALUES(?,?,?,?)", (key, stamp, "ok", stamp))
            counts["new" if event else "unchanged"] += 1
            if event and event["verdict"] not in ("triggered", "not_triggered"):
                counts["manual"] += 1
        except Exception as exc:
            counts["failed"] += 1
            with connect(path) as db:
                db.execute("""INSERT INTO poll(id,checked,status) VALUES(?,?,?)
                              ON CONFLICT(id) DO UPDATE SET checked=excluded.checked,status=excluded.status""",
                           (key, now(), "retry:" + type(exc).__name__))
    return counts
