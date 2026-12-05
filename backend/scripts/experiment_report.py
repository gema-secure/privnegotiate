"""把分层仿真结果汇总成可进材料的失效边界报告。

用法（在 backend/ 目录）：
    python -m scripts.experiment_report \
        --tier-a ../experiments/tier-a-core-1000seeds.json \
        --tier-b ../experiments/tier-b-300seeds.json \
        --output ../experiments/failure-boundary.md

只读实验 JSON，不重跑实验，不改任何配置。缺失的文件会跳过并在报告里标注。
"""

from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path
from typing import Any

BASELINE_STRATEGY = "heuristic"
BASELINE_POLICY = "honest"


def load(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def pick(
    payload: dict[str, Any] | None,
    *,
    strategy: str = BASELINE_STRATEGY,
    policy: str = BASELINE_POLICY,
) -> list[dict[str, Any]]:
    if not payload:
        return []
    return [
        row
        for row in payload.get("results", [])
        if row.get("strategy") == strategy
        and row.get("policy") == policy
        and (row.get("ablation") or "none") == "none"
    ]


def _fmt(value: Any, digits: int = 4) -> str:
    if value is None:
        return "—"
    if isinstance(value, float):
        return f"{value:.{digits}f}"
    return str(value)


def coverage_table(payload: dict[str, Any] | None) -> list[str]:
    if not payload:
        return ["_结果文件缺失，本节待回填。_"]
    meta = payload.get("meta", {})
    seeds = meta.get("seeds") or []
    lines = [
        f"- 场景数：{len(meta.get('scenarios', []))}",
        f"- 种子区间：{seeds[0]}–{seeds[-1]}，共 {len(seeds)} 个" if seeds else "- 种子：未记录",
        f"- 策略：{', '.join(meta.get('strategies', []))}",
        f"- 作答策略：{', '.join(meta.get('policies', []))}",
        f"- 求解墙钟上限：{meta.get('solver_time_seconds')} 秒",
        f"- 每成员提问预算：{meta.get('question_budget_rule')}",
    ]
    return lines


def scenario_table(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["_无数据。_"]
    header = (
        "| 场景 | runs | 平均遗憾 | 未达标率 | 最差效用 | 硬约束违反率 "
        "| 非最优率 | Brier | 技能分 |"
    )
    sep = "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |"
    body = []
    for row in sorted(rows, key=lambda item: item["scenario"]):
        body.append(
            "| {scenario} | {runs} | {regret} | {unmet} | {worst} | {viol} | {nonopt} | {brier} | {skill} |".format(
                scenario=row["scenario"],
                runs=row.get("runs", "—"),
                regret=_fmt(row.get("mean_regret")),
                unmet=_fmt(row.get("unmet_rate"), 2),
                worst=_fmt(row.get("mean_worst_utility"), 3),
                viol=_fmt(row.get("violation_rate"), 2),
                nonopt=_fmt(row.get("non_optimal_rate"), 3),
                brier=_fmt(row.get("brier_score"), 3),
                skill=_fmt(row.get("brier_skill_score"), 3),
            )
        )
    return [header, sep, *body]


def failure_findings(rows: list[dict[str, Any]]) -> list[str]:
    """从指标里直接推出失效结论，不做超出数据的解读。"""
    findings: list[str] = []
    for row in rows:
        scenario = row["scenario"]
        unmet = row.get("unmet_rate")
        worst = row.get("mean_worst_utility")
        viol = row.get("violation_rate")
        nonopt = row.get("non_optimal_rate")
        skill = row.get("brier_skill_score")
        if viol is not None and viol >= 0.99:
            findings.append(
                f"- `{scenario}`：硬约束违反率 {viol:.2f}，说明该条件下实例本身不可行，"
                "系统应返回无解而不是推荐组合。"
            )
        elif unmet is not None and unmet >= 0.30:
            findings.append(
                f"- `{scenario}`：未达标率 {unmet:.2%}，最差成员平均效用 {_fmt(worst, 3)}，"
                "属于可行但公平目标难以覆盖的区间。"
            )
        if nonopt is not None and nonopt > 0:
            findings.append(
                f"- `{scenario}`：求解器非最优率 {nonopt:.2%}，需检查墙钟上限是否过紧。"
            )
        if skill is not None and skill < -0.10:
            findings.append(
                f"- `{scenario}`：Brier 技能分 {skill:.3f}，偏好预测显著弱于常数基线，"
                "该场景不得使用预测结果做排除。"
            )
    if not findings:
        findings.append("- 当前数据未触发预设的失效阈值。")
    return findings


def best_policy_table(rows: list[dict[str, Any]]) -> list[str]:
    if not rows:
        return ["_无数据。_"]
    ranked = sorted(rows, key=lambda item: item.get("mean_regret", 9.9))
    header = "| 排名 | 场景 | 平均遗憾 | 未达标率 |"
    sep = "| ---: | --- | ---: | ---: |"
    body = [
        f"| {index} | {row['scenario']} | {_fmt(row.get('mean_regret'))} | {_fmt(row.get('unmet_rate'), 2)} |"
        for index, row in enumerate(ranked[:5], start=1)
    ]
    return [header, sep, *body]


def main() -> None:
    parser = argparse.ArgumentParser(description="生成失效边界报告")
    parser.add_argument("--tier-a", type=Path, required=True)
    parser.add_argument("--tier-b", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    tier_a = load(args.tier_a)
    tier_b = load(args.tier_b) if args.tier_b else None
    rows_a = pick(tier_a)
    rows_b = pick(tier_b)
    rows = rows_a + rows_b

    lines: list[str] = [
        f"# 仿真覆盖矩阵与失效边界报告（{date.today().isoformat()}）",
        "",
        "> 本报告由 `scripts/experiment_report.py` 从实验 JSON 自动生成，未手工修改任何数字。",
        "",
        "## 1. 覆盖范围",
        "",
        "### Tier A（核心场景，1000 seeds/格）",
        *coverage_table(tier_a),
        "",
        "### Tier B（扩展与对抗场景，300 seeds/格）",
        *coverage_table(tier_b),
        "",
        "## 2. 主结果（heuristic × honest）",
        "",
        *scenario_table(rows),
        "",
        "## 3. 失效发现",
        "",
        *failure_findings(rows),
        "",
        "## 4. 表现最好的五个场景",
        "",
        *best_policy_table(rows),
        "",
        "## 5. 材料引用口径",
        "",
        "- 硬约束违反率与未达标率必须成对出现，不得只报前者。",
        "- Brier 技能分为负时必须写明，不得省略。",
        "- 对抗场景的数字只用于说明失效边界，不得用于宣称产品能力。",
        "- 报告引用的每个数字都应能在实验 JSON 里按场景名检索到。",
    ]

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"written: {args.output}")
    print(f"rows: tier_a={len(rows_a)} tier_b={len(rows_b)}")


if __name__ == "__main__":
    main()
