
from sqlalchemy import text
from datetime import time, timedelta, datetime, date
from zoneinfo import ZoneInfo

from backend.app.services.resource_management_service import (
    ensure_default_timeslots
)


# ==================================================
# 1. HELPER: CONVERT TIME TO SECONDS
# ==================================================

def time_to_seconds(value):

    if isinstance(value, timedelta):

        total_seconds = value.total_seconds()

        if (
            total_seconds < 0
            or total_seconds >= 86400
            or not total_seconds.is_integer()
        ):
            raise ValueError("Invalid time value.")

        return int(total_seconds)

    if isinstance(value, datetime):
        value = value.time()

    if isinstance(value, time):

        return (
            value.hour * 3600
            + value.minute * 60
            + value.second
        )

    if isinstance(value, str):

        value = value.strip()

        for time_format in ("%H:%M:%S", "%H:%M"):

            try:

                parsed = datetime.strptime(
                    value,
                    time_format
                )

                return (
                    parsed.hour * 3600
                    + parsed.minute * 60
                    + parsed.second
                )

            except ValueError:
                continue

        raise ValueError(
            "Invalid time format. Use HH:MM or HH:MM:SS."
        )

    if isinstance(value, int) and not isinstance(value, bool):

        if not 0 <= value < 86400:
            raise ValueError("Invalid time value.")

        return value

    raise ValueError("Unsupported time value.")


# ==================================================
# 2. HELPER: NORMALIZE TIME
# ==================================================

def normalize_time(value):

    if value is None:
        return None

    seconds = time_to_seconds(value)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    remaining_seconds = seconds % 60

    return (
        f"{hours:02d}:"
        f"{minutes:02d}:"
        f"{remaining_seconds:02d}"
    )


# ==================================================
# 3. HELPER: NORMALIZE DATE
# ==================================================

def normalize_date(value):

    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    try:

        return date.fromisoformat(
            str(value).strip()
        )

    except (TypeError, ValueError):

        raise ValueError(
            "Invalid booking date. Use YYYY-MM-DD format."
        )


# ==================================================
# 4. VALIDATE BOOKING DATE
# ==================================================

def validate_booking_date(value):

    booking_date = normalize_date(value)

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if booking_date < today:

        raise ValueError(
            "Booking date cannot be in the past."
        )

    return booking_date


# ==================================================
# 5. FORMAT DATABASE TIMESLOT ROWS
# ==================================================

def format_timeslot(row):

    slot = dict(row)

    if slot.get("start_time") is not None:

        slot["start_time"] = normalize_time(
            slot["start_time"]
        )

    if slot.get("end_time") is not None:

        slot["end_time"] = normalize_time(
            slot["end_time"]
        )

    if slot.get("booking_date") is not None:

        slot["booking_date"] = str(
            normalize_date(slot["booking_date"])
        )

    return slot


# ==================================================
# 6. GET ACTIVE AND AVAILABLE FACILITIES
# ==================================================

def get_available_facilities(db):

    query = text("""
        SELECT
            facility_id,
            facility_name,
            facility_type,
            sport_type,
            capacity,
            location,
            availability,
            facility_status
        FROM facilities
        WHERE LOWER(TRIM(availability)) = 'available'
          AND LOWER(TRIM(facility_status)) = 'active'
        ORDER BY facility_name
    """)

    result = db.execute(query).mappings()

    return [
        dict(row)
        for row in result
    ]


# ==================================================
# 7. FILTER FACILITIES BY SPORT
# ==================================================

def filter_by_sport(facilities, sport):

    if not isinstance(sport, str) or not sport.strip():

        raise ValueError("Sport is required.")

    selected_sport = sport.strip().lower()

    return [
        facility
        for facility in facilities
        if (
            facility.get("sport_type") is not None
            and str(
                facility["sport_type"]
            ).strip().lower() == selected_sport
        )
    ]


# ==================================================
# 8. FILTER FACILITIES BY CAPACITY
# ==================================================

def filter_by_capacity(facilities, participants):

    if (
        not isinstance(participants, int)
        or isinstance(participants, bool)
        or participants <= 0
    ):

        raise ValueError(
            "Participants must be greater than zero."
        )

    return [
        facility
        for facility in facilities
        if (
            facility.get("capacity") is not None
            and facility["capacity"] >= participants
        )
    ]


# ==================================================
# 9. GET AVAILABLE TIME SLOTS
# ==================================================

def get_available_time_slots(
    db,
    booking_date,
    start_time=None,
    end_time=None,
    facility_id=None
):
    """
    Retrieve available timeslots.

    Checks:
        - Booking date.
        - Facility availability.
        - Timeslot status.
        - Pending booking conflicts.
        - Confirmed booking conflicts.

    Generates default slots when required.
    """

    # ----------------------------------------------
    # STEP 1: VALIDATE DATE
    # ----------------------------------------------

    booking_date = validate_booking_date(
        booking_date
    )

    # ----------------------------------------------
    # STEP 2: VALIDATE TIME FILTERS
    # ----------------------------------------------

    if (start_time is None) != (end_time is None):

        raise ValueError(
            "Both start_time and end_time must be provided."
        )

    normalized_start = None
    normalized_end = None

    if start_time is not None:

        start_seconds = time_to_seconds(start_time)
        end_seconds = time_to_seconds(end_time)

        if start_seconds >= end_seconds:

            raise ValueError(
                "End time must be after start time."
            )

        normalized_start = normalize_time(start_time)
        normalized_end = normalize_time(end_time)

    # ----------------------------------------------
    # STEP 3: GET FACILITY IDS
    # ----------------------------------------------

    if facility_id:

        facility_ids = [facility_id]

    else:

        facilities = get_available_facilities(db)

        facility_ids = [
            row["facility_id"]
            for row in facilities
        ]

    # ----------------------------------------------
    # STEP 4: GENERATE DEFAULT TIMESLOTS
    # ----------------------------------------------

    try:

        for current_facility_id in facility_ids:

            ensure_default_timeslots(
                db=db,
                facility_id=current_facility_id,
                booking_date=booking_date,
                minimum_slots=6
            )

        if facility_ids:
            db.commit()

    except Exception:

        db.rollback()
        raise

    # ----------------------------------------------
    # STEP 5: BUILD SQL QUERY
    # ----------------------------------------------

    query = """
        SELECT
            t.slot_id,
            t.facility_id,
            t.booking_date,
            t.start_time,
            t.end_time,
            t.slot_status
        FROM timeslots t
        INNER JOIN facilities f
            ON t.facility_id = f.facility_id
        WHERE t.booking_date = :booking_date

          AND LOWER(TRIM(t.slot_status)) = 'available'

          AND LOWER(TRIM(f.facility_status)) = 'active'

          AND LOWER(TRIM(f.availability)) = 'available'

          AND NOT EXISTS (
              SELECT 1
              FROM bookings b
              WHERE b.facility_id = t.facility_id
                AND b.booking_date = t.booking_date
                AND LOWER(TRIM(b.booking_status))
                    IN ('pending', 'confirmed')
                AND b.start_time < t.end_time
                AND b.end_time > t.start_time
          )
    """

    params = {
        "booking_date": booking_date
    }

    # ----------------------------------------------
    # STEP 6: ADD FACILITY FILTER
    # ----------------------------------------------

    if facility_id:

        query += """
            AND t.facility_id = :facility_id
        """

        params["facility_id"] = facility_id

    # ----------------------------------------------
    # STEP 7: ADD TIME FILTER
    # ----------------------------------------------

    if normalized_start is not None:

        query += """
            AND t.start_time <= :start_time
            AND t.end_time >= :end_time
        """

        params["start_time"] = normalized_start
        params["end_time"] = normalized_end

    # ----------------------------------------------
    # STEP 8: SORT RESULTS
    # ----------------------------------------------

    query += """
        ORDER BY
            t.start_time,
            t.facility_id
    """

    # ----------------------------------------------
    # STEP 9: EXECUTE QUERY
    # ----------------------------------------------

    result = db.execute(
        text(query),
        params
    ).mappings()

    return [
        format_timeslot(row)
        for row in result
    ]


# ==================================================
# 10. FILTER EQUIPMENT BY SPORT AND QUANTITY
# ==================================================

def filter_by_equipment(
    db,
    sport,
    required_quantity,
    booking_date=None,
    start_time=None,
    end_time=None
):
    """
    Return active equipment compatible with the sport.

    This function only checks available stock.
    It does not reserve or deduct equipment.
    """

    if not isinstance(sport, str) or not sport.strip():

        raise ValueError("Sport is required.")

    if (
        not isinstance(required_quantity, int)
        or isinstance(required_quantity, bool)
        or required_quantity <= 0
    ):

        raise ValueError(
            "Equipment quantity must be greater than zero."
        )

    if (
        booking_date is None
        or start_time is None
        or end_time is None
    ):

        raise ValueError(
            "Booking date, start time and end time are required."
        )

    booking_date = validate_booking_date(
        booking_date
    )

    start_seconds = time_to_seconds(start_time)
    end_seconds = time_to_seconds(end_time)

    if start_seconds >= end_seconds:

        raise ValueError(
            "End time must be after start time."
        )

    query = text("""
        SELECT
            e.equipment_id,
            e.equipment_name,
            e.sport_type,
            e.total_quantity,
            e.available_quantity,
            e.equipment_status
        FROM equipment e
        WHERE LOWER(TRIM(e.sport_type)) = LOWER(:sport)

          AND LOWER(TRIM(e.equipment_status)) = 'active'

          AND e.total_quantity >= 0

          AND e.available_quantity >= 0

          AND e.available_quantity <= e.total_quantity

          AND e.available_quantity >= :required_quantity

        ORDER BY e.equipment_name
    """)

    result = db.execute(
        query,
        {
            "sport": sport.strip(),
            "required_quantity": required_quantity
        }
    ).mappings()

    return [
        dict(row)
        for row in result
    ]


# ==================================================
# 11. DEBUG TIMESLOT QUERY
# ==================================================

def debug_timeslot_query(
    db,
    facility_id,
    booking_date
):

    slots = get_available_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id
    )

    return {
        "count": len(slots),
        "slots": slots
    }
