
from sqlalchemy import text

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


def cancel_booking(db, booking_id, current_user):
    """
    Cancel a future Pending or Confirmed booking.

    - Students and Teams can cancel only their own bookings.
    - Equipment is restored only when cancelling a Confirmed booking.
    - Pending requests do not reserve equipment.
    - The booking history is retained.
    - A booking cannot be cancelled more than once.
    """

    try:
        user_id = current_user["user_id"]

        user_role = str(
            current_user["user_role"]
        ).strip().lower()

        allowed_roles = (
            "student",
            "team",
            "sports club / team",
            "sports club",
        )

        if user_role not in allowed_roles:
            return {
                "success": False,
                "message": (
                    "Only Students and Sports Club / Team users "
                    "can cancel their own bookings."
                )
            }

        # ==========================================
        # STEP 1: GET RESOURCE DETAILS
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
        # STEP 2: ACQUIRE RESOURCE LOCKS
        # ==========================================

        with resource_manager.acquire_resources(
            resource_ids,
            owner="BOOKING CANCELLATION " + str(user_id)
        ):

            # ==========================================
            # STEP 3: LOCK BOOKING ROW
            # ==========================================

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

            # ==========================================
            # STEP 4: CHECK BOOKING STATUS
            # ==========================================

            if booking["booking_status"] not in (
                "Pending",
                "Confirmed"
            ):
                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Pending or Confirmed bookings "
                        "can be cancelled. "
                        f"Current status: {booking['booking_status']}."
                    )
                }

            # ==========================================
            # STEP 5: CHECK FUTURE BOOKING
            # ==========================================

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

            # ==========================================
            # STEP 6: RESTORE EQUIPMENT STOCK
            # ==========================================

            if (
                booking["booking_status"] == "Confirmed"
                and booking["equipment_id"]
                and booking["equipment_quantity"] > 0
            ):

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

                restored_quantity = (
                    equipment["available_quantity"]
                    + booking["equipment_quantity"]
                )

                if restored_quantity > equipment["total_quantity"]:
                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Equipment stock restoration would "
                            "exceed total quantity. "
                            "Booking was not cancelled."
                        )
                    }

                db.execute(
                    text("""
                        UPDATE equipment
                        SET available_quantity = :available_quantity
                        WHERE equipment_id = :equipment_id
                    """),
                    {
                        "available_quantity": restored_quantity,
                        "equipment_id": booking["equipment_id"]
                    }
                )

            # ==========================================
            # STEP 7: UPDATE BOOKING STATUS
            # ==========================================

            result = db.execute(
                text("""
                    UPDATE bookings
                    SET booking_status = 'Cancelled'
                    WHERE booking_id = :booking_id
                      AND user_id = :user_id
                      AND booking_status IN (
                          'Pending',
                          'Confirmed'
                      )
                """),
                {
                    "booking_id": booking_id,
                    "user_id": user_id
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

            # ==========================================
            # STEP 8: COMMIT TRANSACTION
            # ==========================================

            db.commit()

            return {
                "success": True,
                "message": "Booking cancelled successfully.",
                "booking_id": booking_id,
                "booking_status": "Cancelled",
                "equipment_restored": (
                    booking["equipment_quantity"]
                    if booking["booking_status"] == "Confirmed" and booking["equipment_id"]
                    else 0
                )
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
            "message": "Booking cancellation failed.",
            "error": str(error)
        }
