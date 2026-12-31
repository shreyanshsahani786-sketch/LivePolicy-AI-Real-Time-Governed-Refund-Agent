import json
import sqlite3
from contextlib import closing
from datetime import datetime, timezone
from pathlib import Path

from .schemas import ClaimRecord, RuleResult

DB_PATH = Path(__file__).resolve().parent / "livepolicy.db"

_ACTION_TO_STATUS = {
    "APPROVE": "APPROVED",
    "REJECT": "REJECTED",
}

_MIGRATION_COLUMNS: tuple[tuple[str, str], ...] = (
    ("risk_score", "INTEGER"),
    ("risk_category", "TEXT"),
    ("ai_explanation", "TEXT"),
    ("recommended_action", "TEXT"),
    ("tokens_used", "INTEGER"),
    ("ai_latency_ms", "REAL"),
)


def _get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def _row_to_claim(row: sqlite3.Row) -> ClaimRecord:
    raw_rules = json.loads(row["rule_results_json"])
    return ClaimRecord(
        claim_id=row["claim_id"],
        created_at=row["created_at"],
        order_id=row["order_id"],
        customer_id=row["customer_id"],
        order_amount_inr=row["order_amount_inr"],
        days_since_delivery=row["days_since_delivery"],
        prior_refunds_30d=row["prior_refunds_30d"],
        has_receipt=bool(row["has_receipt"]),
        reason=row["reason"],
        policy_version=row["policy_version"],
        decision=row["decision"],
        rule_results=[RuleResult.model_validate(item) for item in raw_rules],
        risk_flags=json.loads(row["risk_flags_json"]),
        human_status=row["human_status"],
        human_note=row["human_note"],
        reviewed_at=row["reviewed_at"],
        latency_ms=row["latency_ms"],
        risk_score=row["risk_score"],
        risk_category=row["risk_category"],
        ai_explanation=row["ai_explanation"],
        recommended_action=row["recommended_action"],
        tokens_used=row["tokens_used"],
        ai_latency_ms=row["ai_latency_ms"],
    )


def init_db() -> None:
    """Create the claims table if needed and apply additive column migrations."""
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(_get_connection()) as conn, conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS claims (
                claim_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                order_id TEXT NOT NULL,
                customer_id TEXT NOT NULL,
                order_amount_inr REAL NOT NULL,
                days_since_delivery INTEGER NOT NULL,
                prior_refunds_30d INTEGER NOT NULL,
                has_receipt INTEGER NOT NULL,
                reason TEXT NOT NULL,
                policy_version TEXT NOT NULL,
                decision TEXT NOT NULL,
                rule_results_json TEXT NOT NULL,
                risk_flags_json TEXT NOT NULL,
                human_status TEXT NOT NULL,
                human_note TEXT,
                reviewed_at TEXT,
                latency_ms REAL NOT NULL,
                risk_score INTEGER,
                risk_category TEXT,
                ai_explanation TEXT,
                recommended_action TEXT,
                tokens_used INTEGER,
                ai_latency_ms REAL
            )
            """
        )
        existing_columns = {
            row["name"] for row in conn.execute("PRAGMA table_info(claims)").fetchall()
        }
        for col_name, col_type in _MIGRATION_COLUMNS:
            if col_name not in existing_columns:
                conn.execute(f"ALTER TABLE claims ADD COLUMN {col_name} {col_type}")
        conn.commit()


def save_claim(claim: ClaimRecord) -> ClaimRecord:
    """Insert a claim record into SQLite and return it."""
    rule_results_json = json.dumps([r.model_dump() for r in claim.rule_results])
    risk_flags_json = json.dumps(claim.risk_flags)

    with closing(_get_connection()) as conn, conn:
        conn.execute(
            """
            INSERT INTO claims (
                claim_id,
                created_at,
                order_id,
                customer_id,
                order_amount_inr,
                days_since_delivery,
                prior_refunds_30d,
                has_receipt,
                reason,
                policy_version,
                decision,
                rule_results_json,
                risk_flags_json,
                human_status,
                human_note,
                reviewed_at,
                latency_ms,
                risk_score,
                risk_category,
                ai_explanation,
                recommended_action,
                tokens_used,
                ai_latency_ms
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                claim.claim_id,
                claim.created_at,
                claim.order_id,
                claim.customer_id,
                claim.order_amount_inr,
                claim.days_since_delivery,
                claim.prior_refunds_30d,
                int(claim.has_receipt),
                claim.reason,
                claim.policy_version,
                claim.decision,
                rule_results_json,
                risk_flags_json,
                claim.human_status,
                claim.human_note,
                claim.reviewed_at,
                claim.latency_ms,
                claim.risk_score,
                claim.risk_category,
                claim.ai_explanation,
                claim.recommended_action,
                claim.tokens_used,
                claim.ai_latency_ms,
            ),
        )
        conn.commit()

    return claim


def list_claims(
    decision: str | None = None,
    human_status: str | None = None,
) -> list[ClaimRecord]:
    """List claims with optional parameterized filters, newest first."""
    clauses: list[str] = []
    params: list[str] = []

    if decision is not None:
        clauses.append("decision = ?")
        params.append(decision)
    if human_status is not None:
        clauses.append("human_status = ?")
        params.append(human_status)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    query = f"SELECT * FROM claims {where_sql} ORDER BY created_at DESC, rowid DESC"

    with closing(_get_connection()) as conn:
        rows = conn.execute(query, params).fetchall()

    return [_row_to_claim(row) for row in rows]


def update_human_review(
    claim_id: str,
    action: str,
    note: str = "",
) -> ClaimRecord | None:
    """Apply a human review action to a claim. Returns None if not found."""
    if action not in _ACTION_TO_STATUS:
        raise ValueError(f"Unsupported review action: {action}")

    new_status = _ACTION_TO_STATUS[action]
    reviewed_at = datetime.now(timezone.utc).isoformat()

    with closing(_get_connection()) as conn, conn:
        cursor = conn.execute(
            """
            UPDATE claims
            SET human_status = ?, human_note = ?, reviewed_at = ?
            WHERE claim_id = ?
            """,
            (new_status, note, reviewed_at, claim_id),
        )
        if cursor.rowcount == 0:
            return None
        row = conn.execute(
            "SELECT * FROM claims WHERE claim_id = ?",
            (claim_id,),
        ).fetchone()
        conn.commit()

    return _row_to_claim(row) if row is not None else None
