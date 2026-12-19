
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from datetime import datetime
from uuid import uuid4

from backend.app.engines.conflict_engine import (
    detect_conflicts,
    is_facility_time_available
)

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==========================================
# NORMALIZE TIME
# ==========================================

def normalize_time(value):
    """Convert HH:MM or HH:MM:SS into HH:MM:SS."""

    for fmt in ("%H:%M", "%H:%M:%S"):
        try:
            return datetime.strptime(
                str(value), fmt
            ).strftime("%H:%M:%S")
        except ValueError:
            continue

    raise ValueError("Invalid time format.")


# ==========================================
# GET EXISTING BOOKING
# ==========================================

def get_existing_booking(db, request_id):

    return db.execute(
        text("""
            SELECT
                b.booking_id,
                b.request_id,
                b.user_id,
                b.sport_type,
                b.booking_date,
                b.start_time,
                b.end_time,
                b.participants,
                b.equipment_id,
                b.equipment_quantity,
                b.facility_id,
                b.booking_status,
                f.facility_name,
                e.equipment_name
            FROM bookings b
            LEFT JOIN facilities f
                ON b.facility_id = f.facility_id
            LEFT JOIN equipment e
                ON b.equipment_id = e.equipment_id
            WHERE b.request_id = :request_id
        """),
        {"request_id": request_id}
    ).mappings().first()


# ==========================================
# CHECK DUPLICATE REQUEST DETAILS
# ==========================================

def same_request(existing, request):

    return (
        str(existing["user_id"]) == str(request["user_id"])
        and existing["sport_type"].lower() == request["sport"].lower()
        and str(existing["booking_date"]) == str(request["booking_date"])
        and normalize_time(existing["start_time"]) == request["start_time"]
        and normalize_time(existing["end_time"]) == request["end_time"]
        and existing["participants"] == request["participants"]
        and existing["equipment_id"] == request["equipment_id"]
        and existing["equipment_quantity"] == request["equipment_quantity"]
        and existing["facility_id"] == request["facility_id"]
    )


# ==========================================
# RETURN EXISTING BOOKING RESPONSE
# ==========================================

def existing_booking_response(existing, request):

    if not same_request(existing, request):
        return {
            "success": False,
            "message": (
                "Request ID has already been used "
                "for different booking details."
            )
        }

    return {
        "success": True,
        "message": "This request has already been processed.",
        "booking_id": existing["booking_id"],
        "facility": existing["facility_name"],
        "equipment": existing["equipment_name"],
        "booking_status": existing["booking_status"]
    }


# ==========================================
# CREATE PENDING BOOKING
# ==========================================

def confirm_booking(db, request):
    """
    Create a Pending booking request.

    Pending bookings do not reserve facility time or equipment stock.
    Faculty approval revalidates and atomically reserves resources.
    """

    try:

        # ==================================
        # STEP 1: VALIDATE REQUEST
        # ==================================

        request_id = request.get("request_id")

        if not request_id or len(request_id) > 64:
            return {
                "success": False,
                "message": "A valid request ID is required."
            }

        required_fields = [
            "user_id",
            "sport",
            "booking_date",
            "start_time",
            "end_time",
            "participants",
            "facility_id"
        ]

        for field in required_fields:
            if request.get(field) is None:
                return {
                    "success": False,
                    "message": f"Missing required field: {field}"
                }

        start_time = normalize_time(request["start_time"])
        end_time = normalize_time(request["end_time"])

        if start_time >= end_time:
            return {
                "success": False,
                "message": "End time must be after start time."
            }

        if request["participants"] <= 0:
            return {
                "success": False,
                "message": "Participants must be greater than zero."
            }

        equipment_id = request.get("equipment_id") or None
        equipment_quantity = request.get("equipment_quantity") or 0

        if equipment_id is None:
            equipment_quantity = 0

        elif equipment_quantity <= 0:
            return {
                "success": False,
                "message": "Equipment quantity must be greater than zero."
            }

        normalized_request = {
            **request,
            "start_time": start_time,
            "end_time": end_time,
            "equipment_id": equipment_id,
            "equipment_quantity": equipment_quantity
        }

        # ==================================
        # STEP 2: ACQUIRE RESOURCE LOCKS
        # ==================================

        resource_ids = [
            "facility:" + str(request["facility_id"])
        ]

        if equipment_id:
            resource_ids.append(
                "equipment:" + str(equipment_id)
            )

        with resource_manager.acquire_resources(
            resource_ids,
            owner="BOOKING REQUEST " + str(request["user_id"])
        ):

            # ==================================
            # STEP 3: CHECK DUPLICATE REQUEST
            # ==================================

            existing = get_existing_booking(db, request_id)

            if existing:

                result = existing_booking_response(
                    existing,
                    normalized_request
                )

                db.rollback()
                return result

            # ==================================
            # STEP 4: VALIDATE ACTIVE USER
            # ==================================

            user = db.execute(
                text("""
                    SELECT user_id, user_role
                    FROM users
                    WHERE user_id = :user_id
                      AND account_status = 'Active'
                      AND password_hash IS NOT NULL
                """),
                {
                    "user_id": request["user_id"]
                }
            ).first()

            if user is None:
                db.rollback()
                return {
                    "success": False,
                    "message": "Active user does not exist."
                }

            user_role = str(user["user_role"]).strip().lower()
            if user_role not in ("student", "coach"):
                db.rollback()
                return {
                    "success": False,
                    "message": "Only Student and Coach accounts can create bookings."
                }
            immediate_confirm = user_role == "coach"

            # ==================================
            # STEP 5: LOCK FACILITY
            # ==================================

            facility = db.execute(
                text("""
                    SELECT
                        facility_id,
                        facility_name,
                        location,
                        capacity,
                        availability,
                        facility_status,
                        sport_type
                    FROM facilities
                    WHERE facility_id = :facility_id
                    FOR UPDATE
                """),
                {
                    "facility_id": request["facility_id"]
                }
            ).mappings().first()

            if facility is None:
                db.rollback()
                return {
                    "success": False,
                    "message": "Selected facility does not exist."
                }

            if (
                str(facility["availability"]).lower() != "available"
                or str(facility["facility_status"]).lower() != "active"
            ):
                db.rollback()
                return {
                    "success": False,
                    "message": "Selected facility is not available."
                }

            if facility["capacity"] < request["participants"]:
                db.rollback()
                return {
                    "success": False,
                    "message": "Facility capacity is insufficient."
                }

            if (
                facility["sport_type"].lower()
                != request["sport"].lower()
            ):
                db.rollback()
                return {
                    "success": False,
                    "message": "Facility does not support the selected sport."
                }

            # ==================================
            # STEP 6: LOCK EXACT TIMESLOT
            # ==================================

            slot = db.execute(
                text("""
                    SELECT
                        slot_id,
                        slot_status
                    FROM timeslots
                    WHERE facility_id = :facility_id
                      AND booking_date = :booking_date
                      AND start_time = :start_time
                      AND end_time = :end_time
                    FOR UPDATE
                """),
                {
                    "facility_id": request["facility_id"],
                    "booking_date": request["booking_date"],
                    "start_time": start_time,
                    "end_time": end_time
                }
            ).mappings().first()

            if slot is None:
                db.rollback()
                return {
                    "success": False,
                    "message": "Matching timeslot does not exist."
                }

            if str(slot["slot_status"]).lower() != "available":
                db.rollback()
                return {
                    "success": False,
                    "message": "Selected timeslot is not available."
                }

            slot_id = slot["slot_id"]

            # ==================================
            # STEP 7: CHECK FACILITY CONFLICTS
            # ==================================

            if not is_facility_time_available(
                db,
                request["facility_id"],
                request["booking_date"],
                start_time,
                end_time
            ):
                db.rollback()
                return {
                    "success": False,
                    "message": (
                        "Facility is already reserved "
                        "during this time."
                    )
                }

            # ==================================
            # STEP 8: LOCK AND VALIDATE EQUIPMENT
            # ==================================

            equipment = None

            if equipment_id:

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
                        "equipment_id": equipment_id
                    }
                ).mappings().first()

                if equipment is None:
                    db.rollback()
                    return {
                        "success": False,
                        "message": "Selected equipment does not exist."
                    }

                if (
                    str(equipment["equipment_status"]).lower()
                    != "active"
                ):
                    db.rollback()
                    return {
                        "success": False,
                        "message": "Selected equipment is not active."
                    }

                if (
                    equipment["sport_type"].lower()
                    != request["sport"].lower()
                ):
                    db.rollback()
                    return {
                        "success": False,
                        "message": (
                            "Equipment does not match "
                            "the selected sport."
                        )
                    }

                if (
                    equipment["available_quantity"]
                    < equipment_quantity
                ):
                    db.rollback()
                    return {
                        "success": False,
                        "message": "Insufficient equipment available."
                    }

            # ==================================
            # STEP 9: DETECT RESOURCE CONFLICTS
            # ==================================

            conflicts = detect_conflicts(
                db=db,
                sport=request["sport"],
                participants=request["participants"],
                facility_id=request["facility_id"],
                booking_date=request["booking_date"],
                start_time=start_time,
                end_time=end_time,
                equipment_id=equipment_id,
                equipment_quantity=equipment_quantity
            )

            if conflicts:
                db.rollback()
                return {
                    "success": False,
                    "message": "Booking rejected due to resource conflicts.",
                    "conflicts": conflicts
                }

            # ==================================
            # STEP 10: GENERATE BOOKING ID
            # ==================================

            booking_id = str(uuid4())

            # ==================================
            # STEP 11: COACH BOOKINGS RESERVE STOCK IMMEDIATELY
            # ==================================
            # This update is in the same DB transaction as the booking insert.
            if immediate_confirm and equipment_id and equipment_quantity > 0:
                changed = db.execute(
                    text("""
                        UPDATE equipment
                        SET available_quantity = available_quantity - :quantity
                        WHERE equipment_id = :equipment_id
                          AND available_quantity >= :quantity
                          AND equipment_status = 'Active'
                    """),
                    {
                        "quantity": equipment_quantity,
                        "equipment_id": equipment_id
                    }
                )
                if changed.rowcount != 1:
                    db.rollback()
                    return {
                        "success": False,
                        "message": "Equipment stock changed. Please refresh and try again."
                    }

            booking_status = "Confirmed" if immediate_confirm else "Pending"

            # ==================================
            # STEP 12: INSERT BOOKING
            # ==================================

            db.execute(
                text("""
                    INSERT INTO bookings (
                        booking_id,
                        request_id,
                        user_id,
                        facility_id,
                        slot_id,
                        sport_type,
                        booking_date,
                        start_time,
                        end_time,
                        participants,
                        equipment_id,
                        equipment_required,
                        equipment_quantity,
                        booking_status
                    )
                    VALUES (
                        :booking_id,
                        :request_id,
                        :user_id,
                        :facility_id,
                        :slot_id,
                        :sport_type,
                        :booking_date,
                        :start_time,
                        :end_time,
                        :participants,
                        :equipment_id,
                        :equipment_required,
                        :equipment_quantity,
                        :booking_status
                    )
                """),
                {
                    "booking_id": booking_id,
                    "request_id": request_id,
                    "user_id": request["user_id"],
                    "facility_id": request["facility_id"],
                    "slot_id": slot_id,
                    "sport_type": request["sport"],
                    "booking_date": request["booking_date"],
                    "start_time": start_time,
                    "end_time": end_time,
                    "participants": request["participants"],
                    "equipment_id": equipment_id,
                    "equipment_required": (
                        "Yes" if equipment_id else "No"
                    ),
                    "equipment_quantity": equipment_quantity,
                    "booking_status": booking_status
                }
            )

            # ==================================
            # STEP 13: COMMIT BOOKING
            # ==================================

            db.commit()

            return {
                "success": True,
                "message": (
                    (
                        "Coach booking confirmed successfully."
                        if immediate_confirm
                        else "Booking request submitted successfully. Waiting for Faculty approval."
                    ),
                "booking_id": booking_id,
                "request_id": request_id,
                "facility": facility["facility_name"],
                "equipment": (
                    equipment["equipment_name"] if equipment else None
                ),
                "equipment_required": (
                    "Yes" if equipment else "No"
                ),
                "booking_status": booking_status
            }

    except IntegrityError:
        db.rollback()

        return {
            "success": False,
            "message": (
                "Duplicate request or database "
                "constraint violation."
            )
        }

    except Exception as error:
        db.rollback()

        print(
            f"[BOOKING ERROR] {type(error).__name__}: {error}",
            flush=True
        )

        return {
            "success": False,
            "message": "Booking request failed.",
            "error": str(error)
        }
