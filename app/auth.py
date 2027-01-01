from datetime import datetime, UTC, timedelta
import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer
from pwdlib import PasswordHash 
from jwt.exceptions import InvalidTokenError

from app.config import JWT_SECRET
from app.db import fetch_one

password_hash = PasswordHash.recommended()
ALGORITHM = "HS256"
bearer_scheme = HTTPBearer(auto_error=False) # 401

def hash_password(password):
  return password_hash.hash(password)

def verify_password(password, stored_hash):
    return password_hash.verify(password, stored_hash)

def create_access_token(user_id, role):
    payload = {
        "sub": str(user_id),
        "role": role,
        "exp": datetime.now(UTC) + timedelta(hours=8),
    }
    return jwt.encode(payload, JWT_SECRET, algorithm=ALGORITHM)

def get_current_user(credentials = Depends(bearer_scheme)):
    unauthorised = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="could not validate credentials" ,
        headers={"WWW-Authenticate": "Bearer"}, 
   ) # token is invalid or userid can’t be read or converted
    if credentials is None:
        raise unauthorised
    try:
        token = credentials.credentials
        payload = jwt.decode(
            token,
            JWT_SECRET,
            algorithms=[ALGORITHM],
        )
        user_id = int(payload["sub"])
    except (InvalidTokenError, KeyError, TypeError, ValueError):
        raise unauthorised

    row = fetch_one(
        "select id, name, email, role from users where id = %s",
        (user_id,),
    )
    if row is None:
        raise unauthorised
    return {
        "id": row[0],
        "name": row[1],
        "email": row[2],
        "role": row[3],
    }

def require_exec_or_treasurer(user=Depends(get_current_user)):
    if user["role"] not in ("exec", "treasurer"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="exec or treasurer only"
        )
    return user

    
   

   
   

