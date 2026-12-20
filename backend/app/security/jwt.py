
import os
from datetime import datetime, timedelta, timezone

from jose import JWTError, jwt


# ==========================================
# JWT CONFIGURATION
# ==========================================

SECRET_KEY = os.getenv("JWT_SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "JWT_SECRET_KEY is missing from backend/.env"
    )

ALGORITHM = "HS256"

ACCESS_TOKEN_MINUTES = 30
REMEMBER_TOKEN_DAYS = 7


# ==========================================
# CREATE ACCESS TOKEN
# ==========================================

def create_access_token(user_id, user_role, remember_me=False):

    if not user_id or not user_role:
        raise ValueError("User ID and role are required.")

    if remember_me:
        expires_delta = timedelta(days=REMEMBER_TOKEN_DAYS)
    else:
        expires_delta = timedelta(minutes=ACCESS_TOKEN_MINUTES)

    now = datetime.now(timezone.utc)
    expire = now + expires_delta

    payload = {
        "sub": str(user_id),
        "role": str(user_role),
        "iat": now,
        "exp": expire
    }

    return jwt.encode(
        payload,
        SECRET_KEY,
        algorithm=ALGORITHM
    )


# ==========================================
# VERIFY ACCESS TOKEN
# ==========================================

def verify_access_token(token):

    if not token:
        return None

    try:
        payload = jwt.decode(
            token,
            SECRET_KEY,
            algorithms=[ALGORITHM]
        )

        user_id = payload.get("sub")
        user_role = payload.get("role")

        if not user_id or not user_role:
            return None

        return {
            "user_id": str(user_id),
            "user_role": str(user_role)
        }

    except JWTError:
        return None
