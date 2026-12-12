import sys
from pathlib import Path
from typing import Any, Dict, List

from _utils import dump_json, load_yaml, read_text, repo_root, write_text
from extract_decision_rules import extract_all


def _render_investor_table(idx):
    investors = idx.get("investors") or []
    rows = []
    for it in investors:
        if not isinstance(it, dict):
            continue
        inv_id = it.get("id", "")
        cn = it.get("chinese_name", "")
        en = it.get("full_name", "")
        fund = it.get("fund", "")
        style = it.get("style", [])
        best_for = it.get("best_for", [])
        related_doc = it.get("related_doc", "")
        style_s = ", ".join(style) if isinstance(style, list) else str(style)
        best_s = ", ".join(best_for) if isinstance(best_for, list) else str(best_for)
        link = f"../investors/{related_doc}" if related_doc else ""
        if link:
            name_cell = "[{}]({})".format(en, link)
        else:
            name_cell = en
        rows.append((inv_id, cn, name_cell, fund, style_s, best_s))

    header = (
        "# 投资人索引（自动生成）\n\n"
        "> 本文件由 `scripts/generate_artifacts.py` 从 `config/investor_index.yaml` 生成，请勿手工编辑。\n\n"
        "| id | 中文名 | 投资人 | 基金/机构 | 风格标签 | best_for |\n"
        "|---|---|---|---|---|---|\n"
    )
    body = "\n".join([f"| `{a}` | {b} | {c} | {d} | {e} | {f} |" for a, b, c, d, e, f in rows])
    return header + body + "\n"


def _audit(rules):
    labels = {"formula_example": "有条件公式", "numeric_hypothesis": "含数字，待核",
              "editorial": "编辑转述", "public_context": "公开行为观察"}
    lines = ["# 逐条核查手册", "",
             f"共 {len(rules)} 条。点编号回到原始条件行，点延伸阅读核查背景。含数字的待核项逐条附反例或检查办法，其余规则共用人物阅读提示。背景材料不能证明某个交易动作或阈值。", "",
             "数字标记只筛选条件和动作中的阿拉伯数字，包括年份与序号。该标记不等于已证伪。无数字的规则也可能缺少实证。类型来自原有分组，用于兼容旧编号。", "",
             "[使用示范](research-cases.md) · [完整机器可读索引](../config/decision_rules.generated.json)", ""]
    previous = None
    for i, r in enumerate(rules):
        if previous != r["investor_id"]:
            previous = r["investor_id"]
            lines += [f"## [{previous}](../{r['source_file']})", "",
                      f"[人物背景与延伸阅读]({r['reading_url']})", ""]
        link = "https://github.com/sou350121/investment-masters-handbook/blob/main/"
        link += f"{r['source_file']}?plain=1#L{r['source_line']}"
        cond = r["when"].replace("<", "&lt;").replace(">", "&gt;")
        lines.append(f"- [{r['rule_id']}]({link}) · {labels[r['evidence_level']]} · {cond}")
        if r["challenge_scope"] == "rule":
            lines.append(f"  - **反查**　{r['challenge']}")
        if r is rules[-1] or r["investor_id"] != rules[i+1]["investor_id"]:
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    root = repo_root()
    idx_path = root / "config" / "investor_index.yaml"
    idx = load_yaml(idx_path) or {}

    # 1) generate investor table
    table_md = _render_investor_table(idx)
    write_text(root / "docs" / "INVESTORS.generated.md", table_md)

    # 2) extract machine-readable decision rules
    rules = extract_all()
    dump_json(root / "config" / "decision_rules.generated.json", {"version": "1.0", "rules": rules})

    write_text(root / "docs" / "rule-audit.md", _audit(rules))
    # A standalone installation must not depend on a checkout or credentials.
    bundle = root / "tools" / "investment-expert" / "references"
    write_text(bundle / "query_text.py", read_text(root / "tools" / "query_text.py"))
    import json
    write_text(bundle / "rules.json", json.dumps({"rules": rules}, ensure_ascii=False,
                                                separators=(",", ":"), sort_keys=True) + "\n")
    print("[generate] ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
