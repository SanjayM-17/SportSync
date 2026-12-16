
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.routers.auth import get_current_user


router = APIRouter(
    prefix="/admin",
    tags=["Administrator"]
)


# ==========================================
# REQUEST SCHEMA
# ==========================================

class FacultyReviewRequest(BaseModel):

    decision: Literal["approve", "reject"]

    rejection_reason: str | None = Field(
        default=None,
        max_length=500
    )


# ==========================================
# ADMINISTRATOR ROLE CHECK
# ==========================================

def require_administrator(current_user):

    role = str(
        current_user.get("user_role", "")
    ).strip().lower()

    allowed_roles = {
        "administrator",
        "admin",
        "sports / resource administrator",
        "sports/resource administrator"
    }

    if role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Only Administrators can perform this action."
        )


# ==========================================
# SPORTS MANAGEMENT ROLE CHECK
# FACULTY AND ADMINISTRATOR
# ==========================================

def require_sport_manager(current_user):

    role = str(
        current_user.get("user_role", "")
    ).strip().lower()

    allowed_roles = {
        "administrator",
        "admin",
        "sports / resource administrator",
        "sports/resource administrator",
        "faculty"
    }

    if role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Only Faculty and Administrators can manage sports."
        )


# ==========================================
# 1. GET PENDING FACULTY REGISTRATIONS
# GET /admin/faculty/pending
# ==========================================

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
                WHERE LOWER(TRIM(user_role)) IN (
                    'faculty',
                    'coach',
                    'coach / pe staff'
                )
                AND account_status = 'Pending'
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

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve pending Faculty registrations."
        )


# ==========================================
# 2. REVIEW FACULTY REGISTRATION
# POST /admin/faculty/{faculty_id}/review
# ==========================================

@router.post("/faculty/{faculty_id}/review")
def review_faculty_registration(
    faculty_id: str,
    request: FacultyReviewRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    try:

        decision = request.decision.lower()

        admin_id = current_user["user_id"]

        # ----------------------------------
        # VALIDATE REJECTION REASON
        # ----------------------------------

        if decision == "reject":

            rejection_reason = (
                str(request.rejection_reason).strip()
                if request.rejection_reason
                else ""
            )

            if not rejection_reason:

                raise HTTPException(
                    status_code=400,
                    detail="Rejection reason is required."
                )

            if len(rejection_reason) > 500:

                raise HTTPException(
                    status_code=400,
                    detail="Rejection reason cannot exceed 500 characters."
                )

        else:
            rejection_reason = None

        # ----------------------------------
        # LOCK FACULTY ACCOUNT
        # ----------------------------------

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

            db.rollback()

            raise HTTPException(
                status_code=404,
                detail="Faculty account not found."
            )

        # ----------------------------------
        # VERIFY FACULTY ROLE
        # ----------------------------------

        faculty_role = str(
            faculty["user_role"]
        ).strip().lower()

        allowed_faculty_roles = {
            "faculty",
            "coach",
            "coach / pe staff"
        }

        if faculty_role not in allowed_faculty_roles:

            db.rollback()

            raise HTTPException(
                status_code=400,
                detail="Selected account is not a Faculty account."
            )

        # ----------------------------------
        # CHECK CURRENT ACCOUNT STATUS
        # ----------------------------------

        if faculty["account_status"] != "Pending":

            db.rollback()

            raise HTTPException(
                status_code=400,
                detail=(
                    "Only Pending Faculty registrations "
                    "can be reviewed."
                )
            )

        # ----------------------------------
        # APPROVE FACULTY
        # ----------------------------------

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
                      AND account_status = 'Pending'
                """),
                {
                    "admin_id": admin_id,
                    "faculty_id": faculty_id
                }
            )

            if result.rowcount != 1:

                db.rollback()

                raise HTTPException(
                    status_code=409,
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

        # ----------------------------------
        # REJECT FACULTY
        # ----------------------------------

        if decision == "reject":

            result = db.execute(
                text("""
                    UPDATE users
                    SET
                        account_status = 'Rejected',
                        approved_by = :admin_id,
                        approved_at = NOW(),
                        rejection_reason = :rejection_reason
                    WHERE user_id = :faculty_id
                      AND account_status = 'Pending'
                """),
                {
                    "admin_id": admin_id,
                    "faculty_id": faculty_id,
                    "rejection_reason": rejection_reason
                }
            )

            if result.rowcount != 1:

                db.rollback()

                raise HTTPException(
                    status_code=409,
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
        raise

    except Exception:
        db.rollback()

        raise HTTPException(
            status_code=500,
            detail="Unable to review Faculty registration."
        )


# ==========================================
# 3. LIST USERS
# ==========================================

@router.get("/users")
def list_users(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_administrator(current_user)

    rows = db.execute(text("""
        SELECT
            user_id,
            full_name,
            email,
            mobile_number,
            department,
            user_role,
            account_status
        FROM users
        ORDER BY full_name
    """)).mappings().all()

    return {
        "success": True,
        "users": [dict(row) for row in rows]
    }


# ==========================================
# 4. ADMIN OVERVIEW
# ==========================================

@router.get("/overview")
def admin_overview(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_administrator(current_user)

    result = {}

    for key, query in {
        "facilities": "SELECT COUNT(*) FROM facilities",
        "equipment": "SELECT COUNT(*) FROM equipment",
        "timeslots": "SELECT COUNT(*) FROM timeslots",
        "bookings": "SELECT COUNT(*) FROM bookings",
        "pending_bookings": "SELECT COUNT(*) FROM bookings WHERE booking_status='Pending'",
        "confirmed_bookings": "SELECT COUNT(*) FROM bookings WHERE booking_status='Confirmed'",
        "pending_faculty": "SELECT COUNT(*) FROM users WHERE LOWER(TRIM(user_role)) IN ('faculty','coach','coach / pe staff') AND account_status='Pending'"
    }.items():

        result[key] = int(
            db.execute(text(query)).scalar() or 0
        )

    return {
        "success": True,
        "stats": result
    }


# ==========================================
# REQUEST SCHEMAS
# ==========================================

class SportCreateRequest(BaseModel):

    sport_name: str = Field(
        min_length=2,
        max_length=50
    )

    description: str | None = Field(
        default=None,
        max_length=255
    )


class UserStatusRequest(BaseModel):

    account_status: Literal["Active", "Inactive"]


# ==========================================
# 5. SPORTS CATALOGUE
# ==========================================

@router.get("/sports")
def list_sports(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_sport_manager(current_user)

    rows = db.execute(text("""
        SELECT
            sport_id,
            sport_name,
            description,
            sport_status
        FROM sports
        ORDER BY sport_name
    """)).mappings().all()

    return {
        "success": True,
        "sports": [dict(row) for row in rows]
    }


# ==========================================
# 6. ADD SPORT
# ==========================================

@router.post("/sports")
def create_sport(
    request: SportCreateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_sport_manager(current_user)

    from uuid import uuid4

    name = request.sport_name.strip()

    exists = db.execute(
        text("""
            SELECT sport_id
            FROM sports
            WHERE LOWER(sport_name) = LOWER(:name)
        """),
        {"name": name}
    ).first()

    if exists:
        raise HTTPException(
            status_code=409,
            detail="This sport already exists."
        )

    sport_id = "SPT-" + uuid4().hex[:16]

    db.execute(
        text("""
            INSERT INTO sports (
                sport_id,
                sport_name,
                description,
                sport_status
            )
            VALUES (
                :id,
                :name,
                :description,
                'Active'
            )
        """),
        {
            "id": sport_id,
            "name": name,
            "description": request.description
        }
    )

    db.commit()

    return {
        "success": True,
        "sport": {
            "sport_id": sport_id,
            "sport_name": name,
            "description": request.description,
            "sport_status": "Active"
        }
    }


# ==========================================
# 7. DEACTIVATE SPORT
# ==========================================

@router.put("/sports/{sport_id}/deactivate")
def deactivate_sport(
    sport_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_sport_manager(current_user)

    linked_facilities = db.execute(
        text("""
            SELECT COUNT(*)
            FROM facilities
            WHERE LOWER(sport_type) = (
                SELECT LOWER(sport_name)
                FROM sports
                WHERE sport_id = :id
            )
            AND facility_status = 'Active'
        """),
        {"id": sport_id}
    ).scalar() or 0

    linked_equipment = db.execute(
        text("""
            SELECT COUNT(*)
            FROM equipment
            WHERE LOWER(sport_type) = (
                SELECT LOWER(sport_name)
                FROM sports
                WHERE sport_id = :id
            )
            AND equipment_status = 'Active'
        """),
        {"id": sport_id}
    ).scalar() or 0

    if linked_facilities or linked_equipment:
        raise HTTPException(
            status_code=409,
            detail=(
                "This sport is assigned to active facilities or "
                "equipment. Reassign or deactivate those resources first."
            )
        )

    result = db.execute(
        text("""
            UPDATE sports
            SET sport_status = 'Inactive'
            WHERE sport_id = :id
        """),
        {"id": sport_id}
    )

    if result.rowcount != 1:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Sport not found."
        )

    db.commit()

    return {
        "success": True,
        "message": "Sport deactivated."
    }


# ==========================================
# 8. UPDATE USER STATUS
# ADMINISTRATOR ONLY
# ==========================================

@router.patch("/users/{user_id}/status")
def update_user_status(
    user_id: str,
    request: UserStatusRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    if str(current_user.get("user_id")) == str(user_id):
        raise HTTPException(
            status_code=400,
            detail="You cannot deactivate your own administrator account."
        )

    result = db.execute(text("""
        UPDATE users
        SET account_status = :status
        WHERE user_id = :user_id
          AND LOWER(TRIM(user_role)) NOT IN (
              'administrator',
              'admin',
              'sports / resource administrator',
              'sports/resource administrator'
          )
          AND account_status IN ('Active', 'Inactive')
    """), {
        "status": request.account_status,
        "user_id": user_id
    })

    if result.rowcount != 1:
        db.rollback()

        raise HTTPException(
            status_code=404,
            detail="Eligible user account not found."
        )

    db.commit()

    return {
        "success": True,
        "user_id": user_id,
        "account_status": request.account_status
    }


# ==========================================
# 9. BOOKING CONFLICTS
# ADMINISTRATOR ONLY
# ==========================================

@router.get("/conflicts")
def get_booking_conflicts(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    rows = db.execute(text("""
        SELECT
            a.booking_id AS booking_a,
            b.booking_id AS booking_b,
            a.facility_id,
            f.facility_name,
            a.booking_date,
            a.start_time AS a_start,
            a.end_time AS a_end,
            b.start_time AS b_start,
            b.end_time AS b_end
        FROM bookings a
        JOIN bookings b
          ON a.facility_id = b.facility_id
          AND a.booking_date = b.booking_date
          AND a.booking_id < b.booking_id
          AND a.booking_status = 'Confirmed'
          AND b.booking_status = 'Confirmed'
          AND a.start_time < b.end_time
          AND a.end_time > b.start_time
        LEFT JOIN facilities f
          ON f.facility_id = a.facility_id
        ORDER BY a.booking_date DESC, a.start_time
    """)).mappings().all()

    return {
        "success": True,
        "total": len(rows),
        "conflicts": [dict(row) for row in rows]
    }


# ==========================================
# 10. RESOURCE UTILIZATION
# ADMINISTRATOR ONLY
# ==========================================

@router.get("/utilization")
def get_resource_utilization(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_administrator(current_user)

    facility_rows = db.execute(text("""
        SELECT
            f.facility_id,
            f.facility_name,
            f.sport_type,
            COUNT(b.booking_id) AS confirmed_bookings
        FROM facilities f
        LEFT JOIN bookings b
          ON b.facility_id = f.facility_id
          AND b.booking_status = 'Confirmed'
        GROUP BY
            f.facility_id,
            f.facility_name,
            f.sport_type
        ORDER BY confirmed_bookings DESC, f.facility_name
    """)).mappings().all()

    equipment_rows = db.execute(text("""
        SELECT
            equipment_id,
            equipment_name,
            sport_type,
            total_quantity,
            available_quantity,
            (total_quantity - available_quantity) AS allocated_quantity
        FROM equipment
        ORDER BY equipment_name
    """)).mappings().all()

    return {
        "success": True,
        "facility_utilization": [
            dict(row) for row in facility_rows
        ],
        "equipment_utilization": [
            dict(row) for row in equipment_rows
        ]
    }


# ==========================================
# 11. RENAME / UPDATE SPORT
# ==========================================

@router.put("/sports/{sport_id}")
def rename_sport(
    sport_id: str,
    request: SportCreateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_sport_manager(current_user)

    old = db.execute(
        text("""
            SELECT sport_name
            FROM sports
            WHERE sport_id = :id
            FOR UPDATE
        """),
        {"id": sport_id}
    ).first()

    if not old:
        raise HTTPException(
            status_code=404,
            detail="Sport not found."
        )

    name = request.sport_name.strip()

    duplicate = db.execute(
        text("""
            SELECT sport_id
            FROM sports
            WHERE LOWER(sport_name) = LOWER(:name)
              AND sport_id <> :id
        """),
        {
            "name": name,
            "id": sport_id
        }
    ).first()

    if duplicate:
        raise HTTPException(
            status_code=409,
            detail="Another sport already uses this name."
        )

    db.execute(
        text("""
            UPDATE sports
            SET
                sport_name = :name,
                description = :description
            WHERE sport_id = :id
        """),
        {
            "name": name,
            "description": request.description,
            "id": sport_id
        }
    )

    db.execute(
        text("""
            UPDATE facilities
            SET sport_type = :name
            WHERE LOWER(sport_type) = LOWER(:old)
        """),
        {
            "name": name,
            "old": old[0]
        }
    )

    db.execute(
        text("""
            UPDATE equipment
            SET sport_type = :name
            WHERE LOWER(sport_type) = LOWER(:old)
        """),
        {
            "name": name,
            "old": old[0]
        }
    )

    db.commit()

    return {
        "success": True,
        "message": "Sport updated.",
        "sport_id": sport_id,
        "sport_name": name
    }
