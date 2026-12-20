
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from datetime import date, datetime, time, timedelta
from uuid import uuid4
from zoneinfo import ZoneInfo

from backend.app.engines.conflict_engine import (
    detect_conflicts,
    is_facility_time_available
)

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==================================================
# NORMALIZE TIME
# ==================================================

def normalize_time(value):
    """
    Normalize supported SQL/Python time values to HH:MM:SS.

    Supports datetime.time, datetime.datetime, datetime.timedelta,
    and strings in HH:MM or HH:MM:SS format.
    """

    if isinstance(value, datetime):
        return value.time().strftime("%H:%M:%S")

    if isinstance(value, time):
        return value.strftime("%H:%M:%S")

    if isinstance(value, timedelta):
        total_seconds = value.total_seconds()

        if (
            total_seconds < 0
            or total_seconds >= 86400
            or not total_seconds.is_integer()
        ):
            raise ValueError("Invalid time value.")

        total_seconds = int(total_seconds)

        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    if isinstance(value, str):
        value = value.strip()

        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.strptime(
                    value, fmt
                ).strftime("%H:%M:%S")
            except ValueError:
                continue

    raise ValueError(
        "Invalid time format. Use HH:MM or HH:MM:SS."
    )


# ==================================================
# VALIDATE BOOKING DATE
# ==================================================

def validate_booking_date(value):
    """
    Validate booking date strictly using Indian Standard Time.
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
            "Bookings cannot be made for past dates."
        )

    return booking_date


# ==================================================
# GET EXISTING BOOKING
# ==================================================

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


# ==================================================
# COMPARE DUPLICATE REQUEST
# ==================================================

def same_request(existing, request):

    return (
        str(existing["user_id"]) == str(request["user_id"])

        and str(existing["sport_type"]).strip().lower()
        == str(request["sport"]).strip().lower()

        and str(existing["booking_date"])
        == str(request["booking_date"])

        and normalize_time(existing["start_time"])
        == request["start_time"]

        and normalize_time(existing["end_time"])
        == request["end_time"]

        and existing["participants"]
        == request["participants"]

        and str(existing["equipment_id"] or "")
        == str(request["equipment_id"] or "")

        and (existing["equipment_quantity"] or 0)
        == request["equipment_quantity"]

        and str(existing["facility_id"])
        == str(request["facility_id"])
    )


# ==================================================
# EXISTING BOOKING RESPONSE
# ==================================================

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
        "request_id": existing["request_id"],
        "facility": existing["facility_name"],
        "equipment": existing["equipment_name"],
        "booking_status": existing["booking_status"]
    }


# ==================================================
# CONFIRM BOOKING
# ==================================================

def confirm_booking(db, request):
    """
    Student:
        Booking status = Pending.
        Equipment is not deducted.

    Coach:
        Booking status = Confirmed.
        Equipment is deducted immediately.

    Faculty and Administrator:
        Cannot submit bookings through this function.
    """

    try:

        # ==========================================
        # STEP 1: VALIDATE REQUEST
        # ==========================================

        if not isinstance(request, dict):

            return {
                "success": False,
                "message": "Invalid booking request."
            }

        request_id = request.get("request_id")

        if (
            not isinstance(request_id, str)
            or not request_id.strip()
            or len(request_id.strip()) > 36
        ):

            return {
                "success": False,
                "message": (
                    "A valid request ID is required "
                    "(maximum 36 characters)."
                )
            }

        request_id = request_id.strip()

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

        # ==========================================
        # STEP 1A: VALIDATE BOOKING DATE
        # ==========================================

        try:
            booking_date = validate_booking_date(
                request["booking_date"]
            )

            request["booking_date"] = booking_date

        except (ValueError, TypeError) as error:

            return {
                "success": False,
                "message": str(error)
            }

        # ==========================================
        # STEP 1B: VALIDATE SPORT
        # ==========================================

        sport = str(request["sport"]).strip()

        if not sport:

            return {
                "success": False,
                "message": "Sport is required."
            }

        # ==========================================
        # STEP 1C: VALIDATE TIME
        # ==========================================

        start_time = normalize_time(request["start_time"])
        end_time = normalize_time(request["end_time"])

        if start_time >= end_time:

            return {
                "success": False,
                "message": "End time must be after start time."
            }

        # ==========================================
        # STEP 1D: VALIDATE PARTICIPANTS
        # ==========================================

        participants = request["participants"]

        if (
            not isinstance(participants, int)
            or isinstance(participants, bool)
            or participants <= 0
        ):

            return {
                "success": False,
                "message": "Participants must be greater than zero."
            }

        # ==========================================
        # STEP 1E: VALIDATE EQUIPMENT
        # ==========================================

        equipment_id = request.get("equipment_id") or None

        equipment_quantity = request.get(
            "equipment_quantity",
            1 if equipment_id else 0
        )

        if equipment_quantity is None:
            equipment_quantity = 1 if equipment_id else 0

        if equipment_id is None:

            equipment_quantity = 0

        elif (
            not isinstance(equipment_quantity, int)
            or isinstance(equipment_quantity, bool)
            or equipment_quantity <= 0
        ):

            return {
                "success": False,
                "message": (
                    "Equipment quantity must be greater than zero."
                )
            }

        normalized_request = {
            **request,
            "request_id": request_id,
            "sport": sport,
            "start_time": start_time,
            "end_time": end_time,
            "equipment_id": equipment_id,
            "equipment_quantity": equipment_quantity
        }

        # ==========================================
        # STEP 2: ACQUIRE RESOURCE LOCKS
        # ==========================================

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

            # ======================================
            # STEP 3: CHECK DUPLICATE REQUEST
            # ======================================

            existing = get_existing_booking(
                db,
                request_id
            )

            if existing:

                result = existing_booking_response(
                    existing,
                    normalized_request
                )

                db.rollback()

                return result

            # ======================================
            # STEP 4: VALIDATE ACTIVE USER
            # ======================================

            user = db.execute(
                text("""
                    SELECT
                        user_id,
                        user_role
                    FROM users
                    WHERE user_id = :user_id
                      AND account_status = 'Active'
                      AND password_hash IS NOT NULL
                    FOR UPDATE
                """),
                {
                    "user_id": request["user_id"]
                }
            ).mappings().first()

            if user is None:

                db.rollback()

                return {
                    "success": False,
                    "message": "Active user does not exist."
                }

            user_role = str(
                user["user_role"] or ""
            ).strip().lower()

            if user_role not in {"student", "coach"}:

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Only Students and Coaches can submit "
                        "booking requests."
                    )
                }

            booking_status = (
                "Pending"
                if user_role == "student"
                else "Confirmed"
            )

            # ======================================
            # STEP 5: LOCK AND VALIDATE FACILITY
            # ======================================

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
                str(facility["availability"] or "").strip().lower()
                != "available"

                or str(
                    facility["facility_status"] or ""
                ).strip().lower() != "active"
            ):

                db.rollback()

                return {
                    "success": False,
                    "message": "Selected facility is not available."
                }

            if (
                facility["capacity"] is None
                or facility["capacity"] < participants
            ):

                db.rollback()

                return {
                    "success": False,
                    "message": "Facility capacity is insufficient."
                }

            if (
                str(facility["sport_type"] or "").strip().lower()
                != sport.lower()
            ):

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Facility does not support the selected sport."
                    )
                }

            # ======================================
            # STEP 6: LOCK EXACT TIMESLOT
            # ======================================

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
                    "booking_date": booking_date,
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

            if (
                str(slot["slot_status"] or "").strip().lower()
                != "available"
            ):

                db.rollback()

                return {
                    "success": False,
                    "message": "Selected timeslot is not available."
                }

            slot_id = slot["slot_id"]

            # ======================================
            # STEP 7: CHECK FACILITY TIME CONFLICT
            # ======================================

            if not is_facility_time_available(
                db=db,
                facility_id=request["facility_id"],
                booking_date=booking_date,
                start_time=start_time,
                end_time=end_time
            ):

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Facility is already reserved during this time."
                    )
                }

            # ======================================
            # STEP 8: LOCK AND VALIDATE EQUIPMENT
            # ======================================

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
                    str(
                        equipment["equipment_status"] or ""
                    ).strip().lower() != "active"
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": "Selected equipment is not active."
                    }

                if (
                    str(equipment["sport_type"] or "").strip().lower()
                    != sport.lower()
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Equipment does not match the selected sport."
                        )
                    }

                available = equipment["available_quantity"]
                total = equipment["total_quantity"]

                if (
                    available is None
                    or total is None
                    or available < 0
                    or total < 0
                    or available > total
                ):

                    db.rollback()

                    return {
                        "success": False,
                        "message": "Equipment stock is inconsistent."
                    }

                if available < equipment_quantity:

                    db.rollback()

                    return {
                        "success": False,
                        "message": "Insufficient equipment available."
                    }

            # ======================================
            # STEP 9: DETECT RESOURCE CONFLICTS
            # ======================================

            conflicts = detect_conflicts(
                db=db,
                sport=sport,
                participants=participants,
                facility_id=request["facility_id"],
                booking_date=booking_date,
                start_time=start_time,
                end_time=end_time,
                equipment_id=equipment_id,
                equipment_quantity=equipment_quantity
            )

            if conflicts:

                db.rollback()

                return {
                    "success": False,
                    "message": (
                        "Booking rejected due to resource conflicts."
                    ),
                    "conflicts": conflicts
                }

            # ======================================
            # STEP 10: GENERATE BOOKING ID
            # ======================================

            booking_id = str(uuid4())

            # ======================================
            # STEP 11: DEDUCT EQUIPMENT FOR COACH
            # ======================================

            if (
                equipment_id
                and booking_status == "Confirmed"
            ):

                update_result = db.execute(
                    text("""
                        UPDATE equipment
                        SET available_quantity =
                            available_quantity - :quantity
                        WHERE equipment_id = :equipment_id
                          AND available_quantity >= :quantity
                          AND LOWER(TRIM(equipment_status)) = 'active'
                    """),
                    {
                        "quantity": equipment_quantity,
                        "equipment_id": equipment_id
                    }
                )

                if update_result.rowcount != 1:

                    db.rollback()

                    return {
                        "success": False,
                        "message": (
                            "Equipment stock changed. "
                            "Please try again."
                        )
                    }

            # ======================================
            # STEP 12: INSERT BOOKING
            # ======================================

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
                    "sport_type": sport,
                    "booking_date": booking_date,
                    "start_time": start_time,
                    "end_time": end_time,
                    "participants": participants,
                    "equipment_id": equipment_id,
                    "equipment_required": (
                        "Yes" if equipment_id else "No"
                    ),
                    "equipment_quantity": equipment_quantity,
                    "booking_status": booking_status
                }
            )

            # ======================================
            # STEP 13: COMMIT TRANSACTION
            # ======================================

            db.commit()

            # ======================================
            # STEP 14: RETURN RESPONSE
            # ======================================

            if user_role == "student":

                message = (
                    "Booking request submitted successfully. "
                    "Waiting for Faculty approval."
                )

            else:

                message = (
                    "Coach booking confirmed successfully."
                )

            return {
                "success": True,
                "message": message,
                "booking_id": booking_id,
                "request_id": request_id,
                "facility": facility["facility_name"],
                "equipment": (
                    equipment["equipment_name"]
                    if equipment else None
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
                "Duplicate request or database constraint violation."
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
            "message": "Booking request failed."
        }
