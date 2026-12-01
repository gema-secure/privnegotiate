from __future__ import annotations

from dataclasses import dataclass
from typing import Mapping


@dataclass(frozen=True, slots=True)
class ScenarioPack:
    key: str
    version: int
    domain_config: Mapping[str, str | bool]


SCENARIO_PACKS = {
    "dining": ScenarioPack(
        key="dining",
        version=1,
        domain_config={
            "selection_mode": "bundle_selection_v1",
            "candidate_kind": "dish",
            "menu_ocr": True,
        },
    ),
    "dorm": ScenarioPack(
        key="dorm",
        version=1,
        domain_config={
            "selection_mode": "single_protocol_v1",
            "candidate_kind": "dorm_protocol",
            "menu_ocr": False,
            "cost_disabled": True,
            "time_mode": "minutes_from_previous_18",
        },
    ),
    "travel": ScenarioPack(
        key="travel",
        version=1,
        domain_config={
            "selection_mode": "bundle_selection_v1",
            "candidate_kind": "activity",
            "menu_ocr": False,
            "budget_required": True,
            "fact_verification": True,
        },
    ),
    "outing": ScenarioPack(
        key="outing",
        version=1,
        domain_config={
            "selection_mode": "bundle_selection_v1",
            "candidate_kind": "outing_item",
            "menu_ocr": False,
        },
    ),
    "team_building": ScenarioPack(
        key="team_building",
        version=1,
        domain_config={
            "selection_mode": "bundle_selection_v1",
            "candidate_kind": "activity",
            "menu_ocr": False,
        },
    ),
    "generic": ScenarioPack(
        key="generic",
        version=1,
        domain_config={
            "selection_mode": "bundle_selection_v1",
            "candidate_kind": "item",
            "menu_ocr": False,
        },
    ),
}


def scenario_pack(key: str) -> ScenarioPack:
    return SCENARIO_PACKS[key]