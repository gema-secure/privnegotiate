"""候选草稿与发布：草稿先共享再发布，发布后生成新的候选版本。"""

from __future__ import annotations

import json
import logging
import re
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.engine.events import append_event
from app.engine.state import conflict, forbidden, invalid, not_found
from app.llm.maas_client import LlmUnavailable, TextLlmClient
from app.models.business import (
    Candidate,
    CandidateDraft,
    Member,
    Negotiation,
    QuestionAnswer,
    QuestionBatch,
    Requirement,
)
from app.schemas.commands import (
    CandidateDraftInput,
    CreateCandidateDraftsCommand,
    UpdateCandidateDraftCommand,
)

logger = logging.getLogger(__name__)

_GENERATION_SYSTEM_PROMPT = (
    "你是协商应用的候选生成助手。只依据给定的公共场景与已授权共享需求，"
    "生成可核实的候选草稿，不得读取或推测任何私密原文。只输出 JSON，不要解释。"
    "必须遵循 scenario_rules；除非确实无法生成，否则不得返回空数组。"
    "格式：{\"candidates\":[{\"name\":\"...\",\"attributes\":{},"
    "\"cost_cents\":0|null,\"cost_status\":\"known|free|unknown\","
    "\"source_note\":\"...\"}]}。不确定的价格或营业信息标为 unknown。"
)

_SCENARIO_GENERATION_RULES = {
    "dorm": (
        "生成 3–6 份完整寝室协议草案。每份 attributes 必须包含整数分钟字段："
        "quiet_after（安静开始）、main_light_off_at（主灯关闭）、"
        "headphones_required_after（开始使用耳机），均从约定日 18:00 起算；"
        "费用为 0 且 cost_status=free。协议应覆盖不同作息强度。"
    ),
    "travel": (
        "生成 4–8 个可核实的旅游活动候选。attributes 包含 intensity、indoor、location；"
        "价格或营业信息无法核实时 cost_status=unknown、cost_cents=null。"
    ),
    "dining": (
        "生成 8–13 个菜品候选。attributes 可包含辣度、荤素、忌口标签；"
        "价格必须为整数分。"
    ),
}

PUBLISHABLE_STATUSES = {
    "PREPARING",
    "COLLECTING_BOTTOMLINE",
    "INFEASIBLE",
    "ADJUSTING",
    "RETRY_OR_REVIEW",
}


def _dorm_drafts() -> list[CandidateDraftInput]:
    return [
        CandidateDraftInput(
            name="协议 A：23:00 后安静、耳机交流、主灯关闭后保留台灯",
            attributes={
                "quiet_after": 300,
                "main_light_off_at": 330,
                "headphones_required_after": 300,
                "late_activity_allowed": False,
            },
            cost_cents=0,
            cost_status="free",
            source="template",
            source_note="模板协议草案，需成员确认",
        ),
        CandidateDraftInput(
            name="协议 B：23:30 后安静、00:00 关闭主灯、耳机交流",
            attributes={
                "quiet_after": 330,
                "main_light_off_at": 360,
                "headphones_required_after": 330,
                "late_activity_allowed": True,
            },
            cost_cents=0,
            cost_status="free",
            source="template",
            source_note="模板协议草案，需成员确认",
        ),
        CandidateDraftInput(
            name="协议 C：22:30 后安静、23:00 关闭主灯、耳机交流",
            attributes={
                "quiet_after": 270,
                "main_light_off_at": 300,
                "headphones_required_after": 270,
                "late_activity_allowed": False,
            },
            cost_cents=0,
            cost_status="free",
            source="template",
            source_note="模板协议草案，需成员确认",
        ),
    ]


def _travel_drafts() -> list[CandidateDraftInput]:
    return [
        CandidateDraftInput(
            name="山地徒步",
            attributes={"intensity": "high", "indoor": False, "location": "待核实"},
            cost_cents=9000,
            cost_status="known",
            source="template",
            source_note="模板活动草案，价格与营业信息待核实",
        ),
        CandidateDraftInput(
            name="主题乐园",
            attributes={"intensity": "high", "indoor": False, "location": "待核实"},
            cost_cents=24000,
            cost_status="known",
            source="template",
            source_note="模板活动草案，价格与营业信息待核实",
        ),
        CandidateDraftInput(
            name="城市博物馆",
            attributes={"intensity": "low", "indoor": True, "location": "市区"},
            cost_cents=0,
            cost_status="free",
            source="template",
            source_note="模板活动草案，需核实开放时间",
        ),
        CandidateDraftInput(
            name="古镇夜游",
            attributes={"intensity": "low", "indoor": False, "location": "待核实"},
            cost_cents=None,
            cost_status="unknown",
            source="template",
            source_note="模板活动草案，费用待核实",
        ),
    ]


def _extract_json(text: str):
    cleaned = re.sub(r"^```(?:json)?\s*", "", text.strip())
    cleaned = re.sub(r"\s*```$", "", cleaned)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(cleaned[start : end + 1])
            except json.JSONDecodeError:
                pass
    return None


def _generate_with_llm(
    db: Session,
    negotiation: Negotiation,
    client: TextLlmClient,
    context: dict | None,
) -> list[CandidateDraftInput] | None:
    shared = db.scalars(
        select(Requirement).where(
            Requirement.negotiation_id == negotiation.id,
            Requirement.share_scope == "shared",
            Requirement.status == "confirmed",
        )
    ).all()
    public_tags = [
        {
            "issue_key": row.issue_key,
            "operator": row.operator,
            "value": row.value,
        }
        for row in shared
    ]
    try:
        output = client.chat(
            _GENERATION_SYSTEM_PROMPT,
            json.dumps(
                {
                    "scenario": negotiation.scenario_key,
                    "scenario_rules": _SCENARIO_GENERATION_RULES.get(
                        negotiation.scenario_key, ""
                    ),
                    "shared_requirements": public_tags,
                    "public_context": context or {},
                },
                ensure_ascii=False,
            ),
            max_tokens=900,
        )
    except LlmUnavailable:
        return None
    document = _extract_json(output)
    raw_items = document.get("candidates") if isinstance(document, dict) else None
    if not isinstance(raw_items, list):
        return None
    result: list[CandidateDraftInput] = []
    for raw in raw_items:
        if not isinstance(raw, dict):
            continue
        try:
            result.append(
                CandidateDraftInput(
                    name=raw.get("name"),
                    attributes=raw.get("attributes") or {},
                    cost_cents=raw.get("cost_cents"),
                    cost_status=raw.get("cost_status", "unknown"),
                    source="ai",
                    source_note=raw.get("source_note") or "模型生成，需成员核实",
                    shared=False,
                )
            )
        except (ValueError, TypeError):
            logger.info("candidate generation skipped invalid item")
    return result or None


def generate_drafts(
    negotiation: Negotiation,
    *,
    client: TextLlmClient | None = None,
    db: Session | None = None,
    context: dict | None = None,
) -> list[CandidateDraftInput]:
    if client is not None and client.enabled and db is not None:
        generated = _generate_with_llm(db, negotiation, client, context)
        if generated:
            return generated
    if negotiation.scenario_key == "dorm":
        return _dorm_drafts()
    if negotiation.scenario_key == "travel":
        return _travel_drafts()
    raise invalid("GENERATION_UNSUPPORTED", "该场景不支持自动生成候选，请手工添加")


def create_drafts(
    db: Session,
    negotiation: Negotiation,
    member: Member,
    command: CreateCandidateDraftsCommand,
    *,
    client: TextLlmClient | None = None,
) -> list[CandidateDraft]:
    if command.expected_input_revision != negotiation.input_revision:
        raise conflict("STALE_INPUT", "输入版本已过期，请刷新后重试")
    items = list(command.drafts)
    manual_count = len(items)
    generated = False
    if command.generate:
        items.extend(
            generate_drafts(
                negotiation,
                client=client,
                db=db,
                context=dict(command.context or {}),
            )
        )
        generated = True
    if not items:
        raise invalid("DRAFT_EMPTY", "请至少提供一份候选草稿或请求生成")
    rows: list[CandidateDraft] = []
    for index, item in enumerate(items):
        is_generated = index >= manual_count
        degraded = is_generated and item.source != "ai"
        row = CandidateDraft(
            negotiation_id=negotiation.id,
            created_by_member_id=member.id,
            name=item.name,
            scenario_key=negotiation.scenario_key,
            attributes=dict(item.attributes),
            cost_cents=item.cost_cents,
            cost_status=item.cost_status,
            source=item.source,
            source_note=item.source_note,
            requires_confirmation=True,
            degraded=degraded,
            degraded_reason="template_fallback" if degraded else None,
            trace_id=uuid.uuid4().hex if is_generated else None,
            shared=item.shared or (is_generated and member.role == "initiator"),
            status="draft",
        )
        db.add(row)
        rows.append(row)
    negotiation.input_revision += 1
    append_event(
        db,
        negotiation,
        "CANDIDATE_DRAFTS_CREATED",
        {"count": len(rows), "generated": generated},
        actor_member_id=member.id,
        request_id=getattr(command, "request_id", None),
    )
    db.flush()
    return rows


def update_draft(
    db: Session,
    negotiation: Negotiation,
    member: Member,
    draft_id: int,
    command: UpdateCandidateDraftCommand,
) -> CandidateDraft:
    if command.expected_input_revision != negotiation.input_revision:
        raise conflict("STALE_INPUT", "输入版本已过期，请刷新后重试")
    row = db.get(CandidateDraft, draft_id)
    if row is None or row.negotiation_id != negotiation.id:
        raise not_found("DRAFT_NOT_FOUND", "候选草稿不存在")
    if row.created_by_member_id != member.id:
        raise forbidden("DRAFT_NOT_MINE", "只能修改本人创建的候选草稿")
    if row.status != "draft":
        raise conflict("DRAFT_NOT_EDITABLE", "已发布或已废弃的草稿不能修改")

    fields = command.model_fields_set
    if "name" in fields and command.name is not None:
        row.name = command.name
    if "attributes" in fields and command.attributes is not None:
        row.attributes = dict(command.attributes)
    if "source_note" in fields:
        row.source_note = command.source_note
    if "shared" in fields and command.shared is not None:
        row.shared = command.shared
    if "requires_confirmation" in fields:
        if row.source == "ai" and command.requires_confirmation is False:
            raise invalid("AI_DRAFT_CONFIRMATION_REQUIRED", "AI 草稿必须保留待确认状态")
        if command.requires_confirmation is not None:
            row.requires_confirmation = command.requires_confirmation

    cost_cents = (
        command.cost_cents if "cost_cents" in fields else row.cost_cents
    )
    if "cost_status" in fields:
        cost_status = command.cost_status
    elif "cost_cents" in fields and command.cost_cents is not None:
        cost_status = "known"
    else:
        cost_status = row.cost_status
    if cost_status == "free":
        if cost_cents not in (None, 0):
            raise invalid("COST_STATUS_INVALID", "免费项目的费用只能为 0")
        cost_cents = 0
    elif cost_status == "known":
        if cost_cents is None:
            raise invalid("FACT_INCOMPLETE", "已核实费用必须提供金额")
    elif cost_status == "unknown":
        cost_cents = None
    row.cost_cents = cost_cents
    row.cost_status = cost_status

    negotiation.input_revision += 1
    append_event(
        db,
        negotiation,
        "CANDIDATE_DRAFT_UPDATED",
        {
            "draft_id": row.id,
            "shared": row.shared,
            "cost_status": row.cost_status,
        },
        actor_member_id=member.id,
        request_id=command.request_id,
    )
    db.flush()
    return row


def list_drafts(db: Session, negotiation: Negotiation, member: Member) -> list[CandidateDraft]:
    rows = db.scalars(
        select(CandidateDraft)
        .where(
            CandidateDraft.negotiation_id == negotiation.id,
            CandidateDraft.status != "discarded",
        )
        .order_by(CandidateDraft.id)
    ).all()
    return [
        row
        for row in rows
        if row.created_by_member_id == member.id or row.shared
    ]


def publish_candidates(
    db: Session, negotiation: Negotiation, member: Member, command
) -> list[Candidate]:
    if member.role != "initiator":
        raise forbidden("INITIATOR_ONLY", "只有发起者可以发布候选")
    if command.expected_input_revision != negotiation.input_revision:
        raise conflict("STALE_INPUT", "输入版本已过期，请刷新后重试")
    if negotiation.status not in PUBLISHABLE_STATUSES:
        raise conflict("CANDIDATES_LOCKED", f"当前状态 {negotiation.status} 不能发布候选")
    drafts = db.scalars(
        select(CandidateDraft).where(
            CandidateDraft.negotiation_id == negotiation.id,
            CandidateDraft.id.in_(command.draft_ids),
        )
    ).all()
    if len(drafts) != len(set(command.draft_ids)):
        raise not_found("DRAFT_NOT_FOUND", "候选草稿不存在")
    if len(drafts) < 2:
        raise invalid("CANDIDATES_TOO_FEW", "正式发布至少需要 2 个候选")
    for draft in drafts:
        if not draft.shared:
            raise conflict("DRAFT_NOT_SHARED", "只能发布已共享的候选草稿")
        if draft.status != "draft":
            raise conflict("DRAFT_ALREADY_PUBLISHED", "候选草稿已经发布")
        if draft.cost_status == "unknown":
            raise conflict("FACT_UNCONFIRMED", "候选费用待核实，不能正式发布")

    republish = negotiation.candidate_version > 0
    if republish:
        db.execute(
            update(Candidate)
            .where(
                Candidate.negotiation_id == negotiation.id,
                Candidate.active.is_(True),
            )
            .values(active=False)
        )
        now = datetime.now(timezone.utc)
        batches = db.scalars(
            select(QuestionBatch).where(
                QuestionBatch.negotiation_id == negotiation.id,
                QuestionBatch.status == "issued",
            )
        ).all()
        for batch in batches:
            batch.status = "invalidated"
        answers = db.scalars(
            select(QuestionAnswer).where(
                QuestionAnswer.negotiation_id == negotiation.id,
                QuestionAnswer.invalidated_at.is_(None),
            )
        ).all()
        for answer in answers:
            answer.invalidated_at = now
        negotiation.active_result_version = None
        negotiation.decision_config_version += 1

    next_version = negotiation.candidate_version + 1
    created: list[Candidate] = []
    for draft in drafts:
        candidate = Candidate(
            negotiation_id=negotiation.id,
            public_id=f"d{draft.id:03d}",
            name=draft.name,
            cost_cents=draft.cost_cents or 0,
            category="protocol" if negotiation.scenario_key == "dorm" else "activity",
            confirmed_attributes=dict(draft.attributes or {}),
            metadata_version=next_version,
            active=True,
        )
        db.add(candidate)
        created.append(candidate)
        draft.status = "published"
    negotiation.candidate_version = next_version
    if negotiation.status == "PREPARING":
        negotiation.status = "COLLECTING_BOTTOMLINE"
    negotiation.input_revision += 1
    db.flush()
    from app.engine.requirement_projection import project_all_requirements

    project_all_requirements(db, negotiation)
    append_event(
        db,
        negotiation,
        "CANDIDATES_PUBLISHED",
        {
            "candidate_version": next_version,
            "published_count": len(created),
            "republished": republish,
        },
        actor_member_id=member.id,
        request_id=getattr(command, "request_id", None),
    )
    db.flush()
    return created