"""轻量中介层：从已确认需求与候选事实生成可解释冲突，仅向相关成员展示。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.engine.events import append_event
from app.engine.requirements import replace_member_requirements
from app.engine.state import conflict, forbidden, not_found
from app.models.business import ConflictRecord, Member, Negotiation, Requirement
from app.schemas.commands import (
    ConflictAction,
    RequirementDraftInput,
    RequirementOperator,
    RequirementScope,
    RequirementStrength,
    ShareScope,
)


def _number(row: Requirement) -> float | None:
    value = (row.value or {}).get("value")
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _conflict_key(issue_keys: list[str], member_ids: list[int]) -> str:
    return f"{'+'.join(sorted(issue_keys))}:{'-'.join(str(item) for item in sorted(member_ids))}"


def _detect_conflicts(requirements: list[Requirement]) -> dict[str, dict[str, Any]]:
    detected: dict[str, dict[str, Any]] = {}
    hard_rows = [row for row in requirements if row.strength == "hard"]
    by_issue: dict[str, list[Requirement]] = {}
    for row in hard_rows:
        by_issue.setdefault(row.issue_key, []).append(row)

    all_by_issue: dict[str, list[Requirement]] = {}
    for row in requirements:
        all_by_issue.setdefault(row.issue_key, []).append(row)

    for issue_key, rows in all_by_issue.items():
        soft_eq_rows = [
            row for row in rows if row.strength == "soft" and row.operator == "eq"
        ]
        soft_values = {
            json.dumps((row.value or {}).get("value"), sort_keys=True)
            for row in soft_eq_rows
        }
        if (
            len(soft_values) > 1
            and len({row.member_id for row in soft_eq_rows}) > 1
        ):
            member_ids = sorted({row.member_id for row in soft_eq_rows})
            key = _conflict_key([issue_key], member_ids)
            if key not in detected:
                detected[key] = {
                    "type": "preference",
                    "issue_keys": [issue_key],
                    "member_ids": member_ids,
                    "evidence": {"rule": "soft_preference_divergence"},
                }
        for row in rows:
            if row.operator == "text":
                key = _conflict_key(["ambiguity:" + issue_key], [row.member_id])
                detected[key] = {
                    "type": "ambiguity",
                    "issue_keys": [issue_key],
                    "member_ids": [row.member_id],
                    "evidence": {"rule": "ambiguous_text_requirement"},
                }

    for issue_key, rows in by_issue.items():
        eq_rows = [row for row in rows if row.operator == "eq"]
        distinct = {
            json.dumps((row.value or {}).get("value"), sort_keys=True)
            for row in eq_rows
        }
        if len(distinct) > 1 and len({row.member_id for row in eq_rows}) > 1:
            member_ids = sorted({row.member_id for row in eq_rows})
            key = _conflict_key([issue_key], member_ids)
            detected[key] = {
                "type": "hard",
                "issue_keys": [issue_key],
                "member_ids": member_ids,
                "evidence": {"rule": "same_issue_different_value", "internal_values": sorted(distinct)},
            }
            continue

        lower_rows = [row for row in rows if row.operator == "gte" and _number(row) is not None]
        upper_rows = [row for row in rows if row.operator == "lte" and _number(row) is not None]
        if lower_rows and upper_rows:
            lower = max(_number(row) or 0 for row in lower_rows)
            upper = min(_number(row) or 0 for row in upper_rows)
            if lower > upper and {row.member_id for row in lower_rows} != {row.member_id for row in upper_rows}:
                member_ids = sorted({row.member_id for row in lower_rows + upper_rows})
                key = _conflict_key([issue_key], member_ids)
                detected[key] = {
                    "type": "hard",
                    "issue_keys": [issue_key],
                    "member_ids": member_ids,
                    "evidence": {
                        "rule": "no_intersection",
                        "internal_lower": lower,
                        "internal_upper": upper,
                    },
                }

    quiet_rows = [
        row
        for row in hard_rows
        if row.issue_key in {"quiet_after", "quiet_by", "rest_time"}
        and row.operator == "lte"
        and _number(row) is not None
    ]
    activity_rows = [
        row
        for row in hard_rows
        if row.issue_key in {"activity_until", "latest_activity_end"}
        and row.operator == "gte"
        and _number(row) is not None
    ]
    for quiet in quiet_rows:
        for activity in activity_rows:
            if quiet.member_id == activity.member_id:
                continue
            if (_number(activity) or 0) > (_number(quiet) or 0):
                member_ids = sorted({quiet.member_id, activity.member_id})
                key = _conflict_key(["quiet_after", "activity_until"], member_ids)
                detected[key] = {
                    "type": "hard",
                    "issue_keys": ["quiet_after", "activity_until"],
                    "member_ids": member_ids,
                    "evidence": {"rule": "dorm_quiet_vs_activity"},
                }
    return detected


def rebuild_conflicts(db: Session, negotiation: Negotiation) -> None:
    requirements = list(
        db.scalars(
            select(Requirement).where(
                Requirement.negotiation_id == negotiation.id,
                Requirement.status == "confirmed",
            )
        ).all()
    )
    detected = _detect_conflicts(requirements)
    existing = {
        row.conflict_key: row
        for row in db.scalars(
            select(ConflictRecord).where(ConflictRecord.negotiation_id == negotiation.id)
        ).all()
    }
    for key, payload in detected.items():
        row = existing.get(key)
        if row is None:
            row = ConflictRecord(
                negotiation_id=negotiation.id,
                conflict_key=key,
                type=payload["type"],
                rule_evidence=dict(payload["evidence"]),
                member_ids=list(payload["member_ids"]),
                candidate_version=negotiation.candidate_version,
                requirements_version=negotiation.requirements_version,
                status="open",
            )
            db.add(row)
            existing[key] = row
        else:
            row.type = payload["type"]
            row.member_ids = list(payload["member_ids"])
            row.candidate_version = negotiation.candidate_version
            row.requirements_version = negotiation.requirements_version
            if row.status == "resolved":
                row.status = "open"
            evidence = dict(payload["evidence"])
            evidence["issue_keys"] = list(payload["issue_keys"])
            if row.rule_evidence.get("responses"):
                evidence["responses"] = row.rule_evidence["responses"]
            if row.rule_evidence.get("alternatives"):
                evidence["alternatives"] = row.rule_evidence["alternatives"]
            row.rule_evidence = evidence
    for key, row in existing.items():
        if key not in detected and row.status == "open":
            row.status = "resolved"
    if negotiation.status not in {"FINALIZED", "CLOSED_WITH_CONCERN", "CLOSED_UNCONFIRMED"}:
        negotiation.mediation_phase = (
            "conflict_open" if detected else ("requirements_ready" if requirements else "requirements_pending")
        )
    db.flush()


def build_my_conflicts(db: Session, negotiation: Negotiation, member: Member) -> list[ConflictRecord]:
    return [
        row
        for row in db.scalars(
            select(ConflictRecord)
            .where(
                ConflictRecord.negotiation_id == negotiation.id,
                ConflictRecord.status == "open",
            )
            .order_by(ConflictRecord.id)
        ).all()
        if member.id in (row.member_ids or [])
    ]


def my_conflict_requirement_ids(db: Session, negotiation: Negotiation, member: Member, issue_keys: list[str]) -> list[int]:
    if not issue_keys:
        return []
    return [
        row.id
        for row in db.scalars(
            select(Requirement).where(
                Requirement.negotiation_id == negotiation.id,
                Requirement.member_id == member.id,
                Requirement.issue_key.in_(issue_keys),
            )
        ).all()
    ]


def _row_as_input(row: Requirement) -> RequirementDraftInput:
    return RequirementDraftInput(
        issue_key=row.issue_key,
        scope=RequirementScope(row.scope),
        strength=RequirementStrength(row.strength),
        operator=RequirementOperator(row.operator),
        value=dict(row.value or {}),
        share_scope=ShareScope(row.share_scope),
        source="manual",
    )


def respond_conflict(
    db: Session,
    negotiation: Negotiation,
    member: Member,
    conflict_id: int,
    command,
) -> ConflictRecord:
    if command.expected_input_revision != negotiation.input_revision:
        raise conflict("STALE_INPUT", "输入版本已过期，请刷新后重试")
    row = db.get(ConflictRecord, conflict_id)
    if row is None or row.negotiation_id != negotiation.id:
        raise not_found("CONFLICT_NOT_FOUND", "冲突不存在")
    if member.id not in (row.member_ids or []):
        raise forbidden("CONFLICT_NOT_MINE", "该冲突与您无关")
    if row.status != "open":
        raise conflict("CONFLICT_CLOSED", "该冲突已结束")

    evidence = dict(row.rule_evidence or {})
    responses = dict(evidence.get("responses") or {})
    responses[str(member.id)] = {
        "action": command.action.value,
        "note": command.note,
    }
    evidence["responses"] = responses
    if command.action is ConflictAction.SUGGEST_ALTERNATIVE:
        alternatives = dict(evidence.get("alternatives") or {})
        alternatives[str(member.id)] = {
            "text": command.alternative_text or command.note,
            "candidate_ids": list(command.alternative_candidate_ids),
        }
        evidence["alternatives"] = alternatives
    row.rule_evidence = evidence

    if command.action is ConflictAction.OFFER_ADJUSTMENT:
        current = {
            item.issue_key: item
            for item in (
                _row_as_input(requirement)
                for requirement in db.scalars(
                    select(Requirement).where(
                        Requirement.negotiation_id == negotiation.id,
                        Requirement.member_id == member.id,
                    )
                ).all()
            )
        }
        for update in command.requirement_updates:
            current[update.issue_key] = update
        replace_member_requirements(
            db,
            negotiation,
            member,
            list(current.values()),
            request_id=command.request_id,
        )
        rebuild_conflicts(db, negotiation)
    append_event(
        db,
        negotiation,
        "CONFLICT_RESPONSE_RECORDED",
        {
            "conflict_id": row.id,
            "action": command.action.value,
        },
        actor_member_id=member.id,
        request_id=getattr(command, "request_id", None),
    )
    db.flush()
    return row