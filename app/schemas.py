from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field
from typing import Literal

class ClaimStatusUpdate(BaseModel):
    status: Literal["approved", "rejected", "paid"]

# POST /claims
# PUT /claims/{claim_id}
class ClaimCreate(BaseModel):
    budget_id: int
    amount: Decimal = Field(gt=0)
    description: str
    receipt_url: str

# PATCH /claims/{claim_id}
class ClaimUpdate(BaseModel):
    budget_id: int | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    description: str | None = None
    receipt_url: str | None = None

class ClaimOut(BaseModel):
    id: int
    budget_id: int
    user_id: int
    amount: Decimal
    description: str
    receipt_url: str
    status: str
    submitted_at: datetime
    user_name: str | None = None

class SignupIn(BaseModel):
    name: str = Field(min_length=1)
    email: str
    password: str
    role: str | None = None

class UserOut(BaseModel):
    id: int
    name: str
    email: str
    role: str

# POST /auth/login
class LoginIn(BaseModel):
    email: str
    password: str

class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"

#v3
class BudgetSummaryRow(BaseModel):
    fund_id: int
    fund_name: str
    category: Literal["portfolio", "activity", "other"]
    allocated_amount: Decimal
    realisation: Decimal
    remaining: Decimal

class ClaimAuditOut(BaseModel):
    claim_id: int
    previous_status: Literal["submitted", "approved", "rejected", "paid", "withdrawn"]
    new_status: Literal["submitted", "approved", "rejected", "paid", "withdrawn"]
    actor_user_id: int
    actor_name: str
    changed_at: datetime