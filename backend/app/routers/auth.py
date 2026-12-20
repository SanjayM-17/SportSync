
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from fastapi.security import (
    HTTPBearer,
    HTTPAuthorizationCredentials
)

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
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


# ==================================================
# GET CURRENT AUTHENTICATED USER
# ==================================================

def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
):

    # ----------------------------------------------
    # 1. VALIDATE AUTHENTICATION TOKEN
    # ----------------------------------------------

    if credentials is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is required.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    try:
        token_data = verify_access_token(
            credentials.credentials
        )
    except Exception:
        token_data = None

    if not isinstance(token_data, dict):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired authentication token.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    token_user_id = token_data.get("user_id")
    token_user_role = token_data.get("user_role")

    if not token_user_id or not token_user_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token is missing required information.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    # ----------------------------------------------
    # 2. FETCH CURRENT USER FROM DATABASE
    # ----------------------------------------------

    try:
        user = db.execute(
            text("""
                SELECT *
                FROM users
                WHERE user_id = :user_id
                LIMIT 1
            """),
            {
                "user_id": token_user_id
            }
        ).mappings().first()

    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to verify user authentication."
        )

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user = dict(user)

    # ----------------------------------------------
    # 3. VERIFY USER ROLE
    # ----------------------------------------------

    try:
        database_role = normalize_db_role(
            user.get("user_role")
        )

        token_role = normalize_db_role(
            token_user_role
        )

    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid account role. Please log in again."
        )

    if database_role != token_role:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account role has changed. Please log in again."
        )

    # ----------------------------------------------
    # 4. VERIFY ACCOUNT ACTIVATION
    # ----------------------------------------------

    if not user.get("password_hash"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Account is not activated."
        )

    # ----------------------------------------------
    # 5. VERIFY ACCOUNT STATUS
    # ----------------------------------------------

    account_status = str(
        user.get("account_status") or ""
    ).strip().lower()

    if account_status == "pending":

        if database_role == "Faculty":
            message = (
                "Your Faculty registration is pending "
                "Administrator approval."
            )
        else:
            message = "Your account is pending approval."

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message
        )

    if account_status == "rejected":

        rejection_reason = user.get("rejection_reason")

        message = "Your account registration has been rejected."

        if rejection_reason:
            message += f" Reason: {rejection_reason}"

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=message
        )

    if account_status != "active":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Your account is not active. "
                "Please contact the Administrator."
            )
        )

    # ----------------------------------------------
    # 6. REMOVE SENSITIVE INFORMATION
    # ----------------------------------------------

    user.pop("password_hash", None)

    return user


# ==================================================
# REGISTER
# POST /auth/register
# ==================================================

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
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except IntegrityError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "Registration could not be completed because "
                "the user ID or email already exists."
            )
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during registration."
        )


# ==================================================
# LOGIN
# POST /auth/login
# ==================================================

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
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(error)
        )

    except SQLAlchemyError:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database error during login."
        )


# ==================================================
# VERIFY SESSION
# GET /auth/me
# ==================================================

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


# ==================================================
# LOGOUT
# POST /auth/logout
# ==================================================

@router.post("/logout")
def logout(
    current_user: dict = Depends(get_current_user)
):

    # JWT is stateless.
    # The frontend must remove the stored access token.

    return {
        "success": True,
        "message": "Logged out successfully."
    }
