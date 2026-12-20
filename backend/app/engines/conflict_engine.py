from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import text


# ==================================================
# COMMON VALIDATION
# ==================================================

def validate_booking_date(value):
    """Validate booking date using Indian Standard Time."""

    if isinstance(value, datetime):
        value = value.date()

    elif not isinstance(value, date):
        try:
            value = date.fromisoformat(str(value).strip())
        except (TypeError, ValueError):
            raise ValueError(
                "Invalid booking date. Use YYYY-MM-DD format."
            )

    today = datetime.now(
        ZoneInfo("Asia/Kolkata")
    ).date()

    if value < today:
        raise ValueError(
            "Past booking dates are not allowed."
        )

    return value


def normalize_time(value):
    """Normalize supported time values into datetime.time."""

    if isinstance(value, datetime):
        return value.time()

    if isinstance(value, time):
        return value

    if isinstance(value, timedelta):
        seconds = value.total_seconds()

        if (
            seconds < 0
            or seconds >= 86400
            or not seconds.is_integer()
        ):
            raise ValueError("Invalid time value.")

        seconds = int(seconds)
        hours, remainder = divmod(seconds, 3600)
        minutes, seconds = divmod(remainder, 60)

        return time(hours, minutes, seconds)

    if isinstance(value, str):
        value = value.strip()

        for fmt in ("%H:%M:%S", "%H:%M"):
            try:
                return datetime.strptime(
                    value, fmt
                ).time()
            except ValueError:
                continue

    raise ValueError(
        "Invalid time format. Use HH:MM or HH:MM:SS."
    )


# ==================================================
# FACILITY TIME AVAILABILITY
# ==================================================

def is_facility_time_available(
    db,
    facility_id,
    booking_date,
    start_time,
    end_time,
    exclude_booking_id=None
):
    """
    Check facility availability.

    Pending and Confirmed bookings block overlapping
    facility time intervals.
    """

    booking_date = validate_booking_date(booking_date)

    start_time = normalize_time(start_time)
    end_time = normalize_time(end_time)

    if start_time >= end_time:
        raise ValueError(
            "End time must be after start time."
        )

    query = text("""
        SELECT COUNT(*)
        FROM bookings
        WHERE facility_id = :facility_id
          AND booking_date = :booking_date
          AND booking_status IN ('Pending', 'Confirmed')
          AND start_time < :end_time
          AND end_time > :start_time
          AND (
              :exclude_booking_id IS NULL
              OR booking_id != :exclude_booking_id
          )
    """)

    count = db.execute(
        query,
        {
            "facility_id": facility_id,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time,
            "exclude_booking_id": exclude_booking_id
        }
    ).scalar()

    return (count or 0) == 0


# ==================================================
# CONFLICT DETECTION ENGINE
# ==================================================

def detect_conflicts(
    db,
    sport,
    participants,
    facility_id,
    booking_date,
    start_time,
    end_time,
    equipment_id=None,
    equipment_quantity=0,
    exclude_booking_id=None
):
    """
    Detect booking conflicts.

    Checks:
        1. Booking date validity.
        2. Time interval validity.
        3. Participant validity.
        4. Facility existence.
        5. Facility capacity.
        6. Facility active status.
        7. Facility availability.
        8. Facility sport compatibility.
        9. Pending and Confirmed booking overlap.
        10. Equipment existence and status.
        11. Equipment sport compatibility.
        12. Equipment stock availability and integrity.

    This function only detects conflicts.
    It does not deduct or reserve equipment.
    """

    conflicts = []

    # ==================================================
    # STEP 1: VALIDATE BOOKING DATE
    # ==================================================

    try:
        booking_date = validate_booking_date(
            booking_date
        )

    except ValueError as error:
        return [{
            "type": "Booking Date Conflict",
            "message": str(error)
        }]

    # ==================================================
    # STEP 2: VALIDATE TIME INTERVAL
    # ==================================================

    try:
        normalized_start = normalize_time(start_time)
        normalized_end = normalize_time(end_time)

    except (TypeError, ValueError):
        return [{
            "type": "Time-Slot Conflict",
            "message": (
                "Invalid time format. "
                "Use HH:MM or HH:MM:SS."
            )
        }]

    if normalized_start >= normalized_end:
        return [{
            "type": "Time-Slot Conflict",
            "message": "End time must be after start time."
        }]

    # ==================================================
    # STEP 3: VALIDATE PARTICIPANTS
    # ==================================================

    if (
        not isinstance(participants, int)
        or isinstance(participants, bool)
        or participants <= 0
    ):
        return [{
            "type": "Capacity Conflict",
            "message": "Participants must be greater than zero."
        }]

    # ==================================================
    # STEP 4: VALIDATE SPORT
    # ==================================================

    if not isinstance(sport, str) or not sport.strip():
        return [{
            "type": "Sport Conflict",
            "message": "Sport is required."
        }]

    # ==================================================
    # STEP 5: VALIDATE FACILITY
    # ==================================================

    facility = db.execute(
        text("""
            SELECT
                facility_id,
                capacity,
                sport_type,
                facility_status,
                availability
            FROM facilities
            WHERE facility_id = :facility_id
        """),
        {
            "facility_id": facility_id
        }
    ).mappings().first()

    if facility is None:
        return [{
            "type": "Facility Conflict",
            "message": "Selected facility does not exist."
        }]

    if (
        facility["capacity"] is None
        or facility["capacity"] < participants
    ):
        conflicts.append({
            "type": "Capacity Conflict",
            "message": "Facility capacity is insufficient."
        })

    if (
        str(facility["facility_status"] or "").strip().lower()
        != "active"
    ):
        conflicts.append({
            "type": "Facility Conflict",
            "message": "Selected facility is inactive."
        })

    if (
        str(facility["availability"] or "").strip().lower()
        != "available"
    ):
        conflicts.append({
            "type": "Facility Conflict",
            "message": "Selected facility is unavailable."
        })

    if (
        str(facility["sport_type"] or "").strip().lower()
        != sport.strip().lower()
    ):
        conflicts.append({
            "type": "Sport Conflict",
            "message": (
                "Facility does not support the selected sport."
            )
        })

    # ==================================================
    # STEP 6: CHECK FACILITY TIME CONFLICT
    # ==================================================

    if not is_facility_time_available(
        db=db,
        facility_id=facility_id,
        booking_date=booking_date,
        start_time=normalized_start,
        end_time=normalized_end,
        exclude_booking_id=exclude_booking_id
    ):
        conflicts.append({
            "type": "Facility/Resource Conflict",
            "message": (
                "Facility is already booked or has a pending "
                "booking during this time."
            )
        })

    # ==================================================
    # STEP 7: VALIDATE EQUIPMENT
    # ==================================================

    if equipment_id:

        if (
            not isinstance(equipment_quantity, int)
            or isinstance(equipment_quantity, bool)
            or equipment_quantity <= 0
        ):
            conflicts.append({
                "type": "Equipment Conflict",
                "message": (
                    "Equipment quantity must be greater than zero."
                )
            })

            return conflicts

        equipment = db.execute(
            text("""
                SELECT
                    equipment_id,
                    sport_type,
                    equipment_status,
                    available_quantity,
                    total_quantity
                FROM equipment
                WHERE equipment_id = :equipment_id
            """),
            {
                "equipment_id": equipment_id
            }
        ).mappings().first()

        if equipment is None:
            conflicts.append({
                "type": "Equipment Conflict",
                "message": "Selected equipment does not exist."
            })

        else:

            if (
                str(equipment["equipment_status"] or "").strip().lower()
                != "active"
            ):
                conflicts.append({
                    "type": "Equipment Conflict",
                    "message": "Selected equipment is inactive."
                })

            if (
                str(equipment["sport_type"] or "").strip().lower()
                != sport.strip().lower()
            ):
                conflicts.append({
                    "type": "Equipment Conflict",
                    "message": (
                        "Equipment does not match the selected sport."
                    )
                })

            available = equipment["available_quantity"]
            total = equipment["total_quantity"]

            if (
                available is None
                or total is None
                or available < 0
                or total < 0
                or available > total
            ):
                conflicts.append({
                    "type": "Equipment Conflict",
                    "message": (
                        "Equipment stock is inconsistent. "
                        "Contact the administrator."
                    )
                })

            elif available < equipment_quantity:
                conflicts.append({
                    "type": "Equipment Conflict",
                    "message": "Insufficient equipment available."
                })

    elif equipment_quantity not in (0, None):
        conflicts.append({
            "type": "Equipment Conflict",
            "message": (
                "Equipment quantity must be zero when "
                "no equipment is selected."
            )
        })

    # ==================================================
    # STEP 8: RETURN CONFLICT RESULTS
    # ==================================================

    return conflicts