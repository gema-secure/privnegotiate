"""准备阶段、需求、候选草稿、冲突响应与提案反馈接口。"""

from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.deps import current_member, require_negotiation
from app.db.session import get_db
from app.engine.candidates import (
    create_drafts,
    list_drafts,
    publish_candidates,
    update_draft,
)
from app.engine.constraints_service import invalidate_confirmations
from app.engine.events import append_event
from app.engine.mediation import (
    build_my_conflicts,
    my_conflict_requirement_ids,
    respond_conflict,
)
from app.engine.requirements import (
    my_requirements,
    parse_requirements_text,
    save_requirements,
)
from app.engine.revision import build_revision_suggestion
from app.engine.state import conflict
from app.llm.maas_client import TextLlmClient, get_text_llm_client
from app.models.business import (
    Candidate,
    CandidateDraft,
    ConflictRecord,
    Member,
    Negotiation,
    ProposalFeedback,
)
from app.models.events import NegotiationEvent
from app.schemas.commands import (
    ConfirmResultCommand,
    ConflictAction,
    ConflictResponseCommand,
    CreateCandidateDraftsCommand,
    ParseRequirementsCommand,
    ProposalFeedbackCommand,
    PublishCandidatesCommand,
    SaveRequirementsCommand,
    UpdateCandidateDraftCommand,
)
from app.schemas.private_views import (
    CandidateDraftView,
    CandidateDraftsView,
    ConflictResponseView,
    MyConflictView,
    MyConflictsView,
    MyRequirementsView,
    PublishCandidatesView,
    RequirementQuestionView,
    RequirementView,
    RequirementsParseView,
    ProposalFeedbackView,
)

router = APIRouter(prefix="/negotiations", tags=["preparation"])

REQUIREMENT_STATUSES = {
    "PREPARING",
    "COLLECTING_BOTTOMLINE",
    "INFEASIBLE",
    "RETRY_OR_REVIEW",
    "ADJUSTING",
}


def _locked(db: Session, negotiation_id: int) -> Negotiation:
    negotiation = db.get(
        Negotiation, negotiation_id, with_for_update=True, populate_existing=True
    )
    if negotiation is None:
        require_negotiation(db, negotiation_id)
    return negotiation


def _already_processed(
    db: Session, negotiation_id: int, request_id: str, member_id: int | None = None
) -> bool:
    statement = select(NegotiationEvent.id).where(
        NegotiationEvent.negotiation_id == negotiation_id,
        NegotiationEvent.request_id == request_id,
    )
    if member_id is not None:
        statement = statement.where(NegotiationEvent.actor_member_id == member_id)
    return db.scalar(statement.limit(1)) is not None


def _maybe_start_round(db: Session, negotiation: Negotiation, member: Member) -> None:
    if negotiation.status not in {"COLLECTING_BOTTOMLINE", "ADJUSTING"}:
        return
    members = db.scalars(
        select(Member).where(
            Member.negotiation_id == negotiation.id,
            Member.active.is_(True),
        )
    ).all()
    declared = int((negotiation.config_json or {}).get("member_count") or 0)
    if not members or any(row.bottomline_status == "pending" for row in members):
        return
    if declared and len(members) < declared:
        return
    if not db.scalar(
        select(Candidate.id)
        .where(
            Candidate.negotiation_id == negotiation.id,
            Candidate.active.is_(True),
        )
        .limit(1)
    ):
        return
    from app.engine.feasibility import start_round

    start_round(db, negotiation, actor_member_id=member.id)


def _requirements_view(negotiation: Negotiation, rows) -> MyRequirementsView:
    return MyRequirementsView(
        negotiation_id=negotiation.id,
        requirements_version=negotiation.requirements_version,
        input_revision=negotiation.input_revision,
        requirements=[
            RequirementView(
                requirement_id=row.id,
                issue_key=row.issue_key,
                scope=row.scope,
                strength=row.strength,
                operator=row.operator,
                value=dict(row.value or {}),
                status=row.status,
                share_scope=row.share_scope,
                source=row.source,
                version=row.version,
            )
            for row in rows
        ],
    )


def _draft_view(row, member: Member) -> CandidateDraftView:
    return CandidateDraftView(
        draft_id=row.id,
        name=row.name,
        attributes=dict(row.attributes or {}),
        cost_cents=row.cost_cents,
        cost_status=row.cost_status,
        source=row.source,
        source_note=row.source_note,
        requires_confirmation=row.requires_confirmation,
        degraded=row.degraded,
        degraded_reason=row.degraded_reason,
        trace_id=row.trace_id,
        shared=row.shared,
        status=row.status,
        mine=row.created_by_member_id == member.id,
    )


def _drafts_view(negotiation: Negotiation, rows, member: Member) -> CandidateDraftsView:
    return CandidateDraftsView(
        negotiation_id=negotiation.id,
        candidate_version=negotiation.candidate_version,
        input_revision=negotiation.input_revision,
        drafts=[_draft_view(row, member) for row in rows],
    )


@router.post(
    "/{negotiation_id}/me/requirements/parse",
    response_model=RequirementsParseView,
)
def parse_requirements(
    negotiation_id: int,
    command: ParseRequirementsCommand,
    member: Member = Depends(current_member),
    client: TextLlmClient = Depends(get_text_llm_client),
    db: Session = Depends(get_db),
) -> RequirementsParseView:
    negotiation = require_negotiation(db, negotiation_id)
    result = parse_requirements_text(
        command.text, negotiation.scenario_key, client
    )
    return RequirementsParseView(
        needs_clarification=result.needs_clarification,
        questions=[
            RequirementQuestionView(
                issue_key=item["issue_key"],
                question=item["question"],
                options=list(item["options"]),
            )
            for item in result.questions
        ],
        draft_requirements=result.draft_requirements,
        source=result.source,
        degraded=result.degraded,
        degraded_reason=result.degraded_reason,
        requires_confirmation=True,
        trace_id=result.trace_id,
        model=result.model,
    )


@router.get(
    "/{negotiation_id}/me/requirements",
    response_model=MyRequirementsView,
)
def get_my_requirements(
    negotiation_id: int,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> MyRequirementsView:
    negotiation = require_negotiation(db, negotiation_id)
    return _requirements_view(negotiation, my_requirements(db, negotiation, member))


@router.post("/{negotiation_id}/me/requirements", response_model=MyRequirementsView)
def save_my_requirements(
    negotiation_id: int,
    command: SaveRequirementsCommand,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> MyRequirementsView:
    negotiation = _locked(db, negotiation_id)
    if _already_processed(db, negotiation.id, command.request_id, member.id):
        return _requirements_view(
            negotiation, my_requirements(db, negotiation, member)
        )
    if negotiation.status not in REQUIREMENT_STATUSES:
        raise conflict(
            "REQUIREMENTS_LOCKED", f"当前状态 {negotiation.status} 不能修改需求"
        )
    save_requirements(db, negotiation, member, command)
    _maybe_start_round(db, negotiation, member)
    db.commit()
    return _requirements_view(
        negotiation, my_requirements(db, negotiation, member)
    )


@router.get(
    "/{negotiation_id}/candidate-drafts",
    response_model=CandidateDraftsView,
)
def get_candidate_drafts(
    negotiation_id: int,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> CandidateDraftsView:
    negotiation = require_negotiation(db, negotiation_id)
    return _drafts_view(
        negotiation, list_drafts(db, negotiation, member), member
    )


@router.post(
    "/{negotiation_id}/candidate-drafts",
    response_model=CandidateDraftsView,
    status_code=201,
)
def post_candidate_drafts(
    negotiation_id: int,
    command: CreateCandidateDraftsCommand,
    member: Member = Depends(current_member),
    client: TextLlmClient = Depends(get_text_llm_client),
    db: Session = Depends(get_db),
) -> CandidateDraftsView:
    negotiation = _locked(db, negotiation_id)
    if _already_processed(db, negotiation.id, command.request_id, member.id):
        return _drafts_view(
            negotiation, list_drafts(db, negotiation, member), member
        )
    create_drafts(db, negotiation, member, command, client=client)
    db.commit()
    return _drafts_view(
        negotiation, list_drafts(db, negotiation, member), member
    )


@router.patch(
    "/{negotiation_id}/candidate-drafts/{draft_id}",
    response_model=CandidateDraftView,
)
def patch_candidate_draft(
    negotiation_id: int,
    draft_id: int,
    command: UpdateCandidateDraftCommand,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> CandidateDraftView:
    negotiation = _locked(db, negotiation_id)
    if _already_processed(db, negotiation.id, command.request_id, member.id):
        row = db.get(CandidateDraft, draft_id)
        if row is None or row.negotiation_id != negotiation.id:
            from app.engine.state import not_found

            raise not_found("DRAFT_NOT_FOUND", "候选草稿不存在")
        return _draft_view(row, member)
    row = update_draft(db, negotiation, member, draft_id, command)
    db.commit()
    return _draft_view(row, member)


@router.post(
    "/{negotiation_id}/candidates/publish",
    response_model=PublishCandidatesView,
)
def publish(
    negotiation_id: int,
    command: PublishCandidatesCommand,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> PublishCandidatesView:
    negotiation = _locked(db, negotiation_id)
    if _already_processed(db, negotiation.id, command.request_id, member.id):
        rows = db.scalars(
            select(Candidate).where(
                Candidate.negotiation_id == negotiation.id,
                Candidate.active.is_(True),
            )
        ).all()
        return PublishCandidatesView(
            negotiation_id=negotiation.id,
            candidate_version=negotiation.candidate_version,
            published_candidate_ids=[row.public_id for row in rows],
            status=negotiation.status,
            input_revision=negotiation.input_revision,
        )
    candidates = publish_candidates(db, negotiation, member, command)
    _maybe_start_round(db, negotiation, member)
    db.commit()
    return PublishCandidatesView(
        negotiation_id=negotiation.id,
        candidate_version=negotiation.candidate_version,
        published_candidate_ids=[row.public_id for row in candidates],
        status=negotiation.status,
        input_revision=negotiation.input_revision,
    )


@router.get(
    "/{negotiation_id}/me/conflicts",
    response_model=MyConflictsView,
)
def get_my_conflicts(
    negotiation_id: int,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> MyConflictsView:
    negotiation = require_negotiation(db, negotiation_id)
    rows = build_my_conflicts(db, negotiation, member)
    conflicts: list[MyConflictView] = []
    for row in rows:
        evidence = row.rule_evidence or {}
        issue_keys = list(evidence.get("issue_keys") or [])
        if not issue_keys:
            issue_keys = [
                item
                for item in row.conflict_key.split(":", 1)[0].split("+")
                if item
            ]
        message = {
            "hard": "有与您相关且尚未解决的条件冲突，请选择保持、调整或提出替代。",
            "preference": "您与相关成员存在偏好分歧，请选择保持、调整或提出替代。",
            "ambiguity": "您的需求表达还不够明确，请补充具体值或提出替代。",
        }.get(row.type, "有与您相关且尚未解决的协商事项，请确认处理方式。")
        conflicts.append(
            MyConflictView(
                conflict_id=row.id,
                type=row.type,
                issue_keys=issue_keys,
                status="open" if row.status == "open" else "resolved",
                message=message,
                available_actions=[
                    ConflictAction.KEEP,
                    ConflictAction.OFFER_ADJUSTMENT,
                    ConflictAction.SUGGEST_ALTERNATIVE,
                ],
                my_requirement_ids=my_conflict_requirement_ids(
                    db, negotiation, member, issue_keys
                ),
                alternative_available=bool(evidence.get("alternatives")),
            )
        )
    return MyConflictsView(
        negotiation_id=negotiation.id,
        requirements_version=negotiation.requirements_version,
        input_revision=negotiation.input_revision,
        conflicts=conflicts,
    )


@router.post(
    "/{negotiation_id}/me/conflicts/{conflict_id}/responses",
    response_model=ConflictResponseView,
)
def respond_to_conflict(
    negotiation_id: int,
    conflict_id: int,
    command: ConflictResponseCommand,
    member: Member = Depends(current_member),
    db: Session = Depends(get_db),
) -> ConflictResponseView:
    negotiation = _locked(db, negotiation_id)
    if _already_processed(db, negotiation.id, command.request_id, member.id):
        row = db.get(ConflictRecord, conflict_id)
        if row is None or row.negotiation_id != negotiation.id:
            raise conflict("CONFLICT_NOT_FOUND", "冲突不存在")
        return ConflictResponseView(
            conflict_id=row.id,
            status="open" if row.status == "open" else "resolved",
            input_revision=negotiation.input_revision,
            message="已记录您的选择。",
        )
    row = respond_conflict(db, negotiation, member, conflict_id, command)
    db.commit()
    return ConflictResponseView(
        conflict_id=row.id,
        status="open" if row.status == "open" else "resolved",
        input_revision=negotiation.input_revision,
        message="已记录您的选择。",
    )


@router.post(
    "/{negotiation_id}/me/proposal-feedback",
    response_model=ProposalFeedbackView,
)
def proposal_feedback(
    negotiation_id: int,
    command: ProposalFeedbackCommand,
    member: Member = Depends(current_member),
    client: TextLlmClient = Depends(get_text_llm_client),
    db: Session = Depends(get_db),
) -> ProposalFeedbackView:
    negotiation = _locked(db, negotiation_id)
    if command.expected_input_revision != negotiation.input_revision:
        raise conflict("STALE_INPUT", "输入版本已过期，请刷新后重试")
    existing = db.scalars(
        select(ProposalFeedback).where(
            ProposalFeedback.member_id == member.id,
            ProposalFeedback.request_id == command.request_id,
        )
    ).one_or_none()
    if existing is not None:
        return ProposalFeedbackView(
            feedback_id=existing.id,
            result_version=existing.result_version,
            decision=existing.decision,
            status=existing.status,
            input_revision=negotiation.input_revision,
            duplicate=True,
            revision_suggestion=existing.revision_suggestion,
            revision_source=existing.revision_source,
            degraded=existing.degraded,
            degraded_reason=existing.degraded_reason,
        )

    if (
        command.decision in {"adjust", "reject"}
        and negotiation.active_result_version is not None
        and command.result_version != negotiation.active_result_version
    ):
        raise conflict("RESULT_VERSION_STALE", "该结果版本已不是最新")

    suggestion, suggestion_source, degraded, degraded_reason = (
        build_revision_suggestion(negotiation, command, client)
    )

    if command.decision == "accept":
        from app.engine.confirmation import submit_confirmation

        if command.decision_config_version is None:
            raise conflict("RULE_VERSION_REQUIRED", "接受提案必须携带决策规则版本")
        submit_confirmation(
            db,
            negotiation.id,
            member,
            command.result_version,
            ConfirmResultCommand(
                decision_config_version=command.decision_config_version,
                accept=True,
                reason=command.reason,
            ),
        )
        negotiation = db.get(
            Negotiation, negotiation_id, populate_existing=True
        )
        status = "accepted"
    else:
        revision_count = db.scalar(
            select(func.count(ProposalFeedback.id)).where(
                ProposalFeedback.negotiation_id == negotiation.id,
                ProposalFeedback.member_id == member.id,
                ProposalFeedback.decision.in_(("adjust", "reject")),
            )
        ) or 0
        if revision_count >= 3:
            raise conflict(
                "FEEDBACK_LIMIT_REACHED",
                "您已提交 3 次修订反馈，请直接确认当前提案或联系发起者处理",
            )
        if negotiation.status in {"PRIVATE_CONFIRM", "BEST_EFFORT"}:
            negotiation.status = "ADJUSTING"
            negotiation.decision_config_version += 1
            invalidate_confirmations(
                db, negotiation, reason="proposal_feedback"
            )
        negotiation.active_result_version = None
        member.bottomline_status = "pending"
        negotiation.mediation_phase = "feedback_revising"
        negotiation.input_revision += 1
        status = "recorded"
        append_event(
            db,
            negotiation,
            "PROPOSAL_FEEDBACK_RECORDED",
            {
                "result_version": command.result_version,
                "decision": command.decision,
            },
            actor_member_id=member.id,
            request_id=command.request_id,
        )

    feedback = ProposalFeedback(
        negotiation_id=negotiation.id,
        member_id=member.id,
        result_version=command.result_version,
        decision=command.decision,
        reason=command.reason,
        adjustment_request=dict(command.adjustment_request),
        revision_suggestion=suggestion,
        revision_source=suggestion_source,
        degraded=degraded,
        degraded_reason=degraded_reason,
        share_scope=command.share_scope.value,
        status=status,
        request_id=command.request_id,
    )
    db.add(feedback)
    db.commit()
    return ProposalFeedbackView(
        feedback_id=feedback.id,
        result_version=feedback.result_version,
        decision=feedback.decision,
        status=feedback.status,
        input_revision=negotiation.input_revision,
        duplicate=False,
        revision_suggestion=feedback.revision_suggestion,
        revision_source=feedback.revision_source,
        degraded=feedback.degraded,
        degraded_reason=feedback.degraded_reason,
    )