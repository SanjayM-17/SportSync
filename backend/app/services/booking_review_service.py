
from sqlalchemy import text
from datetime import date, datetime
from zoneinfo import ZoneInfo

from backend.app.engines.conflict_engine import (
    is_facility_time_available
)

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==================================================
# VALIDATE BOOKING DATE
# ==================================================

def validate_review_booking_date(value):
    """
    Validate booking date using Indian Standard Time.
    """

    if isinstance(value, datetime):
        booking_date = value.date()

    elif isinstance(value, date):
        booking_date = value

    elif isinstance(value, str):
        try:
            booking_date = date.fromisoformat(value.strip())
        except ValueError:
            raise ValueError(
                "Invalid booking date. Use YYYY-MM-DD format."
            )

    else:
        raise ValueError(
            "Invalid booking date. Use YYYY-MM-DD format."
        )

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if booking_date < today:
        raise ValueError(
            "Cannot approve a booking for a past date."
        )

    return booking_date


# ==================================================
# REVIEW BOOKING
# ==================================================

def review_booking(
    db,
    booking_id,
    faculty_user_id,
    decision,
    rejection_reason=None
):
    """
    Only active Faculty can approve or reject Pending
    Student bookings.

    Approval:
        - Revalidate facility, timeslot and equipment.
        - Deduct equipment.
        - Change Pending to Confirmed.

    Rejection:
        - Change Pending to Rejected.
        - Do not deduct or restore equipment.
    """

    try:

        # ==========================================
        # STEP 1: VALIDATE DECISION
        # ==========================================

        decision = str(decision or "").strip().lower()

        if decision not in ("approve", "reject"):

            return {
                "success": False,
                "message": "Decision must be approve or reject."
            }

        if decision == "reject":

            rejection_reason = (
                str(rejection_reason).strip()
                if rejection_reason is not None
                else ""
            )

            if not rejection_reason:

                return {
                    "success": False,
                    "message": "A rejection reason is required."
                }

            if len(rejection_reason) > 500:

                return {
                    "success": False,
                    "message": (
                        "Rejection reason cannot exceed 500 characters."
                    )
                }

        else:
            rejection_reason = None

        # ==========================================
        # STEP 2: VERIFY FACULTY ACCOUNT
        # ==========================================

        faculty = db.execute(
            text("""
                SELECT user_id
                FROM users
                WHERE user_id = :user_id
                  AND LOWER(TRIM(user_role)) = 'faculty'
                  AND account_status = 'Active'
                  AND password_hash IS NOT NULL
                FOR UPDATE
            """),
            {
                "user_id": faculty_user_id
            }
        ).mappings().first()

        if faculty is None:

            db.rollback()

            return {
                "success": False,
                "message": (
                    "Only active Faculty accounts can review bookings."
                )
            }

        # ==========================================
        # STEP 3: GET BOOKING RESOURCE IDS
        # ==========================================

        initial_booking = db.execute(
            text("""
                SELECT
                    facility_id,
                    equipment_id
                FROM bookings
                WHERE booking_id = :booking_id
            """),
            {
                "booking_id": booking_id
            }
        ).mappings().first()

        if initial_booking is None:

            db.rollback()

            return {
                "success": False,
                "message": "Booking not found."
            }

        resource_ids = [
            "facility:" + str(initial_booking["facility_id"])
        ]

        if initial_booking["equipment_id"]:

            resource_ids.append(
                "equipment:" + str(initial_booking["equipment_id"])
            )

        # ==========================================
        # STEP 4: ACQUIRE RESOURCE LOCKS
        # ==========================================

        with resource_manager.acquire_resources(
            resource_ids,
            owner="BOOKING REVIEW " + str(faculty_user_id)
        ):

            # ======================================
            # STEP 5: LOCK BOOKING ROW
            # ======================================

            booking = db.execute(
                text("""
                    SELECT
                        booking_id,
                        user_id,
                        facility_id,
                        slot_id,
                        sport_type,
                        booking_date,
                        start_time,
                        end_time,
                        participants,
                        equipment_id,
                        equipment_quantity,
                        booking_status
                    FROM bookings
                    WHERE booking_id = :booking_id
                    FOR UPDATE
                """),
                {
                    "booking_id": booking_id
                }
            ).mappings().first()

            if booking is None:

                db.rollback()

                return {
                    "success": False,
                    "message": "Booking not found."
                }

            if str(booking["booking_status"]).strip().lower() != "pending":

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Pending bookings can be reviewed. "
                        f"Current status: {booking['booking_status']}."
                    )
                }

            # ======================================
            # STEP 6: VERIFY STUDENT BOOKING OWNER
            # ======================================

            student = db.execute(
                text("""
                    SELECT user_id
                    FROM users
                    WHERE user_id = :user_id
                      AND LOWER(TRIM(user_role)) = 'student'
                      AND account_status = 'Active'
                """),
                {
                    "user_id": booking["user_id"]
                }
            ).mappings().first()

            if student is None:

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Student booking requests can be reviewed."
                    )
                }

            # ======================================
            # STEP 7: HANDLE APPROVAL
            # ======================================

            if decision == "approve":

                # ----------------------------------
                # 7.1 VALIDATE BOOKING DATE
                # ----------------------------------

                try:
                    booking_date = validate_review_booking_date(
                        booking["booking_date"]
                    )

                except ValueError as error:

                    db.rollback()

                    return {
                        "success": False,
                        "message": str(error)
                    }

                # ----------------------------------
                # 7.2 VALIDATE FACILITY
                # ----------------------------------

                facility = db.execute(
                    text("""
                        SELECT
                            facility_id,
                            facility_status,
                            availability,
                            capacity,
                            sport_type
                        FROM facilities
                        WHERE facility_id = :facility_id
                        FOR UPDATE
                    """),
                    {
                        "facility_id": booking["facility_id"]
                    }
                ).mappings().first()

                if facility is None:

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "The booked facility no longer exists."
                        )
                    }

                if (
                    str(
                        facility["facility_status"] or ""
                    ).strip().lower() != "active"

                    or str(
                        facility["availability"] or ""
                    ).strip().lower() != "available"
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "The facility is currently unavailable."
                        )
                    }

                if (
                    facility["capacity"] is None
                    or facility["capacity"] < booking["participants"]
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Facility capacity is no longer sufficient."
                        )
                    }

                if (
                    str(
                        facility["sport_type"] or ""
                    ).strip().lower()
                    != str(
                        booking["sport_type"] or ""
                    ).strip().lower()
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Facility does not support this sport."
                        )
                    }

                # ----------------------------------
                # 7.3 VALIDATE EXACT TIMESLOT
                # ----------------------------------

                slot = db.execute(
                    text("""
                        SELECT
                            slot_id,
                            slot_status
                        FROM timeslots
                        WHERE slot_id = :slot_id
                          AND facility_id = :facility_id
                          AND booking_date = :booking_date
                          AND start_time = :start_time
                          AND end_time = :end_time
                        FOR UPDATE
                    """),
                    {
                        "slot_id": booking["slot_id"],
                        "facility_id": booking["facility_id"],
                        "booking_date": booking_date,
                        "start_time": booking["start_time"],
                        "end_time": booking["end_time"]
                    }
                ).mappings().first()

                if slot is None:

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "The original timeslot no longer exists."
                        )
                    }

                if (
                    str(slot["slot_status"] or "").strip().lower()
                    != "available"
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "The selected timeslot is no longer available."
                        )
                    }

                # ----------------------------------
                # 7.4 CHECK OVERLAPPING BOOKINGS
                # ----------------------------------

                available = is_facility_time_available(
                    db=db,
                    facility_id=booking["facility_id"],
                    booking_date=booking_date,
                    start_time=booking["start_time"],
                    end_time=booking["end_time"],
                    exclude_booking_id=booking_id
                )

                if not available:

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Cannot approve this booking because another "
                            "booking overlaps this facility time."
                        )
                    }

                # ----------------------------------
                # 7.5 VALIDATE EQUIPMENT
                # ----------------------------------

                equipment_deducted = 0

                if booking["equipment_id"]:

                    quantity = booking["equipment_quantity"]

                    if (
                        not isinstance(quantity, int)
                        or isinstance(quantity, bool)
                        or quantity <= 0
                    ):

                        db.rollback()

                        return {
                            "success": False,
                            "message": "Invalid equipment quantity."
                        }

                    equipment = db.execute(
                        text("""
                            SELECT
                                equipment_id,
                                equipment_name,
                                sport_type,
                                equipment_status,
                                available_quantity,
                                total_quantity
                            FROM equipment
                            WHERE equipment_id = :equipment_id
                            FOR UPDATE
                        """),
                        {
                            "equipment_id": booking["equipment_id"]
                        }
                    ).mappings().first()

                    if equipment is None:

                        db.rollback()

                        return {
                            "success": False,
                            "message": (
                                "Selected equipment no longer exists."
                            )
                        }

                    if (
                        str(
                            equipment["equipment_status"] or ""
                        ).strip().lower() != "active"
                    ):

                        db.rollback()

                        return {
                            "success": False,
                            "message": (
                                "Selected equipment is currently inactive."
                            )
                        }

                    if (
                        str(
                            equipment["sport_type"] or ""
                        ).strip().lower()
                        != str(
                            booking["sport_type"] or ""
                        ).strip().lower()
                    ):

                        db.rollback()

                        return {
                            "success": False,
                            "message": (
                                "Equipment does not match the selected sport."
                            )
                        }

                    available_quantity = equipment["available_quantity"]
                    total_quantity = equipment["total_quantity"]

                    if (
                        available_quantity is None
                        or total_quantity is None
                        or available_quantity < 0
                        or total_quantity < 0
                        or available_quantity > total_quantity
                    ):

                        db.rollback()

                        return {
                            "success": False,
                            "message": "Equipment stock is inconsistent."
                        }

                    if available_quantity < quantity:

                        db.rollback()

                        return {
                            "success": False,
                            "message": (
                                "Insufficient equipment available."
                            )
                        }

                    # ----------------------------------
                    # 7.6 DEDUCT EQUIPMENT
                    # ----------------------------------

                    update_equipment = db.execute(
                        text("""
                            UPDATE equipment
                            SET available_quantity =
                                available_quantity - :quantity
                            WHERE equipment_id = :equipment_id
                              AND LOWER(TRIM(equipment_status)) = 'active'
                              AND available_quantity >= :quantity
                        """),
                        {
                            "quantity": quantity,
                            "equipment_id": booking["equipment_id"]
                        }
                    )

                    if update_equipment.rowcount != 1:

                        db.rollback()

                        return {
                            "success": False,
                            "message": (
                                "Equipment stock changed. Please try again."
                            )
                        }

                    equipment_deducted = quantity

                # ----------------------------------
                # 7.7 UPDATE BOOKING STATUS
                # ----------------------------------

                result = db.execute(
                    text("""
                        UPDATE bookings
                        SET
                            booking_status = 'Confirmed',
                            reviewed_by = :reviewed_by,
                            reviewed_at = NOW(),
                            rejection_reason = NULL
                        WHERE booking_id = :booking_id
                          AND booking_status = 'Pending'
                    """),
                    {
                        "reviewed_by": faculty_user_id,
                        "booking_id": booking_id
                    }
                )

                if result.rowcount != 1:

                    db.rollback()

                    return {
                        "success": False,
                        "message": "Booking could not be approved."
                    }

                # Equipment deduction and booking confirmation
                # are committed together.

                db.commit()

                return {
                    "success": True,
                    "message": "Booking approved successfully.",
                    "booking_id": booking_id,
                    "booking_status": "Confirmed",
                    "reviewed_by": faculty_user_id,
                    "equipment_deducted": equipment_deducted
                }

            # ======================================
            # STEP 8: HANDLE REJECTION
            # ======================================

            result = db.execute(
                text("""
                    UPDATE bookings
                    SET
                        booking_status = 'Rejected',
                        reviewed_by = :reviewed_by,
                        reviewed_at = NOW(),
                        rejection_reason = :rejection_reason
                    WHERE booking_id = :booking_id
                      AND booking_status = 'Pending'
                """),
                {
                    "reviewed_by": faculty_user_id,
                    "rejection_reason": rejection_reason,
                    "booking_id": booking_id
                }
            )

            if result.rowcount != 1:

                db.rollback()

                return {
                    "success": False,
                    "message": "Booking could not be rejected."
                }

            # Pending bookings never deducted equipment.

            db.commit()

            return {
                "success": True,
                "message": "Booking rejected successfully.",
                "booking_id": booking_id,
                "booking_status": "Rejected",
                "rejection_reason": rejection_reason,
                "reviewed_by": faculty_user_id,
                "equipment_restored": 0
            }

    except Exception as error:

        db.rollback()

        print(
            f"[BOOKING REVIEW ERROR] {type(error).__name__}: {error}",
            flush=True
        )

        return {
            "success": False,
            "message": "Booking review failed."
        }
