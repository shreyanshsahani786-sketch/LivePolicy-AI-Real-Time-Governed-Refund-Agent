import os
import time
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware

from .agent import (
    AgentConfigurationError,
    AgentInvocationError,
    analyze_claim,
    apply_safety_guardrails,
)
from .db import init_db, list_claims, save_claim, update_human_review
from .policy import POLICY_VERSION, evaluate_policy
from .schemas import (
    ClaimRecord,
    Decision,
    HumanReviewAction,
    HumanStatus,
    RefundRequest,
)

load_dotenv(Path(__file__).resolve().parents[1] / ".env")


@asynccontextmanager
async def lifespan(_: FastAPI):
    init_db()
    yield


def _parse_cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "*").strip()
    if not raw or raw == "*":
        return ["*"]
    origins = [origin.strip() for origin in raw.split(",") if origin.strip()]
    return origins or ["*"]


app = FastAPI(title="LivePolicy AI", version="0.2.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=_parse_cors_origins(),
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/health")
def health_check() -> dict[str, str]:
    return {"status": "ok", "policy_version": POLICY_VERSION}


@app.post("/claims", response_model=ClaimRecord, status_code=status.HTTP_201_CREATED)
def create_claim(req: RefundRequest) -> ClaimRecord:
    start = time.perf_counter()
    evaluation = evaluate_policy(req)

    try:
        analysis = analyze_claim(req, evaluation)
    except (AgentConfigurationError, AgentInvocationError) as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(exc),
        ) from exc

    final_decision, risk_flags = apply_safety_guardrails(evaluation, analysis)
    latency_ms = round((time.perf_counter() - start) * 1000, 3)

    human_status: HumanStatus = (
        "PENDING" if final_decision == "HITL_REVIEW" else "NOT_REQUIRED"
    )
    claim = ClaimRecord(
        claim_id=str(uuid.uuid4()),
        created_at=datetime.now(timezone.utc).isoformat(),
        order_id=req.order_id,
        customer_id=req.customer_id,
        order_amount_inr=req.order_amount_inr,
        days_since_delivery=req.days_since_delivery,
        prior_refunds_30d=req.prior_refunds_30d,
        has_receipt=req.has_receipt,
        reason=req.reason,
        policy_version=evaluation.policy_version,
        decision=final_decision,
        rule_results=evaluation.rule_results,
        risk_flags=risk_flags,
        human_status=human_status,
        latency_ms=latency_ms,
        risk_score=analysis.risk_score,
        risk_category=analysis.risk_category,
        ai_explanation=analysis.ai_explanation,
        recommended_action=analysis.recommended_action,
        tokens_used=analysis.tokens_used,
        ai_latency_ms=analysis.ai_latency_ms,
    )
    return save_claim(claim)


@app.get("/claims", response_model=list[ClaimRecord])
def get_claims(
    decision: Decision | None = None,
    human_status: HumanStatus | None = None,
) -> list[ClaimRecord]:
    return list_claims(decision=decision, human_status=human_status)


@app.post("/claims/{claim_id}/review", response_model=ClaimRecord)
def review_claim(claim_id: str, review: HumanReviewAction) -> ClaimRecord:
    updated = update_human_review(claim_id, review.action, review.note)
    if updated is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Claim {claim_id} not found",
        )
    return updated
