# request/response models
from decimal import Decimal
from datetime import datetime
from pydantic import BaseModel, Field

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

# 
class ClaimOut(BaseModel):
    id: int
    budget_id: int
    amount: Decimal
    description: str
    receipt_url: str
    submitted_at: datetime