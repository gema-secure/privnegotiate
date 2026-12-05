from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.constraints.compiler import PendingAttributeCheck, compile_constraints, pending_for_selection
from app.engine.loading import (
    attribute_state_map,
    candidate_dtos,
    constraint_dtos,
    member_dtos,
)
from app.models.business import (
    Candidate,
    ConfirmedConstraint,
    Member,
    Negotiation,
    RoundResult,
)


def current_pending_attribute_checks(
    db: Session, negotiation: Negotiation, result: RoundResult
) -> tuple[PendingAttributeCheck, ...]:
    candidates = db.scalars(
        select(Candidate)
        .where(Candidate.negotiation_id == negotiation.id)
        .order_by(Candidate.public_id)
    ).all()
    members = db.scalars(
        select(Member).where(
            Member.negotiation_id == negotiation.id,
            Member.active.is_(True),
        )
    ).all()
    constraints = db.scalars(
        select(ConfirmedConstraint).where(
            ConfirmedConstraint.negotiation_id == negotiation.id,
            ConfirmedConstraint.active.is_(True),
        )
    ).all()
    model = compile_constraints(
        constraint_dtos(constraints),
        candidate_dtos(candidates, attribute_state_map(db, negotiation.id)),
        member_dtos(members),
    )
    return pending_for_selection(model, result.candidate_ids or [])