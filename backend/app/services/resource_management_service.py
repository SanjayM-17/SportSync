from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo
from uuid import uuid4

from sqlalchemy import text

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==================================================
# COMMON HELPERS
# ==================================================

def generate_id(prefix):
    return f"{prefix}-{uuid4().hex[:20]}"


def parse_date(value):
    try:
        if isinstance(value, datetime):
            return value.date()
        if isinstance(value, date):
            return value
        return date.fromisoformat(str(value).strip())
    except (TypeError, ValueError):
        raise ValueError("Invalid date. Use YYYY-MM-DD format.")


def validate_not_past_date(booking_date):
    """Reject timeslot dates earlier than today's date in India."""
    today = datetime.now(ZoneInfo("Asia/Kolkata")).date()

    if booking_date < today:
        raise ValueError("Timeslots cannot be created for past dates.")

    return booking_date


def parse_time(value):
    try:
        if isinstance(value, datetime):
            return value.time().replace(microsecond=0)

        if isinstance(value, time):
            return value.replace(microsecond=0)

        if isinstance(value, timedelta):
            seconds = int(value.total_seconds())

            if seconds < 0 or seconds >= 24 * 60 * 60:
                raise ValueError

            hours, remainder = divmod(seconds, 3600)
            minutes, seconds = divmod(remainder, 60)

            return time(hours, minutes, seconds)

        return time.fromisoformat(
            str(value).strip()
        ).replace(microsecond=0)

    except (TypeError, ValueError, OverflowError):
        raise ValueError(
            "Invalid time. Use HH:MM or HH:MM:SS format."
        )


def format_time(value):
    return parse_time(value).strftime("%H:%M:%S")


def validate_non_negative_integer(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(
            f"{field_name} must be a non-negative integer."
        )


def commit_result(db, message, data=None):
    db.commit()

    result = {
        "success": True,
        "message": message
    }

    if data is not None:
        result["data"] = data

    return result


def get_record(db, query, params):
    return db.execute(
        text(query),
        params
    ).mappings().first()


def validate_positive_integer(value, field_name):
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise ValueError(
            f"{field_name} must be a positive integer."
        )


# ==================================================
# FACILITY MANAGEMENT
# ==================================================

def create_facility(db, data):
    facility_id = generate_id("FAC")

    facility_name = str(data.get("facility_name", "")).strip()
    facility_type = str(data.get("facility_type", "")).strip()
    sport_type = str(data.get("sport_type", "")).strip()
    location = str(data.get("location", "")).strip()

    if not all([facility_name, facility_type, sport_type, location]):
        raise ValueError("All facility details are required.")

    validate_positive_integer(data.get("capacity"), "Capacity")

    availability = data.get("availability", "Available")
    facility_status = data.get("facility_status", "Active")

    if availability not in {"Available", "Unavailable"}:
        raise ValueError("Invalid facility availability.")

    if facility_status not in {"Active", "Inactive", "Maintenance"}:
        raise ValueError("Invalid facility status.")

    values = {
        "facility_id": facility_id,
        "facility_name": facility_name,
        "facility_type": facility_type,
        "sport_type": sport_type,
        "capacity": data["capacity"],
        "location": location,
        "availability": availability,
        "facility_status": facility_status
    }

    with resource_manager.acquire_resources(
        [f"facility:{facility_id}"],
        owner="create_facility"
    ):
        try:
            db.execute(
                text("""
                    INSERT INTO facilities (
                        facility_id,
                        facility_name,
                        facility_type,
                        sport_type,
                        capacity,
                        location,
                        availability,
                        facility_status
                    )
                    VALUES (
                        :facility_id,
                        :facility_name,
                        :facility_type,
                        :sport_type,
                        :capacity,
                        :location,
                        :availability,
                        :facility_status
                    )
                """),
                values
            )

            return commit_result(
                db,
                "Facility created successfully.",
                values
            )

        except Exception:
            db.rollback()
            raise


def update_facility(db, facility_id, data):
    allowed_fields = {
        "facility_name",
        "facility_type",
        "sport_type",
        "capacity",
        "location",
        "availability",
        "facility_status"
    }

    updates = {
        key: value
        for key, value in data.items()
        if key in allowed_fields and value is not None
    }

    if not updates:
        raise ValueError("No facility fields provided for update.")

    for field in (
        "facility_name",
        "facility_type",
        "sport_type",
        "location"
    ):
        if field in updates:
            updates[field] = str(updates[field]).strip()

            if not updates[field]:
                raise ValueError(f"{field} cannot be empty.")

    if "capacity" in updates:
        validate_positive_integer(updates["capacity"], "Capacity")

    if "availability" in updates:
        if updates["availability"] not in {"Available", "Unavailable"}:
            raise ValueError("Invalid facility availability.")

    if "facility_status" in updates:
        if updates["facility_status"] not in {
            "Active",
            "Inactive",
            "Maintenance"
        }:
            raise ValueError("Invalid facility status.")

    with resource_manager.acquire_resources(
        [f"facility:{facility_id}"],
        owner="update_facility"
    ):
        try:
            facility = get_record(
                db,
                """
                    SELECT *
                    FROM facilities
                    WHERE facility_id = :facility_id
                    FOR UPDATE
                """,
                {"facility_id": facility_id}
            )

            if not facility:
                raise ValueError("Facility not found.")

            if "capacity" in updates:
                maximum_participants = db.execute(
                    text("""
                        SELECT COALESCE(MAX(participants), 0)
                        FROM bookings
                        WHERE facility_id = :facility_id
                        AND booking_status IN ('Pending', 'Confirmed')
                    """),
                    {"facility_id": facility_id}
                ).scalar() or 0

                if updates["capacity"] < maximum_participants:
                    raise ValueError(
                        "Capacity cannot be lower than the participants "
                        "in an existing Pending or Confirmed booking."
                    )

            assignments = ", ".join(
                f"{field} = :{field}"
                for field in updates
            )

            updates["facility_id"] = facility_id

            db.execute(
                text(f"""
                    UPDATE facilities
                    SET {assignments}
                    WHERE facility_id = :facility_id
                """),
                updates
            )

            return commit_result(
                db,
                "Facility updated successfully.",
                {
                    "facility_id": facility_id,
                    "updated_fields": [
                        key for key in updates
                        if key != "facility_id"
                    ]
                }
            )

        except Exception:
            db.rollback()
            raise


def delete_facility(db, facility_id):
    with resource_manager.acquire_resources(
        [f"facility:{facility_id}"],
        owner="deactivate_facility"
    ):
        try:
            facility = get_record(
                db,
                """
                    SELECT facility_id
                    FROM facilities
                    WHERE facility_id = :facility_id
                    FOR UPDATE
                """,
                {"facility_id": facility_id}
            )

            if not facility:
                raise ValueError("Facility not found.")

            db.execute(
                text("""
                    UPDATE facilities
                    SET
                        facility_status = 'Inactive',
                        availability = 'Unavailable'
                    WHERE facility_id = :facility_id
                """),
                {"facility_id": facility_id}
            )

            return commit_result(
                db,
                "Facility removed successfully. Booking history is preserved.",
                {"facility_id": facility_id}
            )

        except Exception:
            db.rollback()
            raise


# ==================================================
# TIMESLOT MANAGEMENT
# ==================================================

def validate_slot_overlap(
    db,
    facility_id,
    booking_date,
    start_time,
    end_time,
    exclude_slot_id=None
):
    if start_time >= end_time:
        raise ValueError("End time must be later than start time.")

    overlap = db.execute(
        text("""
            SELECT COUNT(*)
            FROM timeslots
            WHERE facility_id = :facility_id
            AND booking_date = :booking_date
            AND LOWER(TRIM(slot_status)) != 'unavailable'
            AND start_time < :end_time
            AND end_time > :start_time
            AND (
                :exclude_slot_id IS NULL
                OR slot_id != :exclude_slot_id
            )
        """),
        {
            "facility_id": facility_id,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time,
            "exclude_slot_id": exclude_slot_id
        }
    ).scalar() or 0

    if overlap:
        raise ValueError(
            "This timeslot overlaps with an existing timeslot."
        )

    booking_overlap = db.execute(
        text("""
            SELECT COUNT(*)
            FROM bookings
            WHERE facility_id = :facility_id
            AND booking_date = :booking_date
            AND LOWER(TRIM(booking_status)) IN ('pending', 'confirmed')
            AND start_time < :end_time
            AND end_time > :start_time
        """),
        {
            "facility_id": facility_id,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time
        }
    ).scalar() or 0

    if booking_overlap:
        raise ValueError(
            "This timeslot overlaps with an existing Pending "
            "or Confirmed booking."
        )


def create_timeslot(db, data):
    slot_id = generate_id("SLOT")

    booking_date = validate_not_past_date(
        parse_date(data["booking_date"])
    )

    start_time = parse_time(data["start_time"])
    end_time = parse_time(data["end_time"])

    if start_time >= end_time:
        raise ValueError("End time must be later than start time.")

    facility_id = data["facility_id"]
    slot_status = data.get("slot_status", "Available")

    if slot_status not in {"Available", "Booked", "Unavailable"}:
        raise ValueError("Invalid timeslot status.")

    with resource_manager.acquire_resources(
        [
            f"facility:{facility_id}",
            f"timeslot:{slot_id}"
        ],
        owner="create_timeslot"
    ):
        try:
            facility = get_record(
                db,
                """
                    SELECT facility_id
                    FROM facilities
                    WHERE facility_id = :facility_id
                    AND LOWER(TRIM(facility_status)) = 'active'
                    AND LOWER(TRIM(availability)) = 'available'
                    FOR UPDATE
                """,
                {"facility_id": facility_id}
            )

            if not facility:
                raise ValueError(
                    "Facility not found or unavailable."
                )

            validate_slot_overlap(
                db,
                facility_id,
                booking_date,
                start_time,
                end_time
            )

            db.execute(
                text("""
                    INSERT INTO timeslots (
                        slot_id,
                        facility_id,
                        booking_date,
                        start_time,
                        end_time,
                        slot_status
                    )
                    VALUES (
                        :slot_id,
                        :facility_id,
                        :booking_date,
                        :start_time,
                        :end_time,
                        :slot_status
                    )
                """),
                {
                    "slot_id": slot_id,
                    "facility_id": facility_id,
                    "booking_date": booking_date,
                    "start_time": start_time,
                    "end_time": end_time,
                    "slot_status": slot_status
                }
            )

            return commit_result(
                db,
                "Timeslot created successfully.",
                {
                    "slot_id": slot_id,
                    "facility_id": facility_id,
                    "booking_date": str(booking_date),
                    "start_time": format_time(start_time),
                    "end_time": format_time(end_time),
                    "slot_status": slot_status
                }
            )

        except Exception:
            db.rollback()
            raise


def ensure_default_timeslots(
    db,
    facility_id,
    booking_date,
    minimum_slots=6
):
    """
    Create missing one-hour slots until this facility has the
    required number of available slots for a date.

    Existing slots and bookings are preserved.
    New slots are created only between 06:00 and 22:00.
    The caller owns the transaction.
    """

    booking_date = validate_not_past_date(
        parse_date(booking_date)
    )

    validate_positive_integer(minimum_slots, "Minimum slots")

    facility = get_record(
        db,
        """
            SELECT facility_id
            FROM facilities
            WHERE facility_id = :facility_id
              AND LOWER(TRIM(facility_status)) = 'active'
              AND LOWER(TRIM(availability)) = 'available'
            FOR UPDATE
        """,
        {"facility_id": facility_id}
    )

    if not facility:
        raise ValueError("Facility not found or unavailable.")

    existing_count = db.execute(
        text("""
            SELECT COUNT(*)
            FROM timeslots t
            WHERE t.facility_id = :facility_id
              AND t.booking_date = :booking_date
              AND LOWER(TRIM(t.slot_status)) = 'available'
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
        """),
        {
            "facility_id": facility_id,
            "booking_date": booking_date
        }
    ).scalar() or 0

    created = []

    for hour in range(6, 22):
        if existing_count + len(created) >= minimum_slots:
            break

        start_time = time(hour, 0)
        end_time = time(hour + 1, 0)

        occupied_slot = db.execute(
            text("""
                SELECT COUNT(*)
                FROM timeslots
                WHERE facility_id = :facility_id
                  AND booking_date = :booking_date
                  AND LOWER(TRIM(slot_status)) != 'unavailable'
                  AND start_time < :end_time
                  AND end_time > :start_time
            """),
            {
                "facility_id": facility_id,
                "booking_date": booking_date,
                "start_time": start_time,
                "end_time": end_time
            }
        ).scalar() or 0

        occupied_booking = db.execute(
            text("""
                SELECT COUNT(*)
                FROM bookings
                WHERE facility_id = :facility_id
                  AND booking_date = :booking_date
                  AND LOWER(TRIM(booking_status))
                      IN ('pending', 'confirmed')
                  AND start_time < :end_time
                  AND end_time > :start_time
            """),
            {
                "facility_id": facility_id,
                "booking_date": booking_date,
                "start_time": start_time,
                "end_time": end_time
            }
        ).scalar() or 0

        if occupied_slot or occupied_booking:
            continue

        slot_id = generate_id("SLOT")

        db.execute(
            text("""
                INSERT INTO timeslots (
                    slot_id,
                    facility_id,
                    booking_date,
                    start_time,
                    end_time,
                    slot_status
                )
                VALUES (
                    :slot_id,
                    :facility_id,
                    :booking_date,
                    :start_time,
                    :end_time,
                    'Available'
                )
            """),
            {
                "slot_id": slot_id,
                "facility_id": facility_id,
                "booking_date": booking_date,
                "start_time": start_time,
                "end_time": end_time
            }
        )

        created.append({
            "slot_id": slot_id,
            "facility_id": facility_id,
            "booking_date": str(booking_date),
            "start_time": format_time(start_time),
            "end_time": format_time(end_time),
            "slot_status": "Available"
        })

    return {
        "created": created,
        "available_count": existing_count + len(created)
    }


def update_timeslot(db, slot_id, data):
    allowed_fields = {
        "booking_date",
        "start_time",
        "end_time",
        "slot_status"
    }

    updates = {
        key: value
        for key, value in data.items()
        if key in allowed_fields and value is not None
    }

    if not updates:
        raise ValueError("No timeslot fields provided for update.")

    if "booking_date" in updates:
        updates["booking_date"] = validate_not_past_date(
            parse_date(updates["booking_date"])
        )

    if "start_time" in updates:
        updates["start_time"] = parse_time(updates["start_time"])

    if "end_time" in updates:
        updates["end_time"] = parse_time(updates["end_time"])

    if "slot_status" in updates:
        if updates["slot_status"] not in {
            "Available",
            "Booked",
            "Unavailable"
        }:
            raise ValueError("Invalid timeslot status.")

    try:
        initial = get_record(
            db,
            """
                SELECT facility_id
                FROM timeslots
                WHERE slot_id = :slot_id
            """,
            {"slot_id": slot_id}
        )

        if not initial:
            raise ValueError("Timeslot not found.")

        facility_id = initial["facility_id"]

        with resource_manager.acquire_resources(
            [
                f"facility:{facility_id}",
                f"timeslot:{slot_id}"
            ],
            owner="update_timeslot"
        ):
            slot = get_record(
                db,
                """
                    SELECT *
                    FROM timeslots
                    WHERE slot_id = :slot_id
                    FOR UPDATE
                """,
                {"slot_id": slot_id}
            )

            if not slot:
                raise ValueError("Timeslot not found.")

            active_bookings = db.execute(
                text("""
                    SELECT COUNT(*)
                    FROM bookings
                    WHERE slot_id = :slot_id
                    AND LOWER(TRIM(booking_status))
                        IN ('pending', 'confirmed')
                """),
                {"slot_id": slot_id}
            ).scalar() or 0

            schedule_fields = {
                "booking_date",
                "start_time",
                "end_time"
            }

            if active_bookings and (
                schedule_fields.intersection(updates)
                or updates.get("slot_status") == "Unavailable"
            ):
                raise ValueError(
                    "This timeslot has Pending or Confirmed bookings "
                    "and cannot be rescheduled or made unavailable."
                )

            new_date = updates.get(
                "booking_date",
                slot["booking_date"]
            )

            new_date = validate_not_past_date(
                parse_date(new_date)
            )

            new_start = parse_time(
                updates.get("start_time", slot["start_time"])
            )

            new_end = parse_time(
                updates.get("end_time", slot["end_time"])
            )

            if new_start >= new_end:
                raise ValueError(
                    "End time must be later than start time."
                )

            if schedule_fields.intersection(updates):
                validate_slot_overlap(
                    db,
                    facility_id,
                    new_date,
                    new_start,
                    new_end,
                    exclude_slot_id=slot_id
                )

            assignments = ", ".join(
                f"{field} = :{field}"
                for field in updates
            )

            updates["slot_id"] = slot_id

            db.execute(
                text(f"""
                    UPDATE timeslots
                    SET {assignments}
                    WHERE slot_id = :slot_id
                """),
                updates
            )

            return commit_result(
                db,
                "Timeslot updated successfully.",
                {
                    "slot_id": slot_id,
                    "updated_fields": [
                        key for key in updates
                        if key != "slot_id"
                    ]
                }
            )

    except Exception:
        db.rollback()
        raise


def delete_timeslot(db, slot_id):
    try:
        initial = get_record(
            db,
            """
                SELECT facility_id
                FROM timeslots
                WHERE slot_id = :slot_id
            """,
            {"slot_id": slot_id}
        )

        if not initial:
            raise ValueError("Timeslot not found.")

        facility_id = initial["facility_id"]

        with resource_manager.acquire_resources(
            [
                f"facility:{facility_id}",
                f"timeslot:{slot_id}"
            ],
            owner="remove_timeslot"
        ):
            slot = get_record(
                db,
                """
                    SELECT slot_id
                    FROM timeslots
                    WHERE slot_id = :slot_id
                    FOR UPDATE
                """,
                {"slot_id": slot_id}
            )

            if not slot:
                raise ValueError("Timeslot not found.")

            active_bookings = db.execute(
                text("""
                    SELECT COUNT(*)
                    FROM bookings
                    WHERE slot_id = :slot_id
                    AND LOWER(TRIM(booking_status))
                        IN ('pending', 'confirmed')
                """),
                {"slot_id": slot_id}
            ).scalar() or 0

            if active_bookings:
                raise ValueError(
                    "Cannot remove a timeslot with Pending "
                    "or Confirmed bookings."
                )

            db.execute(
                text("""
                    UPDATE timeslots
                    SET slot_status = 'Unavailable'
                    WHERE slot_id = :slot_id
                """),
                {"slot_id": slot_id}
            )

            return commit_result(
                db,
                "Timeslot removed successfully.",
                {"slot_id": slot_id}
            )

    except Exception:
        db.rollback()
        raise


# ==================================================
# EQUIPMENT MANAGEMENT
# ==================================================

def create_equipment(db, data):
    equipment_id = generate_id("EQP")

    equipment_name = str(data.get("equipment_name", "")).strip()
    sport_type = str(data.get("sport_type", "")).strip()

    if not equipment_name or not sport_type:
        raise ValueError(
            "Equipment name and sport type are required."
        )

    total_quantity = data["total_quantity"]

    validate_non_negative_integer(
        total_quantity,
        "Total quantity"
    )

    equipment_status = data.get("equipment_status", "Active")

    if equipment_status not in {
        "Active",
        "Inactive",
        "Maintenance"
    }:
        raise ValueError("Invalid equipment status.")

    values = {
        "equipment_id": equipment_id,
        "equipment_name": equipment_name,
        "sport_type": sport_type,
        "total_quantity": total_quantity,
        "available_quantity": total_quantity,
        "equipment_status": equipment_status
    }

    with resource_manager.acquire_resources(
        [f"equipment:{equipment_id}"],
        owner="create_equipment"
    ):
        try:
            db.execute(
                text("""
                    INSERT INTO equipment (
                        equipment_id,
                        equipment_name,
                        sport_type,
                        total_quantity,
                        available_quantity,
                        equipment_status
                    )
                    VALUES (
                        :equipment_id,
                        :equipment_name,
                        :sport_type,
                        :total_quantity,
                        :available_quantity,
                        :equipment_status
                    )
                """),
                values
            )

            return commit_result(
                db,
                "Equipment added successfully.",
                values
            )

        except Exception:
            db.rollback()
            raise


def update_equipment(db, equipment_id, data):
    allowed_fields = {
        "equipment_name",
        "sport_type",
        "total_quantity",
        "equipment_status"
    }

    updates = {
        key: value
        for key, value in data.items()
        if key in allowed_fields and value is not None
    }

    if not updates:
        raise ValueError("No equipment fields provided for update.")

    for field in ("equipment_name", "sport_type"):
        if field in updates:
            updates[field] = str(updates[field]).strip()

            if not updates[field]:
                raise ValueError(f"{field} cannot be empty.")

    if "total_quantity" in updates:
        validate_non_negative_integer(
            updates["total_quantity"],
            "Total quantity"
        )

    if "equipment_status" in updates:
        if updates["equipment_status"] not in {
            "Active",
            "Inactive",
            "Maintenance"
        }:
            raise ValueError("Invalid equipment status.")

    with resource_manager.acquire_resources(
        [f"equipment:{equipment_id}"],
        owner="update_equipment"
    ):
        try:
            equipment = get_record(
                db,
                """
                    SELECT *
                    FROM equipment
                    WHERE equipment_id = :equipment_id
                    FOR UPDATE
                """,
                {"equipment_id": equipment_id}
            )

            if not equipment:
                raise ValueError("Equipment not found.")

            if "total_quantity" in updates:
                # Only Confirmed bookings reserve equipment.
                # Pending bookings do not reduce available stock.
                reserved_quantity = db.execute(
                    text("""
                        SELECT COALESCE(
                            SUM(equipment_quantity),
                            0
                        )
                        FROM bookings
                        WHERE equipment_id = :equipment_id
                        AND LOWER(TRIM(booking_status)) = 'confirmed'
                    """),
                    {"equipment_id": equipment_id}
                ).scalar() or 0

                new_total = updates["total_quantity"]

                if new_total < reserved_quantity:
                    raise ValueError(
                        f"Total quantity cannot be less than "
                        f"the {reserved_quantity} units currently "
                        f"reserved by Confirmed bookings."
                    )

                updates["available_quantity"] = (
                    new_total - reserved_quantity
                )

            assignments = ", ".join(
                f"{field} = :{field}"
                for field in updates
            )

            updates["equipment_id"] = equipment_id

            db.execute(
                text(f"""
                    UPDATE equipment
                    SET {assignments}
                    WHERE equipment_id = :equipment_id
                """),
                updates
            )

            return commit_result(
                db,
                "Equipment updated successfully.",
                {
                    "equipment_id": equipment_id,
                    "updated_fields": [
                        key for key in updates
                        if key != "equipment_id"
                    ]
                }
            )

        except Exception:
            db.rollback()
            raise


def delete_equipment(db, equipment_id):
    with resource_manager.acquire_resources(
        [f"equipment:{equipment_id}"],
        owner="deactivate_equipment"
    ):
        try:
            equipment = get_record(
                db,
                """
                    SELECT equipment_id
                    FROM equipment
                    WHERE equipment_id = :equipment_id
                    FOR UPDATE
                """,
                {"equipment_id": equipment_id}
            )

            if not equipment:
                raise ValueError("Equipment not found.")

            db.execute(
                text("""
                    UPDATE equipment
                    SET equipment_status = 'Inactive'
                    WHERE equipment_id = :equipment_id
                """),
                {"equipment_id": equipment_id}
            )

            return commit_result(
                db,
                "Equipment removed successfully. Booking history is preserved.",
                {"equipment_id": equipment_id}
            )

        except Exception:
            db.rollback()
            raise