
from sqlalchemy import text


# ==========================================
# 1. GET ACTIVE AND AVAILABLE FACILITIES
# ==========================================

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
        WHERE LOWER(availability) = 'available'
          AND LOWER(facility_status) = 'active'
        ORDER BY facility_name
    """)

    return [
        dict(row)
        for row in db.execute(query).mappings()
    ]


# ==========================================
# 2. FILTER FACILITIES BY SPORT
# ==========================================

def filter_by_sport(facilities, sport):

    return [
        facility for facility in facilities
        if facility["sport_type"]
        and facility["sport_type"].strip().lower()
        == sport.strip().lower()
    ]


# ==========================================
# 3. FILTER FACILITIES BY CAPACITY
# ==========================================

def filter_by_capacity(facilities, participants):

    if participants <= 0:
        raise ValueError(
            "Participants must be greater than zero."
        )

    return [
        facility for facility in facilities
        if facility["capacity"] is not None
        and facility["capacity"] >= participants
    ]


# ==========================================
# 4. GET AVAILABLE TIME SLOTS
# ==========================================

def get_available_time_slots(
    db,
    booking_date,
    start_time=None,
    end_time=None,
    facility_id=None
):
    if (start_time is None) != (end_time is None):
        raise ValueError(
            "Both start_time and end_time must be provided."
        )

    if start_time is not None and start_time >= end_time:
        raise ValueError(
            "End time must be after start time."
        )

    query = text("""
        SELECT
            t.slot_id,
            t.facility_id,
            t.booking_date,
            t.start_time,
            t.end_time,
            t.slot_status
        FROM timeslots t
        WHERE t.booking_date = :booking_date
          AND LOWER(t.slot_status) = 'available'
          AND (:facility_id IS NULL OR t.facility_id = :facility_id)
          AND (
              :start_time IS NULL
              OR (
                  t.start_time <= :start_time
                  AND t.end_time >= :end_time
              )
          )
          AND NOT EXISTS (
            SELECT 1
            FROM bookings b
            WHERE b.facility_id = t.facility_id
            AND b.booking_date = t.booking_date
            AND b.booking_status = 'Confirmed'
            AND b.start_time < t.end_time
            AND b.end_time > t.start_time
        )
        ORDER BY t.start_time
    """)

    params = {
        "booking_date": booking_date,
        "facility_id": facility_id,
        "start_time": start_time,
        "end_time": end_time
    }

    result = db.execute(query, params)

    return [
        dict(row)
        for row in result.mappings().all()
    ]
# ==========================================
# 6. FILTER EQUIPMENT BY SPORT AND QUANTITY
# ==========================================

def filter_by_equipment(
    db,
    sport,
    required_quantity,
    booking_date=None,
    start_time=None,
    end_time=None
):

    if required_quantity <= 0:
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

    if start_time >= end_time:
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
        WHERE LOWER(e.sport_type) = LOWER(:sport)
          AND LOWER(e.equipment_status) = 'active'
          AND e.available_quantity >= :required_quantity
        ORDER BY e.equipment_name
    """)

    result = db.execute(
        query,
        {
            "sport": sport,
            "required_quantity": required_quantity,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time
        }
    )

    return [
        dict(row)
        for row in result.mappings()
    ]
def debug_timeslot_query(db, facility_id, booking_date):

    slots = get_available_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id
    )

    return {
        "count": len(slots),
        "slots": slots
    }