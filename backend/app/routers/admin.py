
from typing import Literal

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.routers.auth import get_current_user


router = APIRouter(
    prefix="/admin",
    tags=["Administrator"]
)


# ==================================================
# REQUEST SCHEMA
# ==================================================

class FacultyReviewRequest(BaseModel):

    decision: Literal["approve", "reject"]

    rejection_reason: str | None = Field(
        default=None,
        max_length=500
    )


# ==================================================
# ADMINISTRATOR ROLE CHECK
# ==================================================

def require_administrator(current_user):

    role = str(
        current_user.get("user_role", "")
    ).strip().lower()

    if role != "administrator":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Administrators can perform this action."
        )


# ==================================================
# GET PENDING FACULTY REGISTRATIONS
# GET /admin/faculty/pending
# ==================================================

@router.get("/faculty/pending")
def get_pending_faculty(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    try:
        result = db.execute(
            text("""
                SELECT
                    user_id,
                    full_name,
                    email,
                    mobile_number,
                    department,
                    staff_id,
                    designation,
                    college_name,
                    account_status
                FROM users
                WHERE LOWER(TRIM(user_role)) = 'faculty'
                  AND LOWER(TRIM(account_status)) = 'pending'
                ORDER BY full_name ASC
            """)
        ).mappings().all()

        faculty = [
            dict(row)
            for row in result
        ]

        return {
            "success": True,
            "message": (
                "Pending Faculty registrations retrieved successfully."
            ),
            "total": len(faculty),
            "faculty": faculty
        }

    except Exception as error:
        db.rollback()

        print(
            f"[ADMIN FACULTY LIST ERROR] {error}",
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve pending Faculty registrations."
        )


# ==================================================
# REVIEW FACULTY REGISTRATION
# POST /admin/faculty/{faculty_id}/review
# ==================================================

@router.post("/faculty/{faculty_id}/review")
def review_faculty_registration(
    faculty_id: str,
    request: FacultyReviewRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    try:
        decision = request.decision
        admin_id = current_user["user_id"]

        # ------------------------------------------
        # VALIDATE REJECTION REASON
        # ------------------------------------------

        if decision == "reject":
            rejection_reason = (
                str(request.rejection_reason).strip()
                if request.rejection_reason
                else ""
            )

            if not rejection_reason:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Rejection reason is required."
                )

        else:
            rejection_reason = None

        # ------------------------------------------
        # LOCK FACULTY ACCOUNT
        # ------------------------------------------

        faculty = db.execute(
            text("""
                SELECT
                    user_id,
                    user_role,
                    account_status
                FROM users
                WHERE user_id = :faculty_id
                FOR UPDATE
            """),
            {
                "faculty_id": faculty_id
            }
        ).mappings().first()

        if faculty is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Faculty account not found."
            )

        # ------------------------------------------
        # VERIFY FACULTY ROLE
        # ------------------------------------------

        faculty_role = str(
            faculty["user_role"]
        ).strip().lower()

        if faculty_role != "faculty":
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Selected account is not a Faculty account."
            )

        # ------------------------------------------
        # CHECK ACCOUNT STATUS
        # ------------------------------------------

        account_status = str(
            faculty["account_status"]
        ).strip().lower()

        if account_status != "pending":
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=(
                    "Only Pending Faculty registrations "
                    "can be reviewed."
                )
            )

        # ------------------------------------------
        # APPROVE FACULTY
        # ------------------------------------------

        if decision == "approve":

            result = db.execute(
                text("""
                    UPDATE users
                    SET
                        account_status = 'Active',
                        approved_by = :admin_id,
                        approved_at = NOW(),
                        rejection_reason = NULL
                    WHERE user_id = :faculty_id
                      AND LOWER(TRIM(user_role)) = 'faculty'
                      AND LOWER(TRIM(account_status)) = 'pending'
                """),
                {
                    "admin_id": admin_id,
                    "faculty_id": faculty_id
                }
            )

            if result.rowcount != 1:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Faculty approval could not be completed."
                )

            db.commit()

            return {
                "success": True,
                "message": "Faculty registration approved successfully.",
                "faculty_id": faculty_id,
                "account_status": "Active",
                "approved_by": admin_id
            }

        # ------------------------------------------
        # REJECT FACULTY
        # ------------------------------------------

        result = db.execute(
            text("""
                UPDATE users
                SET
                    account_status = 'Rejected',
                    approved_by = :admin_id,
                    approved_at = NOW(),
                    rejection_reason = :rejection_reason
                WHERE user_id = :faculty_id
                  AND LOWER(TRIM(user_role)) = 'faculty'
                  AND LOWER(TRIM(account_status)) = 'pending'
            """),
            {
                "admin_id": admin_id,
                "faculty_id": faculty_id,
                "rejection_reason": rejection_reason
            }
        )

        if result.rowcount != 1:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Faculty rejection could not be completed."
            )

        db.commit()

        return {
            "success": True,
            "message": "Faculty registration rejected successfully.",
            "faculty_id": faculty_id,
            "account_status": "Rejected",
            "rejection_reason": rejection_reason,
            "approved_by": admin_id
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception as error:
        db.rollback()

        print(
            f"[ADMIN FACULTY REVIEW ERROR] {error}",
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to review Faculty registration."
        )
