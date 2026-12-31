from .schemas import Decision, PolicyEvaluation, RefundRequest, RuleResult

POLICY_VERSION = "v1.0"


def evaluate_policy(req: RefundRequest) -> PolicyEvaluation:
    """Evaluate a refund request against 4 deterministic policy rules."""
    rule_results: list[RuleResult] = []
    risk_flags: list[str] = []

    # Rule 1: Return window > 30 days -> AUTO_REJECT
    return_window_exceeded = req.days_since_delivery > 30
    if return_window_exceeded:
        risk_flags.append("RETURN_WINDOW_EXCEEDED")
    rule_results.append(
        RuleResult(
            rule_id="RETURN_WINDOW_30D",
            name="30-day return window",
            triggered=return_window_exceeded,
            effect="AUTO_REJECT" if return_window_exceeded else "PASS",
            detail=(
                f"days_since_delivery={req.days_since_delivery} exceeds 30 days"
                if return_window_exceeded
                else f"days_since_delivery={req.days_since_delivery} is within 30 days"
            ),
        )
    )

    # Rule 2: order_amount_inr > 5000 -> HITL_REVIEW
    high_order_amount = req.order_amount_inr > 5000
    if high_order_amount:
        risk_flags.append("HIGH_VALUE_ORDER")
    rule_results.append(
        RuleResult(
            rule_id="HIGH_ORDER_AMOUNT",
            name="High order amount threshold (INR 5,000)",
            triggered=high_order_amount,
            effect="HITL_REVIEW" if high_order_amount else "PASS",
            detail=(
                f"order_amount_inr={req.order_amount_inr} exceeds INR 5000"
                if high_order_amount
                else f"order_amount_inr={req.order_amount_inr} is within INR 5000"
            ),
        )
    )

    # Rule 3: prior_refunds_30d >= 2 -> HITL_REVIEW
    repeat_refunds = req.prior_refunds_30d >= 2
    if repeat_refunds:
        risk_flags.append("FREQUENT_REFUNDS_30D")
    rule_results.append(
        RuleResult(
            rule_id="REPEAT_REFUNDS_30D",
            name="Prior refunds in last 30 days",
            triggered=repeat_refunds,
            effect="HITL_REVIEW" if repeat_refunds else "PASS",
            detail=(
                f"prior_refunds_30d={req.prior_refunds_30d} is >= 2"
                if repeat_refunds
                else f"prior_refunds_30d={req.prior_refunds_30d} is below 2"
            ),
        )
    )

    # Rule 4: has_receipt == False -> HITL_REVIEW
    missing_receipt = not req.has_receipt
    if missing_receipt:
        risk_flags.append("MISSING_RECEIPT")
    rule_results.append(
        RuleResult(
            rule_id="MISSING_RECEIPT",
            name="Receipt required",
            triggered=missing_receipt,
            effect="HITL_REVIEW" if missing_receipt else "PASS",
            detail="Receipt is missing" if missing_receipt else "Receipt is provided",
        )
    )

    # Precedence: AUTO_REJECT > HITL_REVIEW > AUTO_APPROVE
    effects = {rule.effect for rule in rule_results}
    decision: Decision
    if "AUTO_REJECT" in effects:
        decision = "AUTO_REJECT"
    elif "HITL_REVIEW" in effects:
        decision = "HITL_REVIEW"
    else:
        decision = "AUTO_APPROVE"

    return PolicyEvaluation(
        policy_version=POLICY_VERSION,
        decision=decision,
        rule_results=rule_results,
        risk_flags=risk_flags,
    )
