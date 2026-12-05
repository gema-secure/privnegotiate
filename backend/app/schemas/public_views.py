"""P0 冻结契约：公共投影。禁止出现任何个人答案、理由或效用字段。"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import Field

from app.schemas.commands import NegotiationStatus, ScenarioKey, StrictModel


class PublicAttributeView(StrictModel):
    key: str
    state: Literal["present", "absent", "unknown"]
    source: Literal["import", "manual", "correction"]


class PublicCandidateView(StrictModel):
    candidate_id: str
    name: str
    cost_cents: int
    category: str
    confirmed_attributes: dict[str, str | int | bool] = Field(default_factory=dict)
    attributes: list[PublicAttributeView] = Field(default_factory=list)
    """菜品自身的三态事实，不属于任何成员的个人敏感信息。"""


class PublicConditionView(StrictModel):
    budget_cents: int
    exact_count: int
    round_limit: int
    member_count: int = 3
    category_limits: dict[str, int] = Field(default_factory=dict)
    condition_version: int


class PublicResultView(StrictModel):
    result_version: int
    candidate_version: int = 0
    input_revision: int = 1
    candidate_ids: list[str]
    total_cost_cents: int
    source: Literal["optimal", "feasible", "carried_over"]
    is_baseline: bool
    solver_status: str = ""
    stopping_reason: Literal[
        "TWO_ROUND_STABLE", "ROUND_LIMIT", "NO_NEW_QUESTIONS", "CONTINUE"
    ] | None = None
    optimality_scope: Literal["estimated_preferences"] = "estimated_preferences"
    explanation_code: Literal[
        "OPTIMAL_ESTIMATE", "FEASIBLE_ESTIMATE", "ATTRIBUTE_CONFIRMATION_REQUIRED"
    ] = "FEASIBLE_ESTIMATE"
    absolute_gap: float | None = None
    quantization_bound: float | None = None
    requires_attribute_confirmation: bool = False
    unconfirmed_candidate_ids: list[str] = Field(default_factory=list)
    diff_summary: dict[str, Any] = Field(default_factory=dict)


class MembershipSummary(StrictModel):
    membership_version: int
    frozen: bool
    participating_count: int
    left_count: int
    removed_count: int
    unconfirmed_count: int
    has_recorded_objection: bool
    confirmation_scope: Literal["current_participants"] = "current_participants"


class PublicNegotiationView(StrictModel):
    negotiation_id: int
    title: str
    scenario_key: ScenarioKey = "generic"
    scenario_version: int = 1
    candidate_source: Literal["provided", "elicited", "ai"] = "provided"
    candidate_version: int = 0
    requirements_version: int = 1
    input_revision: int = 1
    mediation_phase: str | None = None
    domain_config: dict[str, str | bool] = Field(default_factory=dict)
    status: NegotiationStatus
    round_no: int
    membership: MembershipSummary | None = None
    conditions: PublicConditionView
    candidates: list[PublicCandidateView]
    recommendation: PublicResultView | None = None
    recommendation_pending_reason: (
        Literal["no_preference_evidence", "collecting", "computing"] | None
    ) = None
    pending_action: Literal[
        "waiting_members", "waiting_confirmation", "waiting_initiator", "none"
    ] = "none"
