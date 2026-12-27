from datetime import UTC, datetime, timedelta

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash

from app.config import JWT_SECRET
from app.db import fetch_one

password_hash = PasswordHash.recommended()

ALGORITHM = "HS256"
bearer_scheme = HTTPBearer()


def hash_password(password):
    return password_hash.hash(password)


def verify_password(password, stored_hash):
    return password_hash.verify(password, stored_hash)


def create_access_token(user_id, role):
    expire = datetime.now(UTC) + timedelta(hours=8)
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": expire,
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
):
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    token = credentials.credentials
    try:
        payload = jwt.decode(token, JWT_SECRET, algorithms=[ALGORITHM])
        user_id = payload.get("sub")
        if user_id is None:
            raise credentials_exception
        user_id = int(user_id)
    except (InvalidTokenError, ValueError):
        raise credentials_exception

    row = fetch_one(
        "SELECT id, email, role FROM users WHERE id = %s",
        (user_id,),
    )
    if row is None:
        raise credentials_exception

    return {
        "id": row[0],
        "email": row[1],
        "role": row[2],
    }


def require_exec_or_treasurer(user=Depends(get_current_user)):
    if user["role"] not in ("exec", "treasurer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Exec or treasurer only",
        )
    return user