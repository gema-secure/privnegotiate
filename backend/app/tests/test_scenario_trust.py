from __future__ import annotations

from sqlalchemy import select

from app.models.business import RoundResult
from app.tests.test_api_flow import _answer, _close, _me


TEAM_NAMES = [
    "破冰桌游",
    "团队密室",
    "剧本推理",
    "卡丁车体验",
    "飞盘活动",
    "羽毛球包场",
    "户外徒步",
    "露营体验",
    "手作工坊",
    "烘焙体验",
    "KTV包场",
    "观影包场",
    "团队聚餐",
]


def candidate_payload(*, tristate: bool = False) -> list[dict]:
    rows = []
    for index, name in enumerate(TEAM_NAMES, start=1):
        attributes = []
        if tristate:
            attributes = [
                {
                    "key": "无障碍",
                    "state": "absent" if index <= 2 else "unknown",
                    "source": "import",
                }
            ]
        rows.append(
            {
                "candidate_id": f"c{index:02d}",
                "name": name,
                "cost_cents": 0 if index == 1 else 500 + index * 100,
                "category": "活动" if index <= 8 else "服务",
                "confirmed_attributes": {},
                "attributes": attributes,
            }
        )
    return rows


def create_scenario(client, *, scenario_key: str, tristate: bool = False, exact_count: int = 3):
    return client.post(
        "/negotiations",
        json={
            "title": "部门团建",
            "initiator_name": "发起者",
            "scenario_key": scenario_key,
            "member_count": 3,
            "candidates": candidate_payload(tristate=tristate),
            "budget_cents": 100000,
            "exact_count": exact_count,
            "round_limit": 1,
        },
    )


def join_member(client, negotiation_id: int, invite_token: str, display_name: str):
    response = client.post(
        f"/negotiations/{negotiation_id}/members",
        json={"invite_token": invite_token, "display_name": display_name},
    )
    assert response.status_code == 201, response.text
    return {"Authorization": f"Bearer {response.json()['member_token']}"}


def confirm_constraints(client, negotiation_id: int, headers, constraints=None):
    response = client.post(
        f"/negotiations/{negotiation_id}/me/constraints",
        json={
            "constraints": constraints or [],
            "no_extra_bottomline": not constraints,
            "expected_preference_version": 1,
        },
        headers=headers,
    )
    assert response.status_code == 200, response.text


def answer_current(client, negotiation_id: int, headers):
    batch = _me(client, negotiation_id, headers)["question_batch"]
    assert batch is not None
    response = _answer(client, negotiation_id, headers, batch, acceptable=1)
    assert response.status_code == 200, response.text


def accept_current(client, negotiation_id: int, headers, result_version: int):
    state = _me(client, negotiation_id, headers)
    return client.post(
        f"/negotiations/{negotiation_id}/results/{result_version}/me/confirmation",
        json={
            "decision_config_version": state["decision_config_version"],
            "accept": True,
            "reason": None,
        },
        headers=headers,
    )


def test_team_building_complete_three_member_flow(api) -> None:
    client, _ = api
    created = create_scenario(client, scenario_key="team_building")
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["scenario_key"] == "team_building"
    assert body["scenario_version"] == 1
    negotiation_id = body["negotiation_id"]
    owner = {"Authorization": f"Bearer {body['member_token']}"}
    members = [
        owner,
        join_member(client, negotiation_id, body["invite_token"], "成员甲"),
        join_member(client, negotiation_id, body["invite_token"], "成员乙"),
    ]
    for headers in members:
        confirm_constraints(client, negotiation_id, headers)

    public = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
    assert public["scenario_key"] == "team_building"
    assert public["domain_config"] == {
        "selection_mode": "bundle_selection_v1",
        "candidate_kind": "activity",
        "menu_ocr": False,
    }
    assert public["candidates"][0]["cost_cents"] == 0
    assert public["status"] == "ASKING"

    for headers in members:
        answer_current(client, negotiation_id, headers)
    closed = _close(client, negotiation_id, owner, 1)
    assert closed.status_code == 200, closed.text
    assert closed.json()["negotiation_status"] == "BEST_EFFORT"
    result_version = closed.json()["result_version"]
    result = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()["recommendation"]
    assert result["stopping_reason"] == "ROUND_LIMIT"
    assert result["optimality_scope"] == "estimated_preferences"
    assert result["requires_attribute_confirmation"] is False

    for headers in members:
        accepted = accept_current(client, negotiation_id, headers, result_version)
        assert accepted.status_code == 200, accepted.text
    final = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
    assert final["status"] == "FINALIZED"
    assert final["scenario_key"] == "team_building"


def test_unknown_selected_attributes_block_accept_and_correction_recomputes(api) -> None:
    client, factory = api
    created = create_scenario(client, scenario_key="team_building", tristate=True)
    assert created.status_code == 201, created.text
    body = created.json()
    negotiation_id = body["negotiation_id"]
    owner = {"Authorization": f"Bearer {body['member_token']}"}
    member = join_member(client, negotiation_id, body["invite_token"], "成员甲")
    confirm_constraints(
        client,
        negotiation_id,
        owner,
        [{"kind": "require_count", "attributes": {"无障碍": False}, "min_count": 3}],
    )
    confirm_constraints(client, negotiation_id, member)
    answer_current(client, negotiation_id, owner)
    answer_current(client, negotiation_id, member)
    closed = _close(client, negotiation_id, owner, 1)
    assert closed.status_code == 200, closed.text
    first_version = closed.json()["result_version"]

    with factory() as db:
        legacy = db.scalars(
            select(RoundResult).where(
                RoundResult.negotiation_id == negotiation_id,
                RoundResult.result_version == first_version,
            )
        ).one()
        legacy.diagnostics = {}
        db.commit()

    public = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
    recommendation = public["recommendation"]
    assert recommendation["requires_attribute_confirmation"] is True
    assert recommendation["explanation_code"] == "ATTRIBUTE_CONFIRMATION_REQUIRED"
    assert recommendation["unconfirmed_candidate_ids"]

    blocked = accept_current(client, negotiation_id, owner, first_version)
    assert blocked.status_code == 409, blocked.text
    assert blocked.json()["code"] == "ATTRIBUTE_CONFIRMATION_REQUIRED"

    for _ in range(13):
        public = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
        current = public["recommendation"]
        pending_ids = current["unconfirmed_candidate_ids"]
        if not pending_ids:
            break
        corrected = client.post(
            f"/negotiations/{negotiation_id}/candidates/{pending_ids[0]}/attributes",
            json={
                "attributes": [{"key": "无障碍", "state": "absent"}],
                "reason": "场地已核实",
            },
            headers=owner,
        )
        assert corrected.status_code == 200, corrected.text
        assert corrected.json()["recommendation"] is not None
        assert corrected.json()["recommendation"]["result_version"] > first_version
    else:
        raise AssertionError("未知属性未在有限修正内消除")

    resolved = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
    current_version = resolved["recommendation"]["result_version"]
    assert current_version > first_version
    assert resolved["recommendation"]["requires_attribute_confirmation"] is False
    for headers in (owner, member):
        accepted = accept_current(client, negotiation_id, headers, current_version)
        assert accepted.status_code == 200, accepted.text
    final = client.get(f"/negotiations/{negotiation_id}/public", headers=owner).json()
    assert final["status"] == "FINALIZED"


def test_unknown_scenario_is_rejected(api) -> None:
    client, _ = api
    response = create_scenario(client, scenario_key="arbitrary_plugin")
    assert response.status_code == 422