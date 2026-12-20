from datetime import time, timedelta, datetime, date
from zoneinfo import ZoneInfo

from backend.app.engines.filtering_engine import (
    get_available_facilities,
    get_available_time_slots,
    filter_by_sport,
    filter_by_capacity,
    filter_by_equipment
)


# ==================================================
# HELPER: NORMALIZE TIME
# ==================================================

def time_to_seconds(value):
    """Convert supported time values into seconds since midnight."""

    if isinstance(value, timedelta):
        total_seconds = value.total_seconds()
        if total_seconds < 0 or total_seconds >= 86400 or not total_seconds.is_integer():
            raise ValueError("Invalid time value.")
        return int(total_seconds)

    if isinstance(value, datetime):
        value = value.time()

    if isinstance(value, time):
        return value.hour * 3600 + value.minute * 60 + value.second

    if isinstance(value, str):
        value = value.strip()
        for time_format in ("%H:%M:%S", "%H:%M"):
            try:
                parsed = datetime.strptime(value, time_format)
                return parsed.hour * 3600 + parsed.minute * 60 + parsed.second
            except ValueError:
                continue
        raise ValueError("Invalid time format. Use HH:MM or HH:MM:SS.")

    if isinstance(value, int) and not isinstance(value, bool):
        if not 0 <= value < 86400:
            raise ValueError("Invalid time value.")
        return value

    raise ValueError("Unsupported time value.")


# ==================================================
# HELPER: VALIDATE DATE
# ==================================================

def validate_booking_date(value):
    """Parse a booking date and reject dates before today in India."""

    if isinstance(value, datetime):
        booking_date = value.date()
    elif isinstance(value, date):
        booking_date = value
    else:
        try:
            booking_date = date.fromisoformat(str(value).strip())
        except (TypeError, ValueError):
            raise ValueError("Invalid booking date. Use YYYY-MM-DD format.")

    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()
    if booking_date < today:
        raise ValueError("Past booking dates are not allowed.")

    return booking_date


# ==================================================
# 1. GET SUITABLE FACILITIES
# ==================================================

def get_suitable_facilities(db, sport, participants):
    """Filter active facilities progressively by sport and capacity."""

    if not isinstance(sport, str) or not sport.strip():
        raise ValueError("Sport is required.")

    if (
        not isinstance(participants, int)
        or isinstance(participants, bool)
        or participants <= 0
    ):
        raise ValueError("Participants must be greater than zero.")

    facilities = get_available_facilities(db)
    sport_facilities = filter_by_sport(facilities, sport.strip())
    return filter_by_capacity(sport_facilities, participants)


# ==================================================
# 2. GET FREE TIME SLOTS FOR A FACILITY
# ==================================================

def get_free_time_slots(
    db,
    booking_date,
    facility_id=None,
    start_time=None,
    end_time=None
):
    """Return available slots after date, time and conflict filtering."""

    booking_date = validate_booking_date(booking_date)

    if (start_time is None) != (end_time is None):
        raise ValueError("Both start_time and end_time must be provided.")

    if start_time is not None:
        start_seconds = time_to_seconds(start_time)
        end_seconds = time_to_seconds(end_time)
        if start_seconds >= end_seconds:
            raise ValueError("End time must be after start time.")

    return get_available_time_slots(
        db=db,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time,
        facility_id=facility_id
    )


# ==================================================
# 3. GET AVAILABLE EQUIPMENT
# ==================================================

def get_available_equipment(
    db,
    sport,
    booking_date,
    start_time,
    end_time,
    equipment_quantity=1
):
    """Retrieve compatible equipment without reserving or deducting stock."""

    if not isinstance(sport, str) or not sport.strip():
        raise ValueError("Sport is required.")

    if (
        not isinstance(equipment_quantity, int)
        or isinstance(equipment_quantity, bool)
        or equipment_quantity <= 0
    ):
        raise ValueError("Equipment quantity must be greater than zero.")

    booking_date = validate_booking_date(booking_date)
    start_seconds = time_to_seconds(start_time)
    end_seconds = time_to_seconds(end_time)

    if start_seconds >= end_seconds:
        raise ValueError("End time must be after start time.")

    return filter_by_equipment(
        db=db,
        sport=sport.strip(),
        required_quantity=equipment_quantity,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time
    )


# ==================================================
# 4. FIND FEASIBLE BOOKING OPTIONS
# ==================================================

def find_feasible_options(
    db,
    sport,
    participants,
    booking_date,
    start_time,
    end_time,
    equipment_quantity=1
):
    """Return feasible facility/slot/equipment combinations; do not book."""

    if not isinstance(sport, str) or not sport.strip():
        raise ValueError("Sport is required.")

    if (
        not isinstance(participants, int)
        or isinstance(participants, bool)
        or participants <= 0
    ):
        raise ValueError("Participants must be greater than zero.")

    if (
        not isinstance(equipment_quantity, int)
        or isinstance(equipment_quantity, bool)
        or equipment_quantity < 0
    ):
        raise ValueError("Equipment quantity cannot be negative.")

    booking_date = validate_booking_date(booking_date)
    start_seconds = time_to_seconds(start_time)
    end_seconds = time_to_seconds(end_time)

    if start_seconds >= end_seconds:
        raise ValueError("End time must be after start time.")

    facilities = get_suitable_facilities(
        db=db,
        sport=sport.strip(),
        participants=participants
    )
    if not facilities:
        return []

    if equipment_quantity > 0:
        equipment_options = get_available_equipment(
            db=db,
            sport=sport,
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            equipment_quantity=equipment_quantity
        )
        if not equipment_options:
            return []
    else:
        equipment_options = []

    feasible_options = []
    for facility in facilities:
        available_slots = get_free_time_slots(
            db=db,
            booking_date=booking_date,
            facility_id=facility["facility_id"],
            start_time=start_time,
            end_time=end_time
        )
        if not available_slots:
            continue

        feasible_options.append({
            "facility": facility,
            "equipment_options": equipment_options,
            "available_time_slots": available_slots
        })

    return feasible_options
