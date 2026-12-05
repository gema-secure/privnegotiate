"""三态属性推导评估：量化"规则推断能替代多少人工确认"。

用法（在 backend/ 目录）：
    python -m scripts.tristate_derivation_eval \
        --dataset ../datasets/allergen_tristate \
        --output ../experiments/tristate-derivation.json

推导链路：菜品 → 配料清单 → 配料过敏原三态 → 合并为菜品三态。
合并规则：任一配料含 → 含；全部明确不含 → 不含；否则未知。

评估口径：以 dishes_allergen_tristate.csv 的人工整理结果为真值，
只统计"推导能给出确定结论"的格子，未知格不计入准确率分母。
本脚本不修改数据集，只读。
"""

from __future__ import annotations

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

ALLERGENS = (
    "gluten", "crustacean", "egg", "fish", "peanut", "soy", "milk",
    "tree_nut", "sesame", "mollusc", "celery", "mustard", "sulphite", "lupin",
)


def load_csv(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def merge_states(states: list[str]) -> str:
    if not states:
        return "UNKNOWN"
    if "CONTAINS" in states:
        return "CONTAINS"
    if all(state == "NOT_CONTAINS" for state in states):
        return "NOT_CONTAINS"
    return "UNKNOWN"


def derive(dish: dict[str, str], ingredient_states: dict[str, dict[str, str]]) -> dict[str, str]:
    ids = [item for item in (dish.get("ingredient_ids") or "").split(";") if item]
    per_allergen: dict[str, list[str]] = defaultdict(list)
    for ingredient_id in ids:
        states = ingredient_states.get(ingredient_id)
        if states is None:
            continue
        for allergen in ALLERGENS:
            per_allergen[allergen].append(states[allergen])
    return {allergen: merge_states(per_allergen.get(allergen, [])) for allergen in ALLERGENS}


def main() -> None:
    parser = argparse.ArgumentParser(description="三态属性推导评估")
    parser.add_argument("--dataset", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    dishes = load_csv(args.dataset / "data" / "dishes.csv")
    ingredient_rows = load_csv(args.dataset / "output" / "ingredients_allergen_tristate.csv")
    truth_rows = load_csv(args.dataset / "output" / "dishes_allergen_tristate.csv")

    ingredient_states = {row["ingredient_id"]: row for row in ingredient_rows}
    truth = {row["dish_id"]: row for row in truth_rows}

    totals = Counter()
    per_allergen = {allergen: Counter() for allergen in ALLERGENS}
    conflict_examples: list[dict[str, str]] = []
    covered_unknown = 0

    for dish in dishes:
        dish_id = dish["dish_id"]
        reference = truth.get(dish_id)
        if reference is None:
            continue
        derived = derive(dish, ingredient_states)
        for allergen in ALLERGENS:
            predicted = derived[allergen]
            actual = reference[allergen]
            totals["cells"] += 1
            per_allergen[allergen]["cells"] += 1
            if predicted == "UNKNOWN":
                totals["undetermined"] += 1
                per_allergen[allergen]["undetermined"] += 1
                if actual == "UNKNOWN":
                    totals["undetermined_and_unknown"] += 1
                continue
            totals["determined"] += 1
            per_allergen[allergen]["determined"] += 1
            if actual == "UNKNOWN":
                covered_unknown += 1
            if predicted == actual:
                totals["correct"] += 1
                per_allergen[allergen]["correct"] += 1
            else:
                totals["wrong"] += 1
                per_allergen[allergen]["wrong"] += 1
                if len(conflict_examples) < 12:
                    conflict_examples.append(
                        {
                            "dish_id": dish_id,
                            "dish": dish["name"],
                            "allergen": allergen,
                            "derived": predicted,
                            "actual": actual,
                            "ingredients": dish.get("ingredient_ids", ""),
                            "note": reference.get("note", ""),
                        }
                    )

    determined = totals["determined"]
    accuracy = totals["correct"] / determined if determined else 0.0
    coverage = determined / totals["cells"] if totals["cells"] else 0.0

    payload: dict[str, Any] = {
        "dataset": str(args.dataset),
        "dishes": len(dishes),
        "allergens": len(ALLERGENS),
        "cells": totals["cells"],
        "determined": determined,
        "undetermined": totals["undetermined"],
        "correct": totals["correct"],
        "wrong": totals["wrong"],
        "accuracy_on_determined": round(accuracy, 6),
        "coverage": round(coverage, 6),
        "unknown_covered_by_rules": covered_unknown,
        "undetermined_and_truth_unknown": totals["undetermined_and_unknown"],
        "by_allergen": {
            allergen: {
                "cells": counts["cells"],
                "determined": counts["determined"],
                "correct": counts["correct"],
                "wrong": counts["wrong"],
                "accuracy": round(counts["correct"] / counts["determined"], 4)
                if counts["determined"]
                else None,
                "coverage": round(counts["determined"] / counts["cells"], 4) if counts["cells"] else None,
            }
            for allergen, counts in per_allergen.items()
        },
        "conflict_examples": conflict_examples,
    }

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"cells={payload['cells']} determined={determined} ({coverage:.2%})")
    print(f"accuracy_on_determined={accuracy:.2%} wrong={totals['wrong']}")
    print(f"unknown_covered_by_rules={covered_unknown}")
    print(f"written: {args.output}")


if __name__ == "__main__":
    main()
