from decimal import Decimal
import re
from fastapi import HTTPException, status

from app.db import fetch_all, fetch_one, get_connection
from app.schemas import BudgetSummaryRow, ClaimOut


def _validate_period(period: str) -> None:
    if re.fullmatch(r"\d{4}-\d{2}", period) is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="period must be in YYYY-YY format",
        )
    start_year = int(period[:4])
    end_yy = int(period[5:])
    if end_yy != (start_year + 1) % 100:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="period must span consecutive years (e.g. 2026-27)",
        )


# Return per-fund budget allocation, approved/paid spend ("realisation"), and remaining balance for a period
def get_budget_summary(period: str):
    _validate_period(period)

    # Aggregate only approved/paid claims; left join keeps budgets with zero claims
    rows = fetch_all(
        """
        select funds.id,
               funds.name,
               funds.category,
               budgets.allocated_amount,
               sum(claims.amount)
        from budgets
        join funds on funds.id = budgets.fund_id
        left join claims
               on claims.budget_id = budgets.id
              and claims.status in ('approved', 'paid')
        where budgets.period = %s
        group by budgets.id, funds.id, funds.name, funds.category,
                 budgets.allocated_amount
        order by funds.category, funds.name
        """,
        (period,),
    )

    result = []
    for row in rows:
        allocated = row[3]
        realisation = row[4] or Decimal("0")
        remaining = allocated - realisation
        result.append(
            BudgetSummaryRow(
                fund_id=row[0],
                fund_name=row[1],
                category=row[2],
                allocated_amount=allocated,
                realisation=realisation,
                remaining=remaining,
            )
        )
    return result


# Validate permissions + state machine, update claim status atomically, write audit log, and return updated claim
def transition_claim_status(claim_id: int, target_status: str, user: dict):
    allowed_transitions = {
        "submitted": {"approved", "rejected", "withdrawn"},
        "approved": {"paid"},
    }
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute(
            """
            select user_id, status
            from claims
            where id = %s
            for update
            """,
            (claim_id,),
        )
        existing = cur.fetchone()
        if existing is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="claim not found",
            )
        owner_id, previous_status = existing

        # Members can only withdraw their own claims; only treasurers can approve/reject/pay
        if target_status == "withdrawn":
            if owner_id != user["id"]:
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="not allowed to withdraw this claim",
                )
        elif user["role"] != "treasurer":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="only treasurers can record claim outcomes",
            )

        # Reject transitions outside the allowed state map
        if target_status not in allowed_transitions.get(previous_status, set()):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="invalid claim status transition",
            )

        # Row is already locked via FOR UPDATE, so update directly
        cur.execute(
            """
            update claims
            set status = %s
            where id = %s
            """,
            (target_status, claim_id),
        )

        # Record who changed the status and from/to which state
        cur.execute(
            """
            insert into claim_audit_log
                (claim_id, previous_status, new_status, actor_user_id)
            values (%s, %s, %s, %s)
            """,
            (claim_id, previous_status, target_status, user["id"]),
        )

        # Re-read joined claim + submitter name to match the ClaimOut schema
        cur.execute(
            """
            select claims.id, claims.budget_id, claims.user_id, claims.amount,
                   claims.description, claims.receipt_url, claims.status,
                   claims.submitted_at, users.name
            from claims
            join users on users.id = claims.user_id
            where claims.id = %s
            """,
            (claim_id,),
        )
        row = cur.fetchone()
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="claim not found",
            )
        return ClaimOut(
            id=row[0],
            budget_id=row[1],
            user_id=row[2],
            amount=row[3],
            description=row[4],
            receipt_url=row[5],
            status=row[6],
            submitted_at=row[7],
            user_name=row[8],
        )


# Return chronological status-change history for a claim after checking ownership/role
def get_claim_audit_history(claim_id: int, user: dict):
    claim = fetch_one("select user_id from claims where id = %s", (claim_id,))
    if claim is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="claim not found",
        )
    # Regular members can only view audit history for claims they submitted
    if user["role"] == "member" and claim[0] != user["id"]:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="not allowed to access this claim",
        )
    rows = fetch_all(
        """
        select claim_audit_log.claim_id,
               claim_audit_log.previous_status,
               claim_audit_log.new_status,
               claim_audit_log.actor_user_id,
               users.name,
               claim_audit_log.changed_at
        from claim_audit_log
        join users on users.id = claim_audit_log.actor_user_id
        where claim_audit_log.claim_id = %s
        order by claim_audit_log.changed_at, claim_audit_log.id
        """,
        (claim_id,),
    )
    return [
        {
            "claim_id": row[0],
            "previous_status": row[1],
            "new_status": row[2],
            "actor_user_id": row[3],
            "actor_name": row[4],
            "changed_at": row[5],
        }
        for row in rows
    ]