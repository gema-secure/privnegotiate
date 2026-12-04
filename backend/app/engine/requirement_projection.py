"""把成员已确认的语义需求投影为求解器可用的生效约束。

寝室/旅游场景的数值条件通过"排除不满足条件的候选"实现，既保留
Requirement 原文与共享边界，也不让旧 DSL 认识新的业务字段。
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constraints.dsl import ConstraintKind, ConstraintScope
from app.engine.constraints_service import _insert, invalidate_confirmations
from app.models.business import Candidate, ConfirmedConstraint, Member, Negotiation, Requirement

PROJECTION_PREFIX = "rq_"

_ATTRIBUTE_KEYS = {
    "quiet_after": "quiet_after",
    "main_light_off_at": "main_light_off_at",
    "headphones_required_after": "headphones_required_after",
    "activity_until": "quiet_after",
    "max_budget_cents": "cost_cents",
}


def _operand(requirement: Requirement) -> Any:
    value = requirement.value or {}
    if requirement.operator in ("in", "not_in"):
        items = value.get("items")
        return items if isinstance(items, list) else None
    if requirement.operator == "between":
        if "min" in value and "max" in value:
            return (value["min"], value["max"])
        return None
    return value.get("value")


def _matches(actual: Any, operator: str, value: Any) -> bool:
    if actual is None:
        return True
    if operator == "eq":
        return actual == value
    if operator == "lte":
        return actual <= value
    if operator == "gte":
        return actual >= value
    if operator == "in":
        return actual in (value or [])
    if operator == "not_in":
        return actual not in (value or [])
    if operator == "between":
        return value[0] <= actual <= value[1]
    return True


def _excluded_candidates(requirement: Requirement, candidates: list[Candidate]) -> list[str]:
    operator = requirement.operator
    if operator == "text":
        return []
    value = _operand(requirement)
    if value is None:
        return []
    attr_key = _ATTRIBUTE_KEYS.get(requirement.issue_key, requirement.issue_key)
    excluded: list[str] = []
    for candidate in candidates:
        attributes = candidate.confirmed_attributes or {}
        if attr_key == "cost_cents":
            actual = candidate.cost_cents
        else:
            actual = attributes.get(attr_key)
        if actual is None:
            continue
        if not _matches(actual, operator, value):
            excluded.append(candidate.public_id)
    return excluded


def _replace_member_projection(
    db: Session,
    negotiation: Negotiation,
    member: Member,
    requirements: list[Requirement],
    version: int,
) -> None:
    previous = db.scalars(
        select(ConfirmedConstraint).where(
            ConfirmedConstraint.negotiation_id == negotiation.id,
            ConfirmedConstraint.constraint_id.like(f"{PROJECTION_PREFIX}{member.id}_%"),
            ConfirmedConstraint.active.is_(True),
        )
    ).all()
    for row in previous:
        row.active = False

    candidates = list(
        db.scalars(
            select(Candidate).where(
                Candidate.negotiation_id == negotiation.id,
                Candidate.active.is_(True),
            )
        ).all()
    )
    sequence = 0
    for requirement in requirements:
        if requirement.strength != "hard" or requirement.status != "confirmed":
            continue
        excluded: list[str] = []
        if requirement.issue_key == "exclude_candidates":
            known = {candidate.public_id for candidate in candidates}
            excluded = [
                str(item)
                for item in (requirement.value or {}).get("items", [])
                if isinstance(item, str) and item in known
            ]
        else:
            excluded = _excluded_candidates(requirement, candidates)
        if not excluded:
            continue
        sequence += 1
        _insert(
            db,
            negotiation,
            constraint_id=f"{PROJECTION_PREFIX}{member.id}_{sequence}",
            kind=ConstraintKind.OPT_OUT,
            scope=ConstraintScope.MEMBER,
            owner_member_id=member.id,
            payload={"candidate_ids": sorted(set(excluded))},
            version=version,
        )


def _member_requirements(db: Session, negotiation: Negotiation, member: Member) -> list[Requirement]:
    return list(
        db.scalars(
            select(Requirement).where(
                Requirement.negotiation_id == negotiation.id,
                Requirement.member_id == member.id,
                Requirement.status == "confirmed",
            )
        ).all()
    )


def _active_members(db: Session, negotiation: Negotiation) -> list[Member]:
    return list(
        db.scalars(
            select(Member).where(
                Member.negotiation_id == negotiation.id,
                Member.active.is_(True),
            )
        ).all()
    )


def project_member_requirements(
    db: Session, negotiation: Negotiation, member: Member
) -> None:
    requirements = _member_requirements(db, negotiation, member)
    next_version = negotiation.constraint_version + 1
    _replace_member_projection(db, negotiation, member, requirements, next_version)
    negotiation.constraint_version = next_version
    negotiation.decision_config_version += 1
    member.bottomline_status = "declared" if requirements else "no_extra"
    member.preference_version += 1
    invalidate_confirmations(db, negotiation, reason="requirements_updated")
    db.flush()


def project_all_requirements(db: Session, negotiation: Negotiation) -> None:
    members = _active_members(db, negotiation)
    next_version = negotiation.constraint_version + 1
    for member in members:
        _replace_member_projection(
            db,
            negotiation,
            member,
            _member_requirements(db, negotiation, member),
            next_version,
        )
        member_requirements = _member_requirements(db, negotiation, member)
        if member_requirements:
            member.bottomline_status = "declared"
        elif member.bottomline_status != "pending":
            member.bottomline_status = "no_extra"
    negotiation.constraint_version = next_version
    negotiation.decision_config_version += 1
    invalidate_confirmations(db, negotiation, reason="candidates_published")
    db.flush()