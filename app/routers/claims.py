from fastapi import APIRouter, HTTPException, status, Depends
from app.db import fetch_all, fetch_one
from app.schemas import ClaimCreate
from app.auth import get_current_user

router = APIRouter()

def not_found(detail):
    raise HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail=detail,
    )

def claim_from_row(row):
    return {
        "id": row[0],
        "budget_id": row[1],
        "amount": row[2],
        "description": row[3],
        "receipt_url": row[4],
        "submitted_at": row[5],
    }

def check_budget_id(budget_id):
    budget = fetch_one(
        """
        select id
        from budgets
        where id = %s
        """,
        (budget_id,),
    )
    if budget is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="budget not found",
        )

# GET /funds
@router.get("/funds")
def list_funds():
    rows = fetch_all(
        """
        select id, name, category
        from funds
        order by id
        """
    )
    funds = []
    for row in rows:
        funds.append({
            "id": row[0],
            "name": row[1],
            "category": row[2],
        })
    return funds

# GET /claims
@router.get("/claims")
def list_claims():
    rows = fetch_all(
        """
        select id, budget_id, amount, description, receipt_url, submitted_at
        from claims
        order by id
        """
    )
    claims = []
    for row in rows:
        claims.append(claim_from_row(row))
    return claims

# GET /claims/{claim_id}
@router.get("/claims/{claim_id}")
def get_claim(claim_id: int):
    row = fetch_one(
        """
        select id, budget_id, amount, description, receipt_url, submitted_at
        from claims
        where id = %s
        """,
        (claim_id,),
    )
    if row is None:
        not_found("claim not found")
    return claim_from_row(row)

# PUT /claims/{claim_id}
@router.put("/claims/{claim_id}")
def update_claim(claim_id: int, body: ClaimCreate):
    check_budget_id(body.budget_id)
    row = fetch_one(
        """
        update claims
        set budget_id = %s,
            amount = %s,
            description = %s,
            receipt_url = %s
        where id = %s
        returning id, budget_id, amount, description, receipt_url, submitted_at
        """,
        (body.budget_id, body.amount, body.description, body.receipt_url, claim_id),
    )
    if row is None:
        not_found("claim not found")
    return claim_from_row(row)

# POST /claims
@router.post("/claims")
def create_claim(body: ClaimCreate):
    check_budget_id(body.budget_id)
    row = fetch_one(
        """
        insert into claims (budget_id, amount, description, receipt_url)
        values (%s, %s, %s, %s)
        returning id, budget_id, amount, description, receipt_url, submitted_at
        """,
        (body.budget_id, body.amount, body.description, body.receipt_url),
    )
    return claim_from_row(row)

# DELETE /claims/{claim_id}
@router.delete("/claims/{claim_id}")
def delete_claim(claim_id: int):
    row = fetch_one(
        """
        delete from claims
        where id = %s
        returning id
        """,
        (claim_id,),
    )
    if row is None: # nothing deleted
        not_found("claim not found")
    return {"id": row[0]}