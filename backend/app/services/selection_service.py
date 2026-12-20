
from datetime import date, datetime, time, timedelta
from sqlalchemy import text

from backend.app.engines.dsa_engine import (
    get_suitable_facilities,
    get_available_equipment,
    time_to_seconds
)
from backend.app.engines.filtering_engine import get_available_time_slots


# ==================================================
# COMMON VALIDATION
# ==================================================

def validate_date(value):
    try:
        if isinstance(value, datetime):
            return value.date()

        if isinstance(value, date):
            return value

        return date.fromisoformat(str(value).strip())

    except (TypeError, ValueError):
        raise ValueError(
            "Invalid booking date. Use YYYY-MM-DD format."
        )


def validate_time(value):
    try:
        # Handle datetime values.
        if isinstance(value, datetime):
            value = value.time()

        # Handle MySQL TIME values returned as timedelta.
        if isinstance(value, timedelta):
            total_seconds = value.total_seconds()

            if (
                total_seconds < 0
                or total_seconds >= 86400
                or not total_seconds.is_integer()
            ):
                raise ValueError

            total_seconds = int(total_seconds)

            hours, remainder = divmod(total_seconds, 3600)
            minutes, seconds = divmod(remainder, 60)

            return (
                f"{hours:02d}:"
                f"{minutes:02d}:"
                f"{seconds:02d}"
            )

        # Handle Python time objects.
        if isinstance(value, time):
            return value.strftime("%H:%M:%S")

        # Handle string values.
        value = str(value).strip()

        parts = value.split(":")

        if len(parts) not in (2, 3):
            raise ValueError

        # Normalize single-digit hours.
        if len(parts[0]) == 1:
            value = "0" + value

        parsed_time = time.fromisoformat(value)

        return parsed_time.strftime("%H:%M:%S")

    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            "Invalid time. Use HH:MM or HH:MM:SS format."
        )


def validate_participants(value):
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value <= 0
    ):
        raise ValueError(
            "Participants must be greater than zero."
        )


def validate_equipment_quantity(value):
    if value is None:
        return 0

    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or value < 0
    ):
        raise ValueError(
            "Equipment quantity must be a non-negative integer."
        )

    return value


# ==================================================
# 1. GET AVAILABLE SPORTS
# ==================================================

def get_sports(db):
    query = text("""
        SELECT DISTINCT sport_type
        FROM facilities
        WHERE LOWER(TRIM(availability)) = 'available'
          AND LOWER(TRIM(facility_status)) = 'active'
          AND sport_type IS NOT NULL
          AND TRIM(sport_type) != ''
        ORDER BY sport_type
    """)

    return [
        row["sport_type"]
        for row in db.execute(query).mappings()
    ]


# ==================================================
# 2. GET SUITABLE FACILITIES
# ==================================================

def get_facilities(db, sport, participants):
    sport = str(sport or "").strip()

    if not sport:
        raise ValueError("Sport is required.")

    validate_participants(participants)

    return get_suitable_facilities(
        db=db,
        sport=sport,
        participants=participants
    )


def select_facilities(db, request):
    if not isinstance(request, dict):
        raise ValueError(
            "Invalid facility selection request."
        )

    facilities = get_facilities(
        db=db,
        sport=request.get("sport"),
        participants=request.get("participants")
    )

    return {
        "success": True,
        "message": "Suitable facilities retrieved successfully.",
        "total": len(facilities),
        "facilities": facilities
    }


# ==================================================
# 3. GET AVAILABLE TIMESLOTS
# ==================================================

def get_timeslots(
    db,
    booking_date,
    facility_id=None,
    start_time=None,
    end_time=None
):
    booking_date = validate_date(booking_date)

    if start_time is not None:
        start_time = validate_time(start_time)

    if end_time is not None:
        end_time = validate_time(end_time)

    if (start_time is None) != (end_time is None):
        raise ValueError(
            "Both start_time and end_time must be provided."
        )

    if start_time is not None and (
        time_to_seconds(start_time)
        >= time_to_seconds(end_time)
    ):
        raise ValueError(
            "End time must be after start time."
        )

    # Ensures the minimum default slots exist for the
    # requested facility and booking date.
    return get_available_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id,
        start_time=start_time,
        end_time=end_time
    )


def select_timeslots(db, request):
    if not isinstance(request, dict):
        raise ValueError(
            "Invalid timeslot selection request."
        )

    booking_date = request.get("booking_date")
    facility_id = request.get("facility_id")

    if not booking_date:
        raise ValueError("Booking date is required.")

    if not facility_id:
        raise ValueError("Facility ID is required.")

    slots = get_timeslots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id,
        start_time=request.get("start_time"),
        end_time=request.get("end_time")
    )

    return {
        "success": True,
        "message": "Available timeslots retrieved successfully.",
        "total": len(slots),
        "timeslots": slots
    }


# ==================================================
# 4. GET AVAILABLE EQUIPMENT
# ==================================================

def get_equipment(
    db,
    sport,
    booking_date,
    start_time,
    end_time,
    equipment_quantity=1
):
    sport = str(sport or "").strip()

    if not sport:
        raise ValueError("Sport is required.")

    booking_date = validate_date(booking_date)

    start_time = validate_time(start_time)
    end_time = validate_time(end_time)

    if (
        time_to_seconds(start_time)
        >= time_to_seconds(end_time)
    ):
        raise ValueError(
            "End time must be after start time."
        )

    equipment_quantity = validate_equipment_quantity(
        equipment_quantity
    )

    if equipment_quantity <= 0:
        return []

    return get_available_equipment(
        db=db,
        sport=sport,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time,
        equipment_quantity=equipment_quantity
    )


def select_equipment(db, request):
    if not isinstance(request, dict):
        raise ValueError(
            "Invalid equipment selection request."
        )

    sport = str(request.get("sport") or "").strip()
    booking_date = request.get("booking_date")
    slot_id = request.get("slot_id")

    quantity = validate_equipment_quantity(
        request.get("equipment_quantity", 1)
    )

    if not sport:
        raise ValueError("Sport is required.")

    if not booking_date:
        raise ValueError("Booking date is required.")

    if not slot_id:
        raise ValueError("Timeslot ID is required.")

    # Validate the requested booking date.
    booking_date = validate_date(booking_date)

    # Retrieve the selected timeslot directly from MySQL.
    slot = db.execute(
        text("""
            SELECT
                booking_date,
                start_time,
                end_time
            FROM timeslots
            WHERE slot_id = :slot_id
              AND booking_date = :booking_date
              AND LOWER(TRIM(slot_status)) = 'available'
        """),
        {
            "slot_id": slot_id,
            "booking_date": booking_date
        }
    ).mappings().first()

    if slot is None:
        return {
            "success": True,
            "message": (
                "No available equipment for the selected timeslot."
            ),
            "total": 0,
            "equipment": []
        }

    # Convert database time values into HH:MM:SS.
    start_time = validate_time(slot["start_time"])
    end_time = validate_time(slot["end_time"])

    equipment = get_equipment(
        db=db,
        sport=sport,
        booking_date=slot["booking_date"],
        start_time=start_time,
        end_time=end_time,
        equipment_quantity=quantity
    )

    return {
        "success": True,
        "message": "Available equipment retrieved successfully.",
        "total": len(equipment),
        "equipment": equipment
    }
