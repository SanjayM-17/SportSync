
from sqlalchemy import text

from backend.app.engines.conflict_engine import (
    is_facility_time_available
)

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


def review_booking(
    db,
    booking_id,
    faculty_user_id,
    decision,
    rejection_reason=None
):
    """
    Faculty reviews a Pending booking.

    APPROVE:
        Revalidate facility/time/equipment and atomically deduct stock.
        Pending -> Confirmed.

    REJECT:
        Pending -> Rejected. No resources are restored because Pending
        requests never reserve resources.
    """

    try:
        # ==========================================
        # STEP 1: VALIDATE REVIEW DECISION
        # ==========================================

        decision = str(decision).strip().lower()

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
                    "message": "Rejection reason cannot exceed 500 characters."
                }

        else:
            rejection_reason = None

        # ==========================================
        # STEP 2: GET BOOKING RESOURCE DETAILS
        # ==========================================

        initial_booking = db.execute(
            text("""
                SELECT
                    booking_id,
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
        # STEP 3: ACQUIRE RESOURCE LOCKS
        # ==========================================

        with resource_manager.acquire_resources(
            resource_ids,
            owner="BOOKING REVIEW " + str(faculty_user_id)
        ):

            # ==========================================
            # STEP 4: LOCK BOOKING ROW
            # ==========================================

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

            # ==========================================
            # STEP 5: CHECK BOOKING STATUS
            # ==========================================

            if booking["booking_status"] != "Pending":
                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Pending bookings can be reviewed. "
                        f"Current status: {booking['booking_status']}."
                    )
                }

            # ==========================================
            # STEP 6: VERIFY FACULTY ACCOUNT
            # ==========================================

            faculty = db.execute(
                text("""
                    SELECT user_id
                    FROM users
                    WHERE user_id = :user_id
                      AND LOWER(TRIM(user_role)) IN (
                          'faculty',
                          'coach',
                          'coach / pe staff'
                      )
                      AND account_status = 'Active'
                """),
                {
                    "user_id": faculty_user_id
                }
            ).first()

            if faculty is None:
                db.rollback()

                return {
                    "success": False,
                    "message": "Only active Faculty accounts can review bookings."
                }

            # ==========================================
            # STEP 7: APPROVE BOOKING
            # ==========================================

            if decision == "approve":

                # Check facility is still active.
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
                        "message": "The booked facility no longer exists."
                    }

                if (
                    str(facility["facility_status"]).lower() != "active"
                    or str(facility["availability"]).lower() != "available"
                ):
                    db.rollback()

                    return {
                        "success": False,
                        "message": "The facility is currently unavailable."
                    }

                if facility["capacity"] < booking["participants"]:
                    db.rollback()

                    return {
                        "success": False,
                        "message": "Facility capacity is no longer sufficient."
                    }

                if (
                    facility["sport_type"].lower()
                    != booking["sport_type"].lower()
                ):
                    db.rollback()

                    return {
                        "success": False,
                        "message": "Facility does not support this sport."
                    }

                # Revalidate the exact timeslot selected by the requester.
                slot = db.execute(
                    text("""
                        SELECT slot_id, facility_id, booking_date, start_time, end_time, slot_status
                        FROM timeslots
                        WHERE slot_id = :slot_id
                        FOR UPDATE
                    """),
                    {"slot_id": booking["slot_id"]}
                ).mappings().first()

                if (
                    slot is None
                    or str(slot["facility_id"]) != str(booking["facility_id"])
                    or str(slot["booking_date"]) != str(booking["booking_date"])
                    or str(slot["start_time"]) != str(booking["start_time"])
                    or str(slot["end_time"]) != str(booking["end_time"])
                    or str(slot["slot_status"]).lower() != "available"
                ):
                    db.rollback()
                    return {
                        "success": False,
                        "message": "The selected timeslot is no longer available or has been changed. The request remains Pending."
                    }

                # Only Confirmed bookings occupy facility time.
                # Other Pending requests remain non-binding.
                available = is_facility_time_available(
                    db,
                    booking["facility_id"],
                    booking["booking_date"],
                    booking["start_time"],
                    booking["end_time"],
                    exclude_booking_id=booking_id
                )

                if not available:
                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Cannot approve this booking because "
                            "another booking overlaps this facility time."
                        )
                    }

                # Reserve equipment only now, inside this transaction.
                if booking["equipment_id"] and booking["equipment_quantity"] > 0:
                    equipment = db.execute(
                        text("""
                            SELECT equipment_id, available_quantity, equipment_status
                            FROM equipment
                            WHERE equipment_id = :equipment_id
                            FOR UPDATE
                        """),
                        {"equipment_id": booking["equipment_id"]}
                    ).mappings().first()

                    if (
                        equipment is None
                        or str(equipment["equipment_status"]).lower() != "active"
                        or equipment["available_quantity"] < booking["equipment_quantity"]
                    ):
                        db.rollback()
                        return {
                            "success": False,
                            "message": "Equipment is no longer available in the requested quantity. The request remains Pending."
                        }

                    changed = db.execute(
                        text("""
                            UPDATE equipment
                            SET available_quantity = available_quantity - :quantity
                            WHERE equipment_id = :equipment_id
                              AND available_quantity >= :quantity
                        """),
                        {
                            "quantity": booking["equipment_quantity"],
                            "equipment_id": booking["equipment_id"]
                        }
                    )
                    if changed.rowcount != 1:
                        db.rollback()
                        return {
                            "success": False,
                            "message": "Equipment stock changed during approval. The request remains Pending."
                        }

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

                db.commit()

                return {
                    "success": True,
                    "message": "Booking approved successfully.",
                    "booking_id": booking_id,
                    "booking_status": "Confirmed",
                    "reviewed_by": faculty_user_id
                }

            # ==========================================
            # STEP 8: REJECT BOOKING
            # ==========================================

            if decision == "reject":

                # Pending requests never deducted equipment stock.
                # Rejection therefore changes only the booking record.
                # Update booking status.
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

                db.commit()

                return {
                    "success": True,
                    "message": "Booking rejected successfully.",
                    "booking_id": booking_id,
                    "booking_status": "Rejected",
                    "rejection_reason": rejection_reason,
                    "reviewed_by": faculty_user_id
                }

    except Exception as error:
        db.rollback()

        print(
            f"[BOOKING REVIEW ERROR] {type(error).__name__}: {error}",
            flush=True
        )

        return {
            "success": False,
            "message": "Booking review failed.",
            "error": str(error)
        }
