from fastapi import APIRouter, HTTPException, status
from psycopg.errors import UniqueViolation
from app.schemas import SignupIn, LoginIn 
from app.db import fetch_one

from app.auth import (
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)

router = APIRouter()

# POST /auth/signup
@router.post("/auth/signup")
def signup(body: SignupIn):
    if body.role not in (None, "member"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Exec and treasurer signup is not allowed",
        )
    name = body.name.strip()
    if not name:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="name is required",
        )
    hashed = hash_password(body.password)
    try:
        row = fetch_one(
            """
            insert into users (name, email, password_hash, role)
            values (%s, %s, %s, %s)
            returning id, name, email, role
            """,
            (name, body.email, hashed, "member"),
        )
    except UniqueViolation:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="email already registered",
        )
    return {
        "id": row[0],
        "name": row[1],
        "email": row[2],
        "role": row[3],
    }

# POST /auth/login 
@router.post("/auth/login")
def login(body: LoginIn):
    row = fetch_one(
        """
        SELECT id, email, password_hash, role
        FROM users
        WHERE email = %s
        """,
        (body.email,),
    )
    if row is None or not verify_password(body.password, row[2]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="incorrect email or password",
        )
    token = create_access_token(row[0], row[3])
    return {
        "access_token": token,
        "token_type": "bearer"
    }
