from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_current_user, require_exec_or_treasurer
from app.db import fetch_all, fetch_one
from app.schemas import (
    BudgetSummaryRow,
    ClaimAuditOut,
    ClaimCreate,
    ClaimOut,
    ClaimStatusUpdate,
)
from app.services import get_budget_summary, transition_claim_status, get_claim_audit_history


router = APIRouter()


def not_found(detail):
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail,
    )


def forbidden(detail):
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail=detail,
    )


def claim_from_row(row):
    return {
        "id": row[0],
        "budget_id": row[1],
        "user_id": row[2],
        "amount": row[3],
        "description": row[4],
        "receipt_url": row[5],
        "status": row[6],
        "submitted_at": row[7],
        "user_name": row[8] if len(row) > 8 else None,
    }


def get_claim_for_user(claim_id, user):
    row = fetch_one(
        """
        select id, budget_id, user_id, amount,
               description, receipt_url, status, submitted_at
        from claims
        where id = %s
        """,
        (claim_id,),
    )
    if row is None:
        not_found("claim not found")
    if user["role"] == "member" and row[2] != user["id"]:
        forbidden("not allowed to access this claim")
    return row


def check_budget_id(budget_id):
    budget = fetch_one(
        "select id from budgets where id = %s",
        (budget_id,),
    )
    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="budget not found",
        )


@router.get("/funds")
def list_funds():
    rows = fetch_all(
        """
        select id, name, category
        from funds
        order by id
        """
    )
    return [
        {"id": row[0], "name": row[1], "category": row[2]}
        for row in rows
    ]


@router.get("/budgets")
def list_budgets():
    rows = fetch_all(
        """
        select budgets.id, funds.name, budgets.period
        from budgets
        join funds on funds.id = budgets.fund_id
        order by budgets.id
        """
    )
    return [
        {"id": row[0], "fund_name": row[1], "period": row[2]}
        for row in rows
    ]


@router.get("/budgets/summary", response_model=list[BudgetSummaryRow])
def budget_summary(
    period: str,
    _user=Depends(require_exec_or_treasurer),
):
    return get_budget_summary(period)


@router.get("/claims", response_model=list[ClaimOut])
def list_claims(user=Depends(get_current_user)):
    if user["role"] in ("exec", "treasurer"):
        rows = fetch_all(
            """
            select claims.id, claims.budget_id, claims.user_id, claims.amount,
                   claims.description, claims.receipt_url, claims.status,
                   claims.submitted_at, users.name
            from claims
            join users on users.id = claims.user_id
            order by claims.id
            """
        )
    else:
        rows = fetch_all(
            """
            select claims.id, claims.budget_id, claims.user_id, claims.amount,
                   claims.description, claims.receipt_url, claims.status,
                   claims.submitted_at, users.name
            from claims
            join users on users.id = claims.user_id
            where claims.user_id = %s
            order by claims.id
            """,
            (user["id"],),
        )
    return [claim_from_row(row) for row in rows]


@router.get("/claims/{claim_id}", response_model=ClaimOut)
def get_claim(claim_id: int, user=Depends(get_current_user)):
    return claim_from_row(get_claim_for_user(claim_id, user))


@router.get(
    "/claims/{claim_id}/audit",
    response_model=list[ClaimAuditOut],
)
def get_claim_audit(claim_id: int, user=Depends(get_current_user)):
    return get_claim_audit_history(claim_id, user)

@router.put("/claims/{claim_id}", response_model=ClaimOut)
def update_claim(claim_id: int, body: ClaimCreate, user=Depends(get_current_user)):
    existing = fetch_one(
        "select user_id, status from claims where id = %s",
        (claim_id,),
    )
    if existing is None:
        not_found("claim not found")
    if existing[0] != user["id"]:
        forbidden("not allowed to edit this claim")
    if existing[1] != "submitted":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="only submitted claims can be edited",
        )

    check_budget_id(body.budget_id)
    row = fetch_one(
        """
        update claims
        set budget_id = %s,
            amount = %s,
            description = %s,
            receipt_url = %s
        where id = %s
          and user_id = %s
          and status = 'submitted'
        returning id, budget_id, user_id, amount,
                  description, receipt_url, status, submitted_at
        """,
        (
            body.budget_id,
            body.amount,
            body.description,
            body.receipt_url,
            claim_id,
            user["id"],
        ),
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="claim changed; reload and try again",
        )
    return claim_from_row(row)


@router.post("/claims", response_model=ClaimOut)
def create_claim(body: ClaimCreate, user=Depends(get_current_user)):
    check_budget_id(body.budget_id)

    row = fetch_one(
        """
        insert into claims (budget_id, user_id, amount, description, receipt_url)
        values (%s, %s, %s, %s, %s)
        returning id, budget_id, user_id, amount,
                  description, receipt_url, status, submitted_at
        """,
        (body.budget_id, user["id"], body.amount, body.description, body.receipt_url),
    )
    return claim_from_row(row)


@router.post("/claims/{claim_id}/withdraw", response_model=ClaimOut)
def withdraw_claim(claim_id: int, user=Depends(get_current_user)):
    return transition_claim_status(claim_id, "withdrawn", user)


@router.patch("/claims/{claim_id}/status", response_model=ClaimOut)
def record_claim_outcome(
    claim_id: int,
    body: ClaimStatusUpdate,
    user=Depends(get_current_user),
):
    return transition_claim_status(claim_id, body.status, user)