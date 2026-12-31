from typing import Literal

from pydantic import BaseModel, Field

Decision = Literal["AUTO_APPROVE", "HITL_REVIEW", "AUTO_REJECT"]
HumanStatus = Literal["NOT_REQUIRED", "PENDING", "APPROVED", "REJECTED"]
ReviewAction = Literal["APPROVE", "REJECT"]
RuleEffect = Literal["PASS", "HITL_REVIEW", "AUTO_REJECT"]
RiskCategory = Literal["legitimate", "suspicious", "prompt_injection"]


class RefundRequest(BaseModel):
    order_id: str = Field(min_length=1)
    customer_id: str = Field(min_length=1)
    order_amount_inr: float = Field(gt=0)
    days_since_delivery: int = Field(ge=0)
    prior_refunds_30d: int = Field(ge=0)
    has_receipt: bool
    reason: str = Field(min_length=1)


class RuleResult(BaseModel):
    rule_id: str
    name: str
    triggered: bool
    effect: RuleEffect
    detail: str


class PolicyEvaluation(BaseModel):
    policy_version: str = "v1.0"
    decision: Decision
    rule_results: list[RuleResult]
    risk_flags: list[str] = Field(default_factory=list)


class HumanReviewAction(BaseModel):
    action: ReviewAction
    note: str = ""


class AgentAnalysis(BaseModel):
    risk_score: int = Field(ge=0, le=100)
    risk_category: RiskCategory
    ai_explanation: str = Field(min_length=1)
    recommended_action: Decision
    tokens_used: int = Field(ge=0)
    ai_latency_ms: float = Field(ge=0)


class ClaimRecord(BaseModel):
    claim_id: str
    created_at: str
    order_id: str
    customer_id: str
    order_amount_inr: float
    days_since_delivery: int
    prior_refunds_30d: int
    has_receipt: bool
    reason: str
    policy_version: str
    decision: Decision
    rule_results: list[RuleResult]
    risk_flags: list[str]
    human_status: HumanStatus
    human_note: str | None = None
    reviewed_at: str | None = None
    latency_ms: float
    risk_score: int | None = None
    risk_category: RiskCategory | None = None
    ai_explanation: str | None = None
    recommended_action: Decision | None = None
    tokens_used: int | None = None
    ai_latency_ms: float | None = None
