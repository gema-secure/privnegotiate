"""Personal replay is scoped to the authenticated member, including the organizer."""

import pytest
from sqlalchemy import select

from app.models.business import Member
from app.tests.test_api_flow import _answer, _me, _start


def test_organizer_and_member_only_receive_their_own_replay(api):
    client, factory = api
    negotiation_id, headers = _start(client)
    batches = {
        role: _me(client, negotiation_id, headers[role])["question_batch"]
        for role in ("a", "b")
    }
    assert _answer(client, negotiation_id, headers["a"], batches["a"], acceptable=0).status_code == 200
    assert _answer(client, negotiation_id, headers["b"], batches["b"], acceptable=1).status_code == 200
    with factory() as db:
        other_id = db.scalars(select(Member).where(
            Member.negotiation_id == negotiation_id, Member.role == "member"
        )).one().id
    for role, other in (("a", "b"), ("b", "a")):
        response = client.get(f"/negotiations/{negotiation_id}/me/history", headers=headers[role])
        assert response.status_code == 200
        assert response.headers["cache-control"] == "no-store"
        assert response.headers["vary"] == "Authorization"
        rows = response.json()
        assert rows and all(row["question_batch_id"] == batches[role]["question_batch_id"] for row in rows)
        assert batches[other]["question_batch_id"] not in response.text
        assert len(rows[0]["answer"]["acceptable_ids"]) == (0 if role == "a" else 1)
    # Supplying someone else's identity does not override the token-derived identity.
    attempt = client.get(
        f"/negotiations/{negotiation_id}/me/history?member_id={other_id}", headers=headers["a"]
    )
    assert attempt.status_code == 200
    assert attempt.json()[0]["question_batch_id"] == batches["a"]["question_batch_id"]
    assert batches["b"]["question_batch_id"] not in attempt.text
    public = client.get(f"/negotiations/{negotiation_id}/public", headers=headers["a"])
    for role in ("a", "b"):
        assert batches[role]["question_batch_id"] not in public.text


@pytest.mark.parametrize("credential", ["missing", "invalid", "invite", "cross_negotiation", "revoked"])
def test_history_rejects_non_owner_credentials(api, credential):
    client, factory = api
    negotiation_id, headers = _start(client)
    auth = headers["b"]
    if credential == "missing":
        auth = {}
    elif credential == "invalid":
        auth = {"Authorization": "Bearer invalid"}
    elif credential == "invite":
        from app.engine.setup import invite_token
        auth = {"Authorization": f"Bearer {invite_token(negotiation_id)}"}
    elif credential == "cross_negotiation":
        _, other = _start(client)
        auth = other["b"]
    else:
        with factory() as db:
            member = db.scalars(select(Member).where(
                Member.negotiation_id == negotiation_id, Member.role == "member"
            )).one()
            member.token_revoked = True
            db.commit()
    response = client.get(f"/negotiations/{negotiation_id}/me/history", headers=auth)
    assert response.status_code == 401
    assert "question_batch_id" not in response.text
