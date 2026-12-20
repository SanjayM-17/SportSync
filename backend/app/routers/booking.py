
import traceback

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from backend.app.database.connection import get_db
from backend.app.routers.auth import get_current_user

from backend.app.services.cancellation_service import cancel_booking

from backend.app.services.selection_service import (
    select_facilities,
    select_timeslots,
    select_equipment
)

from backend.app.services.booking_service import (
    get_recommended_options
)

from backend.app.services.booking_confirmation import (
    confirm_booking
)

from backend.app.services.booking_review_service import (
    review_booking
)

from backend.app.schemas.booking import (
    FacilitySelectionRequest,
    TimeslotSelectionRequest,
    EquipmentSelectionRequest,
    BookingRecommendationRequest,
    BookingConfirmationRequest,
    BookingReviewRequest
)


router = APIRouter(tags=["SportSync"])


# ==================================================
# ROLE HELPERS
# ==================================================

def normalize_role(role):
    return str(role or "").strip().lower()


def is_student(role):
    return normalize_role(role) == "student"


def is_coach(role):
    return normalize_role(role) == "coach"


def is_faculty(role):
    return normalize_role(role) == "faculty"


def is_administrator(role):
    return normalize_role(role) == "administrator"


def require_authenticated_booking_role(current_user):

    if normalize_role(current_user.get("user_role")) not in {
        "student",
        "coach",
        "faculty",
        "administrator"
    }:

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid user role."
        )


def require_faculty(current_user):

    if not is_faculty(current_user.get("user_role")):

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Faculty can perform this action."
        )


# ==================================================
# 1. GET SUITABLE FACILITIES
# POST /facilities
# ==================================================

@router.post("/facilities")
def get_facilities(
    request: FacilitySelectionRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        return select_facilities(
            db,
            request.model_dump()
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[FACILITIES API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve facilities."
        )


# ==================================================
# 2. GET AVAILABLE TIMESLOTS
# POST /slots
# ==================================================

@router.post("/slots")
def get_slots(
    request: TimeslotSelectionRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        return select_timeslots(
            db,
            request.model_dump()
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        # Print the actual error in the FastAPI terminal.
        print(
            "\n========== SLOTS API ERROR ==========",
            flush=True
        )

        print(
            traceback.format_exc(),
            flush=True
        )

        print(
            "=====================================\n",
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve timeslots."
        )


# ==================================================
# 3. GET AVAILABLE EQUIPMENT
# POST /equipment
# ==================================================

@router.post("/equipment")
def get_equipment(
    request: EquipmentSelectionRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        return select_equipment(
            db,
            request.model_dump()
        )

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[EQUIPMENT API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve equipment."
        )


# ==================================================
# 4. GET BOOKING RECOMMENDATIONS
# POST /bookings/recommend
# ==================================================

@router.post("/bookings/recommend")
def get_recommendations(
    request: BookingRecommendationRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        recommendations = get_recommended_options(
            db,
            request.model_dump()
        )

        if not recommendations:

            return {
                "success": False,
                "message": "No feasible booking options found.",
                "recommendations": []
            }

        return {
            "success": True,
            "message": "Recommendations generated successfully.",
            "recommendations": recommendations
        }

    except ValueError as error:

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[RECOMMENDATION API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to generate recommendations."
        )


# ==================================================
# 5. SUBMIT BOOKING REQUEST
# POST /bookings/confirm
# ==================================================

@router.post("/bookings/confirm")
def confirm_selected_booking(
    request: BookingConfirmationRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        booking_data = request.model_dump()

        authenticated_user_id = current_user["user_id"]

        # Prevent booking for another user.

        if (
            booking_data.get("user_id") is not None
            and str(booking_data["user_id"])
            != str(authenticated_user_id)
        ):

            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You cannot create a booking for another user."
            )

        # Always use authenticated user ID.

        booking_data["user_id"] = authenticated_user_id

        result = confirm_booking(
            db,
            booking_data
        )

        if not result.get("success"):

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result.get(
                    "message",
                    "Unable to submit booking request."
                )
            )

        return result

    except HTTPException:

        db.rollback()
        raise

    except ValueError as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[BOOKING CONFIRMATION API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to submit booking request."
        )


# ==================================================
# 6. GET BOOKING HISTORY
# GET /bookings
# ==================================================

@router.get("/bookings")
def get_booking_history(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_authenticated_booking_role(current_user)

    try:

        user_id = current_user["user_id"]
        user_role = normalize_role(current_user["user_role"])

        query = """
            SELECT
                b.booking_id,
                b.user_id,
                u.full_name,
                u.user_role,
                b.facility_id,
                f.facility_name,
                f.sport_type,
                b.booking_date,
                b.start_time,
                b.end_time,
                b.participants,
                b.equipment_id,
                e.equipment_name,
                b.equipment_required,
                b.equipment_quantity,
                b.booking_status,
                b.reviewed_by,
                b.reviewed_at,
                b.rejection_reason
            FROM bookings b
            LEFT JOIN users u
                ON b.user_id = u.user_id
            LEFT JOIN facilities f
                ON b.facility_id = f.facility_id
            LEFT JOIN equipment e
                ON b.equipment_id = e.equipment_id
        """

        # Faculty and Administrator can monitor all bookings.

        if user_role in {"faculty", "administrator"}:

            query += """
                ORDER BY
                    b.booking_date DESC,
                    b.start_time DESC
            """

            result = db.execute(
                text(query)
            ).mappings().all()

        else:

            query += """
                WHERE b.user_id = :user_id
                ORDER BY
                    b.booking_date DESC,
                    b.start_time DESC
            """

            result = db.execute(
                text(query),
                {
                    "user_id": user_id
                }
            ).mappings().all()

        bookings = [
            dict(row)
            for row in result
        ]

        return {
            "success": True,
            "message": "Booking history retrieved successfully.",
            "total": len(bookings),
            "bookings": bookings
        }

    except Exception:

        db.rollback()

        print(
            "[BOOKING HISTORY API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve booking history."
        )


# ==================================================
# 7. GET PENDING BOOKINGS
# GET /bookings/pending
# FACULTY ONLY
# ==================================================

@router.get("/bookings/pending")
def get_pending_bookings(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_faculty(current_user)

    try:

        query = text("""
            SELECT
                b.booking_id,
                b.user_id,
                u.full_name,
                u.user_role,
                u.email,
                u.mobile_number,
                b.facility_id,
                f.facility_name,
                b.sport_type,
                b.booking_date,
                b.start_time,
                b.end_time,
                b.participants,
                b.equipment_id,
                e.equipment_name,
                b.equipment_required,
                b.equipment_quantity,
                b.booking_status
            FROM bookings b
            INNER JOIN users u
                ON b.user_id = u.user_id
            LEFT JOIN facilities f
                ON b.facility_id = f.facility_id
            LEFT JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE b.booking_status = 'Pending'
              AND LOWER(TRIM(u.user_role)) = 'student'
            ORDER BY
                b.booking_date ASC,
                b.start_time ASC
        """)

        result = db.execute(
            query
        ).mappings().all()

        bookings = [
            dict(row)
            for row in result
        ]

        return {
            "success": True,
            "message": (
                "Pending Student booking requests "
                "retrieved successfully."
            ),
            "total": len(bookings),
            "bookings": bookings
        }

    except Exception:

        db.rollback()

        print(
            "[PENDING BOOKINGS API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve pending bookings."
        )


# ==================================================
# 8. APPROVE OR REJECT BOOKING
# POST /bookings/{booking_id}/review
# FACULTY ONLY
# ==================================================

@router.post("/bookings/{booking_id}/review")
def review_selected_booking(
    booking_id: str,
    request: BookingReviewRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_faculty(current_user)

    try:

        review_data = request.model_dump()

        result = review_booking(
            db=db,
            booking_id=booking_id,
            faculty_user_id=current_user["user_id"],
            decision=review_data["decision"],
            rejection_reason=review_data.get("rejection_reason")
        )

        if not result.get("success"):

            message = result.get(
                "message",
                "Unable to review booking."
            )

            if "not found" in message.lower():

                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=message
                )

            if "only active faculty" in message.lower():

                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail=message
                )

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            )

        return result

    except HTTPException:

        db.rollback()
        raise

    except ValueError as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[BOOKING REVIEW API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to review booking."
        )


# ==================================================
# 9. CANCEL A BOOKING
# DELETE /bookings/{booking_id}
# STUDENT / COACH
# ==================================================

@router.delete("/bookings/{booking_id}")
def cancel_selected_booking(
    booking_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    if not (
        is_student(current_user.get("user_role"))
        or is_coach(current_user.get("user_role"))
    ):

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Only Students and Coaches can "
                "cancel their own bookings."
            )
        )

    try:

        result = cancel_booking(
            db=db,
            booking_id=booking_id,
            current_user=current_user
        )

        if not result.get("success"):

            message = result.get(
                "message",
                "Unable to cancel booking."
            )

            if "not found" in message.lower():

                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail=message
                )

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=message
            )

        return result

    except HTTPException:

        db.rollback()
        raise

    except ValueError as error:

        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception:

        db.rollback()

        print(
            "[BOOKING CANCELLATION API ERROR]",
            traceback.format_exc(),
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to cancel booking."
        )
