from __future__ import annotations

import json
import uuid

from app.llm.maas_client import get_text_llm_client
from app.main import app
from app.models.business import Negotiation


def _rid() -> str:
    return f"req-{uuid.uuid4().hex[:12]}"


class FakeTextClient:
    enabled = True
    model = "fake-text-model"

    def __init__(self, output: str) -> None:
        self.output = output
        self.calls: list[tuple[str, str]] = []

    def chat(self, system: str, user: str, *, max_tokens: int = 512) -> str:
        self.calls.append((system, user))
        return self.output


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _create_dorm(client):
    response = client.post(
        "/negotiations",
        json={
            "title": "寝室约定",
            "initiator_name": "发起者",
            "scenario": "dorm",
            "candidate_source": "elicited",
            "member_count": 3,
            "candidates": [],
            "budget_cents": 0,
            "exact_count": 1,
            "round_limit": 3,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _join(client, negotiation_id: int, invite_token: str, name: str) -> str:
    response = client.post(
        f"/negotiations/{negotiation_id}/members",
        json={"invite_token": invite_token, "display_name": name},
    )
    assert response.status_code == 201, response.text
    return response.json()["member_token"]


def _save_requirements(client, negotiation_id: int, token: str, requirements: list[dict], revision: int):
    return client.post(
        f"/negotiations/{negotiation_id}/me/requirements",
        json={
            "requirements": requirements,
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(token),
    )


def test_dorm_can_start_empty_and_join_in_preparing(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    assert created["status"] == "PREPARING"
    assert created["candidate_version"] == 0
    initiator = _headers(created["member_token"])

    public = client.get(
        f"/negotiations/{created['negotiation_id']}/public", headers=initiator
    )
    assert public.status_code == 200
    assert public.json()["status"] == "PREPARING"
    assert public.json()["candidates"] == []
    assert public.json()["scenario_key"] == "dorm"

    me = client.get(
        f"/negotiations/{created['negotiation_id']}/me", headers=initiator
    )
    assert me.status_code == 200, me.text
    assert me.json()["status"] == "PREPARING"
    assert me.json()["input_revision"] == created["input_revision"]

    _join(client, created["negotiation_id"], created["invite_token"], "室友甲")
    _join(client, created["negotiation_id"], created["invite_token"], "室友乙")


def test_requirements_parse_and_save_are_versioned(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    token = created["member_token"]

    parsed = client.post(
        f"/negotiations/{created['negotiation_id']}/me/requirements/parse",
        json={"text": "我晚上不能熬夜，希望安静"},
        headers=_headers(token),
    )
    assert parsed.status_code == 200, parsed.text
    body = parsed.json()
    assert body["needs_clarification"] is True
    assert body["questions"]
    assert body["draft_requirements"]
    assert body["source"] == "template"
    assert body["degraded"] is True
    assert body["requires_confirmation"] is True

    saved = _save_requirements(
        client,
        created["negotiation_id"],
        token,
        [
            {
                "issue_key": "quiet_after",
                "scope": "personal",
                "strength": "hard",
                "operator": "lte",
                "value": {"value": 300},
                "share_scope": "shared",
                "source": "manual",
            }
        ],
        created["input_revision"],
    )
    assert saved.status_code == 200, saved.text
    assert saved.json()["requirements_version"] == 2
    assert saved.json()["input_revision"] == 2
    assert saved.json()["requirements"][0]["issue_key"] == "quiet_after"

    stale = _save_requirements(
        client,
        created["negotiation_id"],
        token,
        [],
        created["input_revision"],
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "STALE_INPUT"


def test_requirements_parse_uses_llm_and_requires_confirmation(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    output = json.dumps(
        {
            "needs_clarification": True,
            "questions": [
                {
                    "issue_key": "quiet_after",
                    "question": "您希望几点后保持安静？",
                    "options": ["22:30", "23:00", "23:30"],
                }
            ],
            "requirements": [
                {
                    "issue_key": "quiet_after",
                    "scope": "personal",
                    "strength": "hard",
                    "operator": "lte",
                    "value": {"value": 300},
                    "share_scope": "private",
                }
            ],
        }
    )
    fake = FakeTextClient(output)
    app.dependency_overrides[get_text_llm_client] = lambda: fake
    try:
        response = client.post(
            f"/negotiations/{created['negotiation_id']}/me/requirements/parse",
            json={"text": "希望 23 点后安静"},
            headers=_headers(created["member_token"]),
        )
    finally:
        app.dependency_overrides.pop(get_text_llm_client, None)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "llm"
    assert body["degraded"] is False
    assert body["model"] == "fake-text-model"
    assert body["requires_confirmation"] is True
    assert body["draft_requirements"][0]["issue_key"] == "quiet_after"
    assert len(fake.calls) == 1


def test_requirements_parse_preserves_zero_value(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    output = json.dumps(
        {
            "needs_clarification": False,
            "questions": [],
            "requirements": [
                {
                    "issue_key": "quiet_after",
                    "scope": "personal",
                    "strength": "hard",
                    "operator": "eq",
                    "value": 0,
                    "share_scope": "private",
                }
            ],
        }
    )
    fake = FakeTextClient(output)
    app.dependency_overrides[get_text_llm_client] = lambda: fake
    try:
        response = client.post(
            f"/negotiations/{created['negotiation_id']}/me/requirements/parse",
            json={"text": "安静时间必须是 0"},
            headers=_headers(created["member_token"]),
        )
    finally:
        app.dependency_overrides.pop(get_text_llm_client, None)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["source"] == "llm"
    assert body["draft_requirements"][0]["value"] == {"value": 0}


def test_requirement_write_is_idempotent_by_request_id(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    request_id = _rid()
    payload = {
        "requirements": [
            {
                "issue_key": "quiet_after",
                "strength": "hard",
                "operator": "lte",
                "value": {"value": 300},
                "share_scope": "private",
            }
        ],
        "request_id": request_id,
        "expected_input_revision": created["input_revision"],
    }
    first = client.post(
        f"/negotiations/{created['negotiation_id']}/me/requirements",
        json=payload,
        headers=_headers(created["member_token"]),
    )
    assert first.status_code == 200, first.text
    assert first.json()["requirements_version"] == 2

    replay = client.post(
        f"/negotiations/{created['negotiation_id']}/me/requirements",
        json=payload,
        headers=_headers(created["member_token"]),
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["requirements_version"] == 2
    assert replay.json()["input_revision"] == first.json()["input_revision"]


def test_candidate_draft_edit_share_and_permissions(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member = _join(client, negotiation_id, created["invite_token"], "室友甲")

    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [
                {
                    "name": "手写协议",
                    "attributes": {"quiet_after": 300},
                    "cost_status": "unknown",
                    "cost_cents": None,
                    "shared": False,
                }
            ],
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert drafts.status_code == 201, drafts.text
    draft = drafts.json()["drafts"][0]
    revision = drafts.json()["input_revision"]

    denied = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{draft['draft_id']}",
        json={
            "name": "越权修改",
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(member),
    )
    assert denied.status_code == 403
    assert denied.json()["code"] == "DRAFT_NOT_MINE"

    edit_request_id = _rid()
    edited = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{draft['draft_id']}",
        json={
            "name": "协议 A：23:00 后安静",
            "attributes": {"quiet_after": 300, "headphones_required_after": 300},
            "cost_status": "free",
            "cost_cents": 0,
            "shared": True,
            "request_id": edit_request_id,
            "expected_input_revision": revision,
        },
        headers=_headers(initiator),
    )
    assert edited.status_code == 200, edited.text
    edited_body = edited.json()
    assert edited_body["name"] == "协议 A：23:00 后安静"
    assert edited_body["shared"] is True
    assert edited_body["cost_status"] == "free"
    assert edited_body["attributes"]["headphones_required_after"] == 300

    revision_before_replay = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    ).json()["input_revision"]
    replay = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{draft['draft_id']}",
        json={
            "name": "协议 A：23:00 后安静",
            "attributes": {"quiet_after": 300, "headphones_required_after": 300},
            "cost_status": "free",
            "cost_cents": 0,
            "shared": True,
            "request_id": edit_request_id,
            "expected_input_revision": revision,
        },
        headers=_headers(initiator),
    )
    assert replay.status_code == 200, replay.text
    assert replay.json()["name"] == edited_body["name"]
    revision_after_replay = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    ).json()["input_revision"]
    assert revision_after_replay == revision_before_replay

    visible = client.get(
        f"/negotiations/{negotiation_id}/candidate-drafts", headers=_headers(member)
    )
    assert visible.status_code == 200
    assert any(item["draft_id"] == draft["draft_id"] for item in visible.json()["drafts"])

    stale = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{draft['draft_id']}",
        json={
            "name": "过期修改",
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(initiator),
    )
    assert stale.status_code == 409
    assert stale.json()["code"] == "STALE_INPUT"


def test_candidate_draft_cost_only_update_marks_known(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    token = created["member_token"]
    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [
                {
                    "name": "待核实活动",
                    "attributes": {"intensity": "low"},
                    "cost_status": "unknown",
                    "cost_cents": None,
                    "shared": True,
                }
            ],
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(token),
    )
    assert drafts.status_code == 201, drafts.text
    draft = drafts.json()["drafts"][0]
    patched = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{draft['draft_id']}",
        json={
            "cost_cents": 9000,
            "request_id": _rid(),
            "expected_input_revision": drafts.json()["input_revision"],
        },
        headers=_headers(token),
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["cost_cents"] == 9000
    assert patched.json()["cost_status"] == "known"


def test_published_draft_cannot_be_edited(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    token = created["member_token"]
    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [],
            "generate": True,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(token),
    )
    assert drafts.status_code == 201, drafts.text
    body = drafts.json()
    published = client.post(
        f"/negotiations/{negotiation_id}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(token),
    )
    assert published.status_code == 200, published.text
    denied = client.patch(
        f"/negotiations/{negotiation_id}/candidate-drafts/{body['drafts'][0]['draft_id']}",
        json={
            "name": "发布后修改",
            "request_id": _rid(),
            "expected_input_revision": published.json()["input_revision"],
        },
        headers=_headers(token),
    )
    assert denied.status_code == 409
    assert denied.json()["code"] == "DRAFT_NOT_EDITABLE"


def test_generated_drafts_are_shared_by_initiator_and_publish(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    token = created["member_token"]

    drafts = client.post(
        f"/negotiations/{created['negotiation_id']}/candidate-drafts",
        json={
            "drafts": [],
            "generate": True,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": created["input_revision"],
        },
        headers=_headers(token),
    )
    assert drafts.status_code == 201, drafts.text
    body = drafts.json()
    assert len(body["drafts"]) == 3
    assert all(item["shared"] is True for item in body["drafts"])
    assert all(item["source"] == "template" for item in body["drafts"])
    assert all(item["requires_confirmation"] is True for item in body["drafts"])
    assert all(item["degraded"] is True for item in body["drafts"])
    assert all(item["degraded_reason"] == "template_fallback" for item in body["drafts"])
    assert all(item["cost_cents"] == 0 for item in body["drafts"])

    published = client.post(
        f"/negotiations/{created['negotiation_id']}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(token),
    )
    assert published.status_code == 200, published.text
    result = published.json()
    assert result["candidate_version"] == 1
    assert result["status"] == "COLLECTING_BOTTOMLINE"
    assert len(result["published_candidate_ids"]) == 3

    public = client.get(
        f"/negotiations/{created['negotiation_id']}/public",
        headers=_headers(token),
    )
    assert public.status_code == 200
    assert len(public.json()["candidates"]) == 3


def test_candidate_generation_uses_llm_when_enabled(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    output = json.dumps(
        {
            "candidates": [
                {
                    "name": "协议 D：23:15 后安静",
                    "attributes": {"quiet_after": 315},
                    "cost_cents": 0,
                    "cost_status": "free",
                    "source_note": "模型生成，需核实",
                }
            ]
        }
    )
    fake = FakeTextClient(output)
    app.dependency_overrides[get_text_llm_client] = lambda: fake
    try:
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
    finally:
        app.dependency_overrides.pop(get_text_llm_client, None)
    assert response.status_code == 201, response.text
    body = response.json()
    assert len(body["drafts"]) == 1
    assert body["drafts"][0]["source"] == "ai"
    assert body["drafts"][0]["name"] == "协议 D：23:15 后安静"
    assert len(fake.calls) == 1


def test_requirements_are_member_scoped_and_revoked_token_cannot_write(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member_token = _join(client, negotiation_id, created["invite_token"], "室友甲")

    saved = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [
            {
                "issue_key": "quiet_after",
                "strength": "hard",
                "operator": "lte",
                "value": {"value": 300},
                "share_scope": "private",
            }
        ],
        created["input_revision"],
    )
    assert saved.status_code == 200, saved.text

    other_view = client.get(
        f"/negotiations/{negotiation_id}/me/requirements",
        headers=_headers(member_token),
    )
    assert other_view.status_code == 200
    assert other_view.json()["requirements"] == []

    revoked = client.post(
        f"/negotiations/{negotiation_id}/me/revoke-token",
        headers=_headers(member_token),
    )
    assert revoked.status_code == 204
    denied = _save_requirements(
        client,
        negotiation_id,
        member_token,
        [],
        saved.json()["input_revision"],
    )
    assert denied.status_code == 401


def test_published_protocols_respect_requirement_projection(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member_one = _join(client, negotiation_id, created["invite_token"], "室友甲")
    member_two = _join(client, negotiation_id, created["invite_token"], "室友乙")

    first = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [
            {
                "issue_key": "quiet_after",
                "strength": "hard",
                "operator": "lte",
                "value": {"value": 270},
                "share_scope": "shared",
            }
        ],
        created["input_revision"],
    )
    assert first.status_code == 200, first.text
    second = _save_requirements(
        client, negotiation_id, member_one, [], first.json()["input_revision"]
    )
    assert second.status_code == 200, second.text
    third = _save_requirements(
        client, negotiation_id, member_two, [], second.json()["input_revision"]
    )
    assert third.status_code == 200, third.text

    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [],
            "generate": True,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": third.json()["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert drafts.status_code == 201, drafts.text
    body = drafts.json()
    published = client.post(
        f"/negotiations/{negotiation_id}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "ASKING"

    state = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    )
    assert state.status_code == 200, state.text
    batch = state.json()["question_batch"]
    assert batch is not None
    names = [item["name"] for item in batch["items"]]
    assert any("协议 C" in name for name in names)
    assert all("协议 A" not in name and "协议 B" not in name for name in names)


def test_requirement_projection_supports_between_in_not_in(api) -> None:
    client, _ = api
    created = client.post(
        "/negotiations",
        json={
            "title": "投影验收",
            "initiator_name": "发起者",
            "scenario": "travel",
            "candidate_source": "elicited",
            "member_count": 3,
            "candidates": [],
            "budget_cents": 100000,
            "exact_count": 2,
            "round_limit": 3,
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    negotiation_id = body["negotiation_id"]
    initiator = body["member_token"]
    member_one = _join(client, negotiation_id, body["invite_token"], "旅伴甲")
    member_two = _join(client, negotiation_id, body["invite_token"], "旅伴乙")

    first = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [
            {
                "issue_key": "intensity",
                "strength": "hard",
                "operator": "in",
                "value": {"items": ["low", "medium"]},
                "share_scope": "private",
            },
            {
                "issue_key": "duration",
                "strength": "hard",
                "operator": "between",
                "value": {"min": 30, "max": 60},
                "share_scope": "private",
            },
            {
                "issue_key": "category",
                "strength": "hard",
                "operator": "not_in",
                "value": {"items": ["expensive"]},
                "share_scope": "private",
            },
        ],
        body["input_revision"],
    )
    assert first.status_code == 200, first.text
    second = _save_requirements(
        client, negotiation_id, member_one, [], first.json()["input_revision"]
    )
    assert second.status_code == 200, second.text
    third = _save_requirements(
        client, negotiation_id, member_two, [], second.json()["input_revision"]
    )
    assert third.status_code == 200, third.text

    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [
                {
                    "name": "高强度项目",
                    "attributes": {
                        "intensity": "high",
                        "duration": 90,
                        "category": "expensive",
                    },
                    "cost_cents": 5000,
                    "cost_status": "known",
                    "shared": True,
                },
                {
                    "name": "中强度项目",
                    "attributes": {
                        "intensity": "medium",
                        "duration": 45,
                        "category": "normal",
                    },
                    "cost_cents": 3000,
                    "cost_status": "known",
                    "shared": True,
                },
                {
                    "name": "低强度项目",
                    "attributes": {
                        "intensity": "low",
                        "duration": 30,
                        "category": "normal",
                    },
                    "cost_cents": 2000,
                    "cost_status": "known",
                    "shared": True,
                },
            ],
            "generate": False,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": third.json()["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert drafts.status_code == 201, drafts.text
    draft_body = drafts.json()
    published = client.post(
        f"/negotiations/{negotiation_id}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in draft_body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": draft_body["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "ASKING"

    state = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    )
    assert state.status_code == 200, state.text
    batch = state.json()["question_batch"]
    assert batch is not None
    names = [item["name"] for item in batch["items"]]
    assert "高强度项目" not in names
    assert "中强度项目" in names
    assert "低强度项目" in names


def test_proposal_feedback_adjust_moves_to_adjusting(api) -> None:
    client, factory = api
    created = _create_dorm(client)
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
    assert state.status_code == 200, state.text
    response = client.post(
        f"/negotiations/{negotiation_id}/me/proposal-feedback",
        json={
            "result_version": 1,
            "decision": "adjust",
            "reason": "希望再晚一点",
            "adjustment_request": {},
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
    assert after.status_code == 200
    assert after.json()["status"] == "ADJUSTING"


def test_proposal_feedback_rejects_stale_result_version(api) -> None:
    client, factory = api
    created = _create_dorm(client)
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
    response = client.post(
        f"/negotiations/{negotiation_id}/me/proposal-feedback",
        json={
            "result_version": 2,
            "decision": "adjust",
            "reason": "希望再晚一点",
            "adjustment_request": {},
            "share_scope": "private",
            "request_id": _rid(),
            "expected_input_revision": state.json()["input_revision"],
        },
        headers=_headers(token),
    )
    assert response.status_code == 409, response.text
    assert response.json()["code"] == "RESULT_VERSION_STALE"


def test_proposal_feedback_returns_llm_revision_suggestion(api) -> None:
    client, factory = api
    created = _create_dorm(client)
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
    fake = FakeTextClient("建议将安静时间调整为 23:30，并保留耳机交流。")
    app.dependency_overrides[get_text_llm_client] = lambda: fake
    try:
        response = client.post(
            f"/negotiations/{negotiation_id}/me/proposal-feedback",
            json={
                "result_version": 1,
                "decision": "adjust",
                "reason": "希望再晚一点",
                "adjustment_request": {"quiet_after": 330},
                "share_scope": "private",
                "request_id": _rid(),
                "expected_input_revision": state.json()["input_revision"],
            },
            headers=_headers(token),
        )
    finally:
        app.dependency_overrides.pop(get_text_llm_client, None)
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["revision_source"] == "llm"
    assert body["degraded"] is False
    assert "23:30" in body["revision_suggestion"]
    assert len(fake.calls) == 1


def test_proposal_feedback_revision_limit(api) -> None:
    client, factory = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    token = created["member_token"]
    with factory() as db:
        negotiation = db.get(Negotiation, negotiation_id)
        negotiation.status = "PRIVATE_CONFIRM"
        negotiation.round_no = 1
        negotiation.active_result_version = 1
        negotiation.decision_config_version = 1
        db.commit()

    revision = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(token)
    ).json()["input_revision"]
    for _ in range(3):
        response = client.post(
            f"/negotiations/{negotiation_id}/me/proposal-feedback",
            json={
                "result_version": 1,
                "decision": "adjust",
                "reason": None,
                "adjustment_request": {},
                "share_scope": "private",
                "request_id": _rid(),
                "expected_input_revision": revision,
            },
            headers=_headers(token),
        )
        assert response.status_code == 200, response.text
        revision = response.json()["input_revision"]

    blocked = client.post(
        f"/negotiations/{negotiation_id}/me/proposal-feedback",
        json={
            "result_version": 1,
            "decision": "adjust",
            "reason": None,
            "adjustment_request": {},
            "share_scope": "private",
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(token),
    )
    assert blocked.status_code == 409
    assert blocked.json()["code"] == "FEEDBACK_LIMIT_REACHED"


def test_feedback_adjust_then_requirement_resave_starts_new_round(api) -> None:
    client, factory = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member_one = _join(client, negotiation_id, created["invite_token"], "室友甲")
    member_two = _join(client, negotiation_id, created["invite_token"], "室友乙")

    revision = created["input_revision"]
    for token in (initiator, member_one, member_two):
        saved = _save_requirements(client, negotiation_id, token, [], revision)
        assert saved.status_code == 200, saved.text
        revision = saved.json()["input_revision"]

    drafts = client.post(
        f"/negotiations/{negotiation_id}/candidate-drafts",
        json={
            "drafts": [],
            "generate": True,
            "context": {},
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(initiator),
    )
    assert drafts.status_code == 201, drafts.text
    body = drafts.json()
    published = client.post(
        f"/negotiations/{negotiation_id}/candidates/publish",
        json={
            "draft_ids": [item["draft_id"] for item in body["drafts"]],
            "request_id": _rid(),
            "expected_input_revision": body["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert published.status_code == 200, published.text
    assert published.json()["status"] == "ASKING"

    with factory() as db:
        negotiation = db.get(Negotiation, negotiation_id)
        negotiation.status = "PRIVATE_CONFIRM"
        negotiation.active_result_version = 1
        negotiation.round_no = 1
        negotiation.decision_config_version = 1
        db.commit()

    state = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    )
    feedback = client.post(
        f"/negotiations/{negotiation_id}/me/proposal-feedback",
        json={
            "result_version": 1,
            "decision": "adjust",
            "reason": "重新确认",
            "adjustment_request": {},
            "share_scope": "private",
            "request_id": _rid(),
            "expected_input_revision": state.json()["input_revision"],
        },
        headers=_headers(initiator),
    )
    assert feedback.status_code == 200, feedback.text

    resaved = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [],
        feedback.json()["input_revision"],
    )
    assert resaved.status_code == 200, resaved.text
    after = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(initiator)
    )
    assert after.status_code == 200
    assert after.json()["status"] in {
        "ASKING",
        "CHECKING_FEASIBILITY",
        "INFEASIBLE",
        "RETRY_OR_REVIEW",
    }


def test_conflict_is_private_and_member_can_adjust(api) -> None:
    client, _ = api
    created = _create_dorm(client)

    negotiation_id = created["negotiation_id"]
    initiator_token = created["member_token"]
    member_token = _join(client, negotiation_id, created["invite_token"], "室友甲")
    unrelated_token = _join(client, negotiation_id, created["invite_token"], "室友乙")

    first = _save_requirements(
        client,
        negotiation_id,
        initiator_token,
        [
            {
                "issue_key": "quiet_after",
                "strength": "hard",
                "operator": "lte",
                "value": {"value": 300},
                "share_scope": "shared",
            }
        ],
        created["input_revision"],
    )
    assert first.status_code == 200, first.text

    second = _save_requirements(
        client,
        negotiation_id,
        member_token,
        [
            {
                "issue_key": "activity_until",
                "strength": "hard",
                "operator": "gte",
                "value": {"value": 360},
                "share_scope": "private",
            }
        ],
        first.json()["input_revision"],
    )
    assert second.status_code == 200, second.text
    revision = second.json()["input_revision"]

    conflicts = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator_token),
    )
    assert conflicts.status_code == 200, conflicts.text
    rows = conflicts.json()["conflicts"]
    assert len(rows) == 1
    assert set(rows[0]["issue_keys"]) == {"quiet_after", "activity_until"}
    conflict_id = rows[0]["conflict_id"]

    unrelated = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(unrelated_token),
    )
    assert unrelated.status_code == 200
    assert unrelated.json()["conflicts"] == []

    public = client.get(
        f"/negotiations/{negotiation_id}/public", headers=_headers(initiator_token)
    )
    public_text = public.text
    assert "activity_until" not in public_text
    assert "quiet_after" not in public_text
    assert public.json()["mediation_phase"] == "conflict_open"

    responded = client.post(
        f"/negotiations/{negotiation_id}/me/conflicts/{conflict_id}/responses",
        json={
            "action": "offer_adjustment",
            "requirement_updates": [
                {
                    "issue_key": "activity_until",
                    "strength": "hard",
                    "operator": "lte",
                    "value": {"value": 300},
                    "share_scope": "private",
                }
            ],
            "note": "可以提前结束活动",
            "request_id": _rid(),
            "expected_input_revision": revision,
        },
        headers=_headers(member_token),
    )
    assert responded.status_code == 200, responded.text
    assert responded.json()["status"] == "resolved"

    after = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator_token),
    )
    assert after.status_code == 200
    assert after.json()["conflicts"] == []

def test_preference_and_ambiguity_conflicts_are_reported(api) -> None:
    client, _ = api
    created = _create_dorm(client)
    negotiation_id = created["negotiation_id"]
    initiator = created["member_token"]
    member = _join(client, negotiation_id, created["invite_token"], "室友甲")

    first = _save_requirements(
        client,
        negotiation_id,
        initiator,
        [
            {
                "issue_key": "quiet_after",
                "strength": "soft",
                "operator": "eq",
                "value": {"value": 270},
                "share_scope": "private",
            },
            {
                "issue_key": "rest_schedule",
                "strength": "soft",
                "operator": "text",
                "value": {"text": "想早点休息"},
                "share_scope": "private",
            },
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
                "issue_key": "quiet_after",
                "strength": "soft",
                "operator": "eq",
                "value": {"value": 330},
                "share_scope": "private",
            }
        ],
        first.json()["input_revision"],
    )
    assert second.status_code == 200, second.text

    initiator_conflicts = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator),
    )
    assert initiator_conflicts.status_code == 200
    types = {row["type"] for row in initiator_conflicts.json()["conflicts"]}
    assert {"preference", "ambiguity"}.issubset(types)

    member_conflicts = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(member),
    )
    assert member_conflicts.status_code == 200
    preference = next(
        row for row in member_conflicts.json()["conflicts"]
        if row["type"] == "preference"
    )
    assert preference["alternative_available"] is False

    suggestion = client.post(
        f"/negotiations/{negotiation_id}/me/conflicts/{preference['conflict_id']}/responses",
        json={
            "action": "suggest_alternative",
            "alternative_text": "可以试试 23:30 后安静",
            "request_id": _rid(),
            "expected_input_revision": second.json()["input_revision"],
        },
        headers=_headers(member),
    )
    assert suggestion.status_code == 200, suggestion.text

    after_suggestion = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator),
    )
    assert after_suggestion.status_code == 200
    matched = next(
        row for row in after_suggestion.json()["conflicts"]
        if row["conflict_id"] == preference["conflict_id"]
    )
    assert matched["alternative_available"] is True
    revision = client.get(
        f"/negotiations/{negotiation_id}/me", headers=_headers(member)
    ).json()["input_revision"]
    resaved = _save_requirements(
        client,
        negotiation_id,
        member,
        [
            {
                "issue_key": "quiet_after",
                "strength": "soft",
                "operator": "eq",
                "value": {"value": 330},
                "share_scope": "private",
            }
        ],
        revision,
    )
    assert resaved.status_code == 200, resaved.text
    rebuilt = client.get(
        f"/negotiations/{negotiation_id}/me/conflicts",
        headers=_headers(initiator),
    )
    assert rebuilt.status_code == 200
    matched_after_rebuild = next(
        row for row in rebuilt.json()["conflicts"]
        if row["conflict_id"] == preference["conflict_id"]
    )
    assert matched_after_rebuild["alternative_available"] is True