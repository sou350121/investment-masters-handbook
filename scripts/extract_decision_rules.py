import re
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from _utils import parse_front_matter, read_text, repo_root


def _make_rule(rule_id, investor_id, kind, when, then, because, source_file):
    return {
        "rule_id": rule_id,
        "investor_id": investor_id,
        "kind": kind,
        "when": when,
        "then": then,
        "because": because,
        "source_file": source_file,
    }


RE_IF = re.compile(r"^IF\s+(.*)$", re.IGNORECASE)
RE_THEN = re.compile(r"^THEN\s+(.*)$", re.IGNORECASE)
RE_BECAUSE = re.compile(r"^BECAUSE\s+(.*)$", re.IGNORECASE)


def _stable_rule_id(investor_id: str, kind: str, idx: int) -> str:
    return f"{investor_id}:{kind}:{idx:03d}"


def _parse_rule_block(block):
    """
    Parse a code fence body that contains multiple IF/THEN/BECAUSE sequences.
    Return list of (when, then, because)
    """
    lines = [ln.strip() for ln in block.splitlines()]
    rules = []

    cur_when = []
    cur_then = []
    cur_because = []
    state = None

    def flush():
        nonlocal cur_when, cur_then, cur_because, state
        if cur_when and cur_then:
            because = " ".join(cur_because).strip() if cur_because else None
            rules.append((" ".join(cur_when).strip(), " ".join(cur_then).strip(), because))
        cur_when, cur_then, cur_because, state = [], [], [], None

    for ln in lines + [""]:  # sentinel empty line
        if not ln:
            flush()
            continue

        m_if = RE_IF.match(ln)
        m_then = RE_THEN.match(ln)
        m_because = RE_BECAUSE.match(ln)

        if m_if:
            # start new rule
            if cur_when and cur_then:
                flush()
            state = "when"
            cur_when.append(m_if.group(1).strip())
            continue
        if m_then:
            state = "then"
            cur_then.append(m_then.group(1).strip())
            continue
        if m_because:
            state = "because"
            cur_because.append(m_because.group(1).strip())
            continue

        # continuation line
        if state == "when":
            cur_when.append(ln)
        elif state == "then":
            cur_then.append(ln)
        elif state == "because":
            cur_because.append(ln)
        else:
            # ignore stray lines (e.g., titles) to avoid noise
            continue

    return rules


def extract_from_investor_md(path: Path) -> List[Dict[str, Any]]:
    text = read_text(path)
    fm = parse_front_matter(text)
    investor_id = path.stem
    body = text
    if fm:
        investor_id = str(fm.data.get("investor_id") or investor_id)
        body = fm.body

    # Locate the DECISION_RULES section
    lines = body.splitlines()
    start_idx = -1
    for i, line in enumerate(lines):
        if "decision_rules" in line.lower():
            start_idx = i
            break
    
    if start_idx == -1:
        return []

    relevant_lines = lines[start_idx:]
    extracted = []
    per_kind_counter = {}
    current_header = ""
    
    in_code_block = False
    current_block_lines = []

    source_offset = len(text.splitlines()) - len(relevant_lines) + 1
    note = re.search(r"^> \*\*.*阅读边界.*?\]\((https://\S+)\)\s*\n> (.+)$", text, re.M)
    for lineno, line in enumerate(relevant_lines, source_offset):
        trimmed = line.strip()
        
        # Header detection
        if not in_code_block and trimmed.startswith("#"):
            current_header = trimmed.lower()
            continue
            
        # Code block detection
        if trimmed.startswith("```"):
            if not in_code_block:
                in_code_block = True
                current_block_lines = []
            else:
                # End of code block
                in_code_block = False
                code_content = "\n".join(current_block_lines)
                
                # Determine kind
                kind = "other"
                if any(x in current_header for x in ["买入", "buy", "entry"]):
                    kind = "entry"
                elif any(x in current_header for x in ["卖出", "sell", "exit"]):
                    kind = "exit"
                elif any(x in current_header for x in ["不买", "avoid", "风险", "risk", "flags", "止损"]):
                    kind = "risk_management"
                
                if kind == "other":
                    lower_code = code_content.lower()
                    if any(x in lower_code for x in ["买入", "buy", "entry"]):
                        kind = "entry"
                    elif any(x in lower_code for x in ["卖出", "sell", "exit"]):
                        kind = "exit"
                    elif any(x in lower_code for x in ["不买", "avoid", "风险", "risk", "flags", "止损"]):
                        kind = "risk_management"

                triples = _parse_rule_block(code_content)
                if triples:
                    per_kind_counter.setdefault(kind, 0)
                    positions = [(lineno - len(current_block_lines) + i, m[1].strip())
                                 for i, raw in enumerate(current_block_lines)
                                 if (m := RE_IF.match(raw.strip()))]
                    if len(positions) != len(triples) or not note:
                        raise ValueError(f"Check rule blocks and reading context in {path.name} at L{lineno}")
                    for (when, then, because), (pos, first) in zip(triples, positions):
                        if not when.startswith(first):
                            raise ValueError(f"Ambiguous rule at {path.name}:{pos}")
                        per_kind_counter[kind] += 1
                        rid = _stable_rule_id(investor_id, kind, per_kind_counter[kind])
                        extracted.append(
                            _make_rule(
                                rule_id=rid,
                                investor_id=investor_id,
                                kind=kind,
                                when=when,
                                then=then,
                                because=because,
                                source_file=path.relative_to(repo_root()).as_posix(),
                            )
                        )
                        level = "editorial"
                        if rid == "ed_thorp:other:001" and "2p − 1" in then:
                            level = "formula_example"
                        elif re.search(r"\d", when + then):
                            level = "numeric_hypothesis"
                        elif investor_id in ("donald_trump", "nancy_pelosi"):
                            level = "public_context"
                        extracted[-1].update(
                            source_line=pos, evidence_level=level,
                            reading_url=note[1],
                            challenge=note[2].split("下文条件")[0].strip(),
                        )
            continue
            
        if in_code_block:
            current_block_lines.append(line)

    return extracted


def extract_all():
    root = repo_root()
    out = []
    seen_ids = set()
    checks = json.loads(read_text(root / "config" / "rule_challenges.json"))

    for md in sorted((root / "investors").glob("*.md")):
        rules = extract_from_investor_md(md)
        for r in rules:
            rid = r.get("rule_id")
            if rid in seen_ids:
                # If we have duplicate IDs, it means the extraction or stability logic failed
                print(f"[rules] duplicate rule_id: {rid} in {md}", file=sys.stderr)
                # We'll just append a suffix for now to avoid crashing, but this shouldn't happen
                count = 1
                new_rid = f"{rid}_{count}"
                while new_rid in seen_ids:
                    count += 1
                    new_rid = f"{rid}_{count}"
                rid = new_rid
                r["rule_id"] = rid
                
            # Match the condition as well as the ID. Editorial edits can move rule numbers.
            check = checks.get(rid)
            if check and check["when"] == r["when"]:
                r["challenge"] = check["challenge"]
                r["challenge_scope"] = "rule"
            else:
                r["challenge_scope"] = "profile"
            seen_ids.add(rid)
            out.append(r)

    return out


if __name__ == "__main__":
    rules = extract_all()
    print("[rules] extracted: {}".format(len(rules)))
