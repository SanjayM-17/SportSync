
from sqlalchemy import text
from datetime import time, timedelta

from backend.app.engines.filtering_engine import (
    get_available_facilities,
    filter_by_sport,
    filter_by_capacity,
    get_available_time_slots,
    filter_by_equipment
)


# ==========================================
# HELPER: CHECK FACILITY TIME CONFLICT
# ==========================================

def has_facility_time_conflict(
    db,
    facility_id,
    booking_date,
    start_time,
    end_time
):
    """
    Only Confirmed bookings block facility availability.
    """

    conflict = db.execute(
        text("""
            SELECT booking_id
            FROM bookings
            WHERE facility_id = :facility_id
              AND booking_date = :booking_date
              AND booking_status = 'Confirmed'
              AND start_time < :end_time
              AND end_time > :start_time
            LIMIT 1
        """),
        {
            "facility_id": facility_id,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time
        }
    ).first()

    return conflict is not None

# ==========================================
# 1. GET SUITABLE FACILITIES
# ==========================================

def select_facilities(db, request):

    sport = request["sport"].strip()
    participants = request["participants"]
    booking_date = request["booking_date"]

    if participants <= 0:
        raise ValueError(
            "Participants must be greater than zero."
        )

    facilities = get_available_facilities(db)

    sport_facilities = filter_by_sport(
        facilities,
        sport
    )

    suitable_facilities = filter_by_capacity(
        sport_facilities,
        participants
    )

    return {
        "success": True,
        "message": "Suitable facilities retrieved.",
        "sport": sport,
        "participants": participants,
        "booking_date": str(booking_date),
        "total": len(suitable_facilities),
        "facilities": suitable_facilities
    }


# ==========================================
# 2. GET AVAILABLE TIMESLOTS
# ==========================================
def select_timeslots(db, request):

    facility_id = request["facility_id"]
    booking_date = request["booking_date"]

    facility = db.execute(
        text("""
            SELECT
                facility_id,
                facility_name,
                availability,
                facility_status
            FROM facilities
            WHERE facility_id = :facility_id
        """),
        {"facility_id": facility_id}
    ).mappings().first()

    if facility is None:
        return {
            "success": False,
            "message": "Selected facility does not exist.",
            "timeslots": []
        }

    if (
        str(facility["availability"]).lower() != "available"
        or str(facility["facility_status"]).lower() != "active"
    ):
        return {
            "success": False,
            "message": "Selected facility is not available.",
            "timeslots": []
        }

    available_timeslots = get_available_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id
    )

    filtered_timeslots = []

    for timeslot in available_timeslots:

        slot_id = timeslot.get("slot_id")

        if slot_id is None:
            continue

        slot = db.execute(
            text("""
                SELECT
                    slot_id,
                    start_time,
                    end_time,
                    slot_status
                FROM timeslots
                WHERE slot_id = :slot_id
                  AND facility_id = :facility_id
                  AND booking_date = :booking_date
            """),
            {
                "slot_id": slot_id,
                "facility_id": facility_id,
                "booking_date": booking_date
            }
        ).mappings().first()

        if slot is None:
            continue

        if str(slot["slot_status"]).lower() != "available":
            continue

        start_seconds = time_to_seconds(slot["start_time"])
        end_seconds = time_to_seconds(slot["end_time"])

        if start_seconds >= end_seconds:
            continue

        start_time = format_time(slot["start_time"])
        end_time = format_time(slot["end_time"])

        conflict_exists = has_facility_time_conflict(
            db=db,
            facility_id=facility_id,
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time
        )

        if not conflict_exists:

            timeslot["start_time"] = start_time
            timeslot["end_time"] = end_time

            filtered_timeslots.append(timeslot)

    return {
        "success": True,
        "message": "Available timeslots retrieved.",
        "facility_id": facility_id,
        "facility_name": facility["facility_name"],
        "booking_date": str(booking_date),
        "total": len(filtered_timeslots),
        "timeslots": filtered_timeslots
    }

# ==========================================
# 3. GET COMPATIBLE EQUIPMENT
# ==========================================

def select_equipment(db, request):

    sport = request["sport"].strip()
    booking_date = request["booking_date"]
    slot_id = request["slot_id"]

    slot = db.execute(
        text("""
            SELECT
                slot_id,
                booking_date,
                start_time,
                end_time,
                slot_status
            FROM timeslots
            WHERE slot_id = :slot_id
              AND booking_date = :booking_date
        """),
        {
            "slot_id": slot_id,
            "booking_date": booking_date
        }
    ).mappings().first()

    if slot is None:
        return {
            "success": False,
            "message": "Selected timeslot does not exist.",
            "equipment": []
        }

    if str(slot["slot_status"]).lower() != "available":
        return {
            "success": False,
            "message": "Selected timeslot is not available.",
            "equipment": []
        }

    start_seconds = time_to_seconds(slot["start_time"])
    end_seconds = time_to_seconds(slot["end_time"])

    if start_seconds >= end_seconds:
        return {
            "success": False,
            "message": "Invalid timeslot.",
            "equipment": []
        }

    start_time = format_time(slot["start_time"])
    end_time = format_time(slot["end_time"])

    equipment_options = filter_by_equipment(
        db=db,
        sport=sport,
        required_quantity=1,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time
    )

    return {
        "success": True,
        "message": "Compatible equipment retrieved.",
        "sport": sport,
        "booking_date": str(booking_date),
        "slot_id": slot_id,
        "start_time": start_time,
        "end_time": end_time,
        "total": len(equipment_options),
        "equipment": equipment_options
    }


def time_to_seconds(value):
    if isinstance(value, timedelta):
        return int(value.total_seconds())

    if isinstance(value, time):
        return (
            value.hour * 3600
            + value.minute * 60
            + value.second
        )

    if isinstance(value, str):
        parts = value.split(":")
        return (
            int(parts[0]) * 3600
            + int(parts[1]) * 60
            + int(float(parts[2]))
        )

    return int(value)


def format_time(value):
    seconds = time_to_seconds(value)

    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    remaining_seconds = seconds % 60

    return f"{hours:02d}:{minutes:02d}:{remaining_seconds:02d}"