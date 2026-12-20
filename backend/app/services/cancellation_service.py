
from sqlalchemy import text

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==================================================
# CANCEL BOOKING
# ==================================================

def cancel_booking(db, booking_id, current_user):
    """
    Cancel a future Pending or Confirmed booking.

    Student and Coach:
        - Can cancel only their own bookings.

    Equipment:
        - Pending: No equipment restoration.
        - Confirmed: Restore reserved quantity exactly once.

    Booking history is retained.
    """

    try:

        # ==========================================
        # STEP 1: VALIDATE USER
        # ==========================================

        if not isinstance(current_user, dict):

            return {
                "success": False,
                "message": "Invalid user information."
            }

        user_id = current_user.get("user_id")

        user_role = str(
            current_user.get("user_role", "")
        ).strip().lower()

        if not user_id:

            return {
                "success": False,
                "message": "User ID is required."
            }

        if user_role not in {"student", "coach"}:

            return {
                "success": False,
                "message": (
                    "Only Students and Coaches can "
                    "cancel their own bookings."
                )
            }

        # ==========================================
        # STEP 2: GET RESOURCE DETAILS
        # ==========================================

        initial_booking = db.execute(
            text("""
                SELECT
                    booking_id,
                    facility_id,
                    equipment_id
                FROM bookings
                WHERE booking_id = :booking_id
                  AND user_id = :user_id
            """),
            {
                "booking_id": booking_id,
                "user_id": user_id
            }
        ).mappings().first()

        if initial_booking is None:

            db.rollback()

            return {
                "success": False,
                "message": "Booking not found or access denied."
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
            owner="BOOKING CANCELLATION " + str(user_id)
        ):

            # ======================================
            # STEP 4: LOCK BOOKING ROW
            # ======================================

            booking = db.execute(
                text("""
                    SELECT
                        booking_id,
                        user_id,
                        booking_date,
                        start_time,
                        equipment_id,
                        equipment_quantity,
                        booking_status
                    FROM bookings
                    WHERE booking_id = :booking_id
                      AND user_id = :user_id
                    FOR UPDATE
                """),
                {
                    "booking_id": booking_id,
                    "user_id": user_id
                }
            ).mappings().first()

            if booking is None:

                db.rollback()

                return {
                    "success": False,
                    "message": "Booking not found or access denied."
                }

            # ======================================
            # STEP 5: VALIDATE BOOKING STATUS
            # ======================================

            booking_status = booking["booking_status"]

            if booking_status not in ("Pending", "Confirmed"):

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Pending or Confirmed bookings "
                        "can be cancelled. "
                        f"Current status: {booking_status}."
                    )
                }

            # ======================================
            # STEP 6: CHECK FUTURE BOOKING
            # ======================================

            is_future = db.execute(
                text("""
                    SELECT
                        CASE
                            WHEN TIMESTAMP(
                                :booking_date,
                                :start_time
                            ) > NOW()
                            THEN 1
                            ELSE 0
                        END
                """),
                {
                    "booking_date": booking["booking_date"],
                    "start_time": booking["start_time"]
                }
            ).scalar()

            if not is_future:

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Past or already-started bookings "
                        "cannot be cancelled."
                    )
                }

            # ======================================
            # STEP 7: RESTORE CONFIRMED EQUIPMENT
            # ======================================

            equipment_restored = 0

            if (
                booking_status == "Confirmed"
                and booking["equipment_id"]
            ):

                quantity = booking["equipment_quantity"] or 0

                if (
                    not isinstance(quantity, int)
                    or isinstance(quantity, bool)
                    or quantity <= 0
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Invalid reserved equipment quantity. "
                            "Booking was not cancelled."
                        )
                    }

                equipment = db.execute(
                    text("""
                        SELECT
                            equipment_id,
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
                            "Equipment record not found. "
                            "Booking was not cancelled."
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
                        "message": (
                            "Equipment stock is inconsistent. "
                            "Booking was not cancelled."
                        )
                    }

                restored_quantity = (
                    available_quantity + quantity
                )

                if restored_quantity > total_quantity:

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Equipment restoration would exceed "
                            "total stock. Booking was not cancelled."
                        )
                    }

                update_equipment = db.execute(
                    text("""
                        UPDATE equipment
                        SET available_quantity =
                            available_quantity + :quantity
                        WHERE equipment_id = :equipment_id
                          AND available_quantity >= 0
                          AND available_quantity + :quantity
                              <= total_quantity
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
                            "Equipment restoration failed. "
                            "Booking was not cancelled."
                        )
                    }

                equipment_restored = quantity

            # ======================================
            # STEP 8: UPDATE BOOKING STATUS
            # ======================================

            result = db.execute(
                text("""
                    UPDATE bookings
                    SET booking_status = 'Cancelled'
                    WHERE booking_id = :booking_id
                      AND user_id = :user_id
                      AND booking_status = :booking_status
                """),
                {
                    "booking_id": booking_id,
                    "user_id": user_id,
                    "booking_status": booking_status
                }
            )

            if result.rowcount != 1:

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Booking cancellation failed. "
                        "Please refresh and try again."
                    )
                }

            # ======================================
            # STEP 9: COMMIT TRANSACTION
            # ======================================

            db.commit()

            # ======================================
            # STEP 10: RETURN RESPONSE
            # ======================================

            return {
                "success": True,
                "message": "Booking cancelled successfully.",
                "booking_id": booking_id,
                "previous_status": booking_status,
                "booking_status": "Cancelled",
                "equipment_restored": equipment_restored
            }

    except Exception as error:

        db.rollback()

        print(
            f"[BOOKING CANCELLATION ERROR] "
            f"{type(error).__name__}: {error}",
            flush=True
        )

        return {
            "success": False,
            "message": "Booking cancellation failed."
        }
