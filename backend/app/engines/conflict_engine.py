
from sqlalchemy import text


# ==========================================
# FACILITY TIME AVAILABILITY
# ==========================================

def is_facility_time_available(
    db,
    facility_id,
    booking_date,
    start_time,
    end_time,
    exclude_booking_id=None
):
    """
    Only Confirmed bookings block facility time.

    Pending, Rejected and Cancelled bookings
    do not block availability.
    """

    if start_time >= end_time:
        return False

    query = text("""
        SELECT COUNT(*)
        FROM bookings
        WHERE facility_id = :facility_id
          AND booking_date = :booking_date
          AND booking_status = 'Confirmed'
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

    return count == 0


# ==========================================
# CONFLICT DETECTION ENGINE
# ==========================================

def detect_conflicts(
    db,
    sport,
    participants,
    facility_id,
    booking_date,
    start_time,
    end_time,
    equipment_id=None,
    equipment_quantity=0
):
    """
    Detect capacity, confirmed facility bookings
    and equipment stock conflicts.
    """

    conflicts = []

    if start_time >= end_time:
        conflicts.append({
            "type": "Time-Slot Conflict",
            "message": "End time must be after start time."
        })
        return conflicts

    # Facility capacity
    capacity = db.execute(
        text("""
            SELECT capacity
            FROM facilities
            WHERE facility_id = :facility_id
        """),
        {"facility_id": facility_id}
    ).scalar()

    if capacity is None or participants > capacity:
        conflicts.append({
            "type": "Capacity Conflict",
            "message": "Facility capacity is insufficient."
        })

    # Only confirmed bookings cause conflicts.
    if not is_facility_time_available(
        db=db,
        facility_id=facility_id,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time
    ):
        conflicts.append({
            "type": "Facility/Resource Conflict",
            "message": "Facility is already booked during this time."
        })

    # Equipment stock
    if equipment_id and equipment_quantity > 0:

        equipment = db.execute(
            text("""
                SELECT
                    available_quantity,
                    equipment_status
                FROM equipment
                WHERE equipment_id = :equipment_id
                FOR UPDATE
            """),
            {"equipment_id": equipment_id}
        ).mappings().first()

        if equipment is None:
            conflicts.append({
                "type": "Equipment Conflict",
                "message": "Selected equipment does not exist."
            })

        elif (
            str(equipment["equipment_status"]).lower() != "active"
            or equipment["available_quantity"] < equipment_quantity
        ):
            conflicts.append({
                "type": "Equipment Conflict",
                "message": "Insufficient equipment available."
            })

    return conflicts
