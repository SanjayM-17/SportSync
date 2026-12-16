
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db

from backend.app.schemas.auth import (
    RegisterRequest,
    LoginRequest,
    AuthResponse,
    SessionResponse,
)

from backend.app.services.auth_service import (
    register_user,
    authenticate_user,
    normalize_db_role,
)

from backend.app.security.jwt import verify_access_token


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)

security = HTTPBearer(auto_error=False)


# ==========================================
# GET CURRENT AUTHENTICATED USER
# ==========================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    # --------------------------------------
    # 1. CHECK TOKEN
    # --------------------------------------

    if credentials is None:
        raise HTTPException(
            status_code=401,
            detail="Authentication token is required."
        )

    token_data = verify_access_token(
        credentials.credentials
    )

    if not token_data:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired authentication token."
        )

    # --------------------------------------
    # 2. GET USER FROM DATABASE
    # --------------------------------------

    user = db.execute(
        text("""
            SELECT *
            FROM users
            WHERE user_id = :user_id
            LIMIT 1
        """),
        {
            "user_id": token_data["user_id"]
        }
    ).mappings().first()

    if not user:
        raise HTTPException(
            status_code=401,
            detail="User account not found."
        )

    user = dict(user)

    # --------------------------------------
    # 3. VERIFY ACCOUNT ROLE
    # --------------------------------------

    try:
        database_role = normalize_db_role(
            user["user_role"]
        )

        token_role = normalize_db_role(
            token_data["user_role"]
        )

    except ValueError:
        raise HTTPException(
            status_code=401,
            detail="Invalid account role. Please log in again."
        )

    if database_role != token_role:
        raise HTTPException(
            status_code=401,
            detail="Account role has changed. Please log in again."
        )

    # --------------------------------------
    # 4. CHECK ACCOUNT ACTIVATION
    # --------------------------------------

    if not user.get("password_hash"):
        raise HTTPException(
            status_code=403,
            detail="Account is not activated."
        )

    # --------------------------------------
    # 5. CHECK ACCOUNT APPROVAL STATUS
    # --------------------------------------

    account_status = str(
        user.get("account_status") or ""
    ).strip().lower()

    if account_status == "pending":
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is pending Administrator approval."
            )
        )

    if account_status == "rejected":

        rejection_reason = user.get("rejection_reason")

        message = "Your account registration has been rejected."

        if rejection_reason:
            message += f" Reason: {rejection_reason}"

        raise HTTPException(
            status_code=403,
            detail=message
        )

    if account_status != "active":
        raise HTTPException(
            status_code=403,
            detail=(
                "Your account is not active. "
                "Please contact the Administrator."
            )
        )

    # --------------------------------------
    # 6. REMOVE PASSWORD HASH
    # --------------------------------------

    user.pop("password_hash", None)

    return user


# ==========================================
# REGISTER
# POST /auth/register
# ==========================================

@router.post("/register")
def register(
    request: RegisterRequest,
    db: Session = Depends(get_db)
):

    try:
        result = register_user(
            db,
            request.model_dump()
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )


# ==========================================
# LOGIN
# POST /auth/login
# ==========================================

@router.post(
    "/login",
    response_model=AuthResponse
)
def login(
    request: LoginRequest,
    db: Session = Depends(get_db)
):

    try:
        result = authenticate_user(
            db=db,
            user_id=request.user_id,
            password=request.password,
            role=request.role,
            remember_me=request.remember_me
        )

        return result

    except ValueError as error:
        raise HTTPException(
            status_code=401,
            detail=str(error)
        )


# ==========================================
# VERIFY SESSION
# GET /auth/me
# ==========================================

@router.get(
    "/me",
    response_model=SessionResponse
)
def get_session(
    current_user: dict = Depends(get_current_user)
):

    return {
        "authenticated": True,
        "user": current_user
    }


# ==========================================
# LOGOUT
# POST /auth/logout
# ==========================================

@router.post("/logout")
def logout(
    current_user: dict = Depends(get_current_user)
):

    # JWT is stateless.
    # Frontend must discard its stored token.

    return {
        "success": True,
        "message": "Logged out successfully."
    }
