"""D8 三场景矩阵中的旅游/寝室补充用例；点菜复用现有 API 流程测试。"""

from __future__ import annotations

from app.models.business import Negotiation
from app.tests.test_preparation import (
    _create_dorm,
    _headers,
    _join,
    _rid,
    _save_requirements,
)


def _create_travel(client):
    response = client.post(
        "/negotiations",
        json={
            "title": "周末旅游",
            "initiator_name": "发起者",
            "scenario": "travel",
            "candidate_source": "elicited",
            "member_count": 3,
            "candidates": [],
            "budget_cents": 120000,
            "exact_count": 2,
            "round_limit": 3,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _travel_drafts(client, created):
    response = client.post(
        f"/negotiations/{created['negotiation_id']}/candidate-drafts",
        json={
            "drafts": [],
            "generate": True,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(created["member_token"]),
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_travel_empty_candidates_enter_preparing_and_join(api) -> None:
    client, _ = api
    created = _create_travel(client)
    assert created["status"] == "PREPARING"
    member = _join(client, created["negotiation_id"], created["invite_token"], "旅伴甲")
    public = client.get(
        f"/negotiations/{created['negotiation_id']}/public",
        headers=_headers(member),
    )
    assert public.status_code == 200
    assert public.json()["scenario_key"] == "travel"
    assert public.json()["candidates"] == []


def test_travel_template_generation_marks_degraded(api) -> None:
    client, _ = api
    created = _create_travel(client)
    body = _travel_drafts(client, created)
    assert len(body["drafts"]) == 4
    assert all(item["source"] == "template" for item in body["drafts"])
    assert all(item["degraded"] is True for item in body["drafts"])
    assert any(item["cost_status"] == "unknown" for item in body["drafts"])


def test_travel_publish_blocks_unknown_cost(api) -> None:
    client, _ = api
    created = _create_travel(client)
    body = _travel_drafts(client, created)
    published = client.post(
        f"/negotiations/{created['negotiation_id']}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(created["member_token"]),
    )
    assert published.status_code == 409
    assert published.json()["code"] == "FACT_UNCONFIRMED"


def test_travel_publish_known_drafts_creates_version(api) -> None:
    client, _ = api
    created = _create_travel(client)
    drafts = [
        {
            "name": f"已核实活动 {index}",
            "attributes": {"intensity": "low", "indoor": True, "location": "市区"},
            "cost_cents": 5000 + index * 1000,
            "cost_status": "known",
            "source": "manual",
            "shared": True,
        }
        for index in range(2)
    ]
    response = client.post(
        f"/negotiations/{created['negotiation_id']}/candidate-drafts",
        json={
            "drafts": drafts,
            "generate": False,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(created["member_token"]),
    )
    assert response.status_code == 201, response.text
    body = response.json()
    published = client.post(
        f"/negotiations/{created['negotiation_id']}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(created["member_token"]),
    )
    assert published.status_code == 200, published.text
    assert published.json()["candidate_version"] == 1
    assert published.json()["status"] == "COLLECTING_BOTTOMLINE"


def test_travel_preference_conflict_is_private(api) -> None:
    client, _ = api
    created = _create_travel(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member = _join(client, negotiation_id, created["invite_token"], "旅伴甲")
    first = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [
            {
                "issue_key": "max_budget_cents",
                "strength": "soft",
                "operator": "eq",
                "value": {"value": 80000},
                "share_scope": "private",
            }
        ],
        created["input_revision"],
    )
    assert first.status_code == 200, first.text
    second = _save_requirements(
        client,
        negotiation_id,
        member,
        [
            {
                "issue_key": "max_budget_cents",
                "strength": "soft",
                "operator": "eq",
                "value": {"value": 160000},
                "share_scope": "private",
            }
        ],
        first.json()["input_revision"],
    )
    assert second.status_code == 200, second.text
    conflicts = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator),
    )
    assert conflicts.status_code == 200
    assert any(row["type"] == "preference" for row in conflicts.json()["conflicts"])


def test_travel_feedback_adjust_moves_to_adjusting(api) -> None:
    client, factory = api
    created = _create_travel(client)
    negotiation_id = created["negotiation_id"]
    token = created["member_token"]
    with factory() as db:
        negotiation = db.get(Negotiation, negotiation_id)
        negotiation.status = "PRIVATE_CONFIRM"
        negotiation.round_no = 1
        negotiation.active_result_version = 1
        negotiation.decision_config_version = 1
        db.commit()
    state = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(token)
    )
    assert state.status_code == 200
    response = client.post(
        f"/negotiations/{negotiation_id}/me/proposal-feedback",
        json={
            "result_version": 1,
            "decision": "adjust",
            "reason": "想换一个更轻松的活动",
            "adjustment_request": {"intensity": "low"},
            "share_scope": "private",
            "request_id": _rid(),
            "expected_input_revision": state.json()["input_revision"],
        },
        headers=_headers(token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "recorded"
    after = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(token)
    )
    assert after.json()["status"] == "ADJUSTING"