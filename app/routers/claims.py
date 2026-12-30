from fastapi import APIRouter, Depends, HTTPException, status

from app.auth import get_current_user
from app.db import fetch_all, fetch_one
from app.schemas import ClaimCreate, ClaimOut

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

@router.put("/claims/{claim_id}", response_model=ClaimOut)
def update_claim(claim_id: int, body: ClaimCreate, user=Depends(get_current_user)):
    get_claim_for_user(claim_id, user)
    check_budget_id(body.budget_id)

    row = fetch_one(
        """
        update claims
        set budget_id = %s,
            amount = %s,
            description = %s,
            receipt_url = %s
        where id = %s
        returning id, budget_id, user_id, amount, 
        description, receipt_url, status, submitted_at
        """,
        (body.budget_id, body.amount, body.description, body.receipt_url, claim_id),
    )
    if row is None:
        not_found("claim not found")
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
    existing = fetch_one(
        "select user_id from claims where id = %s",
        (claim_id,),
    )
    if existing is None:
        not_found("claim not found")
    if existing[0] != user["id"]:
        forbidden("not allowed to withdraw this claim")

    row = fetch_one(
        """
        update claims
        set status = 'withdrawn'
        where id = %s and user_id = %s
        returning id, budget_id, user_id, amount, description, receipt_url, status, submitted_at
        """,
        (claim_id, user["id"]),
    )
    if row is None:
        not_found("claim not found")
    return claim_from_row(row)

