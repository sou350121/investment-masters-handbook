"""Local text evidence for ordinary handbook searches, independent of embeddings."""
from collections import Counter
from functools import lru_cache
import json
import math
from pathlib import Path
import re

from tools.query_text import search_text


def _terms(value):
    words = set(re.findall(r"[a-z0-9_][a-z0-9_:.%-]+", value))
    for run in re.findall(r"[\u4e00-\u9fff]+", value):
        for size in (2, 3):
            words.update(run[n:n+size] for n in range(len(run)-size+1))
    return words


@lru_cache(maxsize=1)
def index(root: Path):
    rows = []
    frequency = Counter()

    def add(body, content, meta):
        norm = search_text(body).casefold()
        tokens = _terms(norm)
        rows.append((norm, tokens, content, meta))
        frequency.update(tokens)

    data = json.loads((root / "config/decision_rules.generated.json").read_text(encoding="utf8"))
    for r in data["rules"]:
        meta = {k: r[k] for k in ("investor_id", "kind", "rule_id", "source_line", "evidence_level")}
        meta.update(source=r["source_file"], source_type="rule", retrieval="text")
        rule = f"IF {r['when']}\nTHEN {r['then']}\nBECAUSE {r['because']}"
        content = (f"{rule}\n手册整理 · {r['rule_id']} · {r['evidence_level']}\n"
                   f"反查　{r['challenge']}\n位置　{r['source_file']}:{r['source_line']}\n"
                   f"背景阅读　{r['reading_url']}")
        add(rule + " " + r["rule_id"], content, meta)
    for path in sorted((root / "investors").glob("*.md")):
        body = path.read_text(encoding="utf8").split("\n---\n", 1)[-1]
        # Rule blocks are indexed above with their evidence and stable ID.
        body = re.sub(r"\x60{3}.*?\x60{3}", "", body, flags=re.S)
        for i, chunk in enumerate(re.split(r"\n\s*\n", body)):
            chunk = chunk.strip()
            plain = re.sub(r"https?://\S+", "", chunk)
            if not plain or len(plain) < 5:
                continue
            add(plain, chunk, dict(source_type="investor_doc", investor_id=path.stem,
                source=path.relative_to(root).as_posix(), paragraph=i, retrieval="text"))
    return rows, frequency


def lookup(root, query, filters, limit):
    query = search_text(query).casefold()
    terms = _terms(query)
    if not terms:
        return []
    rows, frequency = index(root)
    weights = {t: math.log(1 + len(rows)/(1 + frequency[t])) for t in sorted(terms)}
    total = sum(weights.values())
    hits = []
    for body, words, content, meta in rows:
        if any(meta.get(k) != v for k, v in filters.items()):
            continue
        shared = terms & words
        exact = query in body
        if not exact and len(shared) < min(2, len(terms)):
            continue
        coverage = sum(weights[t] for t in sorted(shared)) / total
        score = .8 * coverage + .2 * exact
        if score < .15 and not exact:
            continue
        hits.append((min(1., score), content, meta))
    hits.sort(key=lambda row: -row[0])
    return hits[:limit]
