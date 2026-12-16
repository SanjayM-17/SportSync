
from datetime import date, time
from uuid import uuid4

from sqlalchemy import text

from backend.app.engines.os_engine import get_resource_manager


resource_manager = get_resource_manager()


# ==========================================
# COMMON HELPERS
# ==========================================

def generate_id(prefix):
    return f"{prefix}-{uuid4().hex[:20]}"


def parse_date(value):
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ValueError("Invalid date. Use YYYY-MM-DD format.")


def parse_time(value):
    try:
        return time.fromisoformat(str(value))
    except (TypeError, ValueError):
        raise ValueError("Invalid time. Use HH:MM or HH:MM:SS format.")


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


def validate_active_sport(db, sport_name):
    sport = db.execute(
        text("SELECT sport_id FROM sports WHERE LOWER(TRIM(sport_name))=LOWER(TRIM(:name)) AND sport_status='Active'"),
        {"name": sport_name}
    ).first()
    if sport is None:
        raise ValueError("Select an active sport from the Sports catalogue. Add the sport in Administration first.")


# ==========================================
# FACILITY MANAGEMENT
# ==========================================

def create_facility(db, data):

    validate_active_sport(db, data["sport_type"].strip())
    facility_id = generate_id("FAC")

    values = {
        "facility_id": facility_id,
        "facility_name": data["facility_name"].strip(),
        "facility_type": data["facility_type"].strip(),
        "sport_type": data["sport_type"].strip(),
        "capacity": data["capacity"],
        "location": data["location"].strip(),
        "availability": data.get("availability", "Available"),
        "facility_status": data.get("facility_status", "Active")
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

    for field in (
        "facility_name",
        "facility_type",
        "sport_type",
        "location"
    ):
        if field in updates:
            updates[field] = updates[field].strip()

    if not updates:
        raise ValueError("No facility fields provided for update.")
    if "sport_type" in updates:
        validate_active_sport(db, updates["sport_type"])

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
                        AND booking_status = 'Confirmed'
                    """),
                    {"facility_id": facility_id}
                ).scalar()

                if updates["capacity"] < maximum_participants:
                    raise ValueError(
                        "Capacity cannot be lower than the participants "
                        "in an existing Confirmed booking."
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
                    "updated_fields": list(
                        key for key in updates
                        if key != "facility_id"
                    )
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


# ==========================================
# TIMESLOT MANAGEMENT
# ==========================================

def validate_slot_overlap(
    db,
    facility_id,
    booking_date,
    start_time,
    end_time,
    exclude_slot_id=None
):
    if start_time >= end_time:
        raise ValueError(
            "End time must be later than start time."
        )

    overlap = db.execute(
        text("""
            SELECT COUNT(*)
            FROM timeslots
            WHERE facility_id = :facility_id
            AND booking_date = :booking_date
            AND slot_status != 'Unavailable'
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
    ).scalar()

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
            AND booking_status = 'Confirmed'
            AND start_time < :end_time
            AND end_time > :start_time
        """),
        {
            "facility_id": facility_id,
            "booking_date": booking_date,
            "start_time": start_time,
            "end_time": end_time
        }
    ).scalar()

    if booking_overlap:
        raise ValueError(
            "This timeslot overlaps with an existing Pending "
            "or Confirmed booking."
        )


def create_timeslot(db, data):

    slot_id = generate_id("SLOT")

    booking_date = parse_date(data["booking_date"])
    start_time = parse_time(data["start_time"])
    end_time = parse_time(data["end_time"])

    facility_id = data["facility_id"]

    resource_ids = [
        f"facility:{facility_id}",
        f"timeslot:{slot_id}"
    ]

    with resource_manager.acquire_resources(
        resource_ids,
        owner="create_timeslot"
    ):
        try:
            facility = get_record(
                db,
                """
                SELECT facility_id
                FROM facilities
                WHERE facility_id = :facility_id
                AND facility_status = 'Active'
                AND availability = 'Available'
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
                    "slot_status": data.get(
                        "slot_status",
                        "Available"
                    )
                }
            )

            return commit_result(
                db,
                "Timeslot created successfully.",
                {
                    "slot_id": slot_id,
                    "facility_id": facility_id,
                    "booking_date": str(booking_date),
                    "start_time": str(start_time),
                    "end_time": str(end_time)
                }
            )

        except Exception:
            db.rollback()
            raise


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
        updates["booking_date"] = parse_date(
            updates["booking_date"]
        )

    if "start_time" in updates:
        updates["start_time"] = parse_time(
            updates["start_time"]
        )

    if "end_time" in updates:
        updates["end_time"] = parse_time(
            updates["end_time"]
        )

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
                    AND booking_status = 'Confirmed'
                """),
                {"slot_id": slot_id}
            ).scalar()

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
                    "This timeslot has Confirmed bookings "
                    "and cannot be rescheduled or made unavailable."
                )

            new_date = updates.get(
                "booking_date",
                slot["booking_date"]
            )

            new_start = updates.get(
                "start_time",
                slot["start_time"]
            )

            new_end = updates.get(
                "end_time",
                slot["end_time"]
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
                    AND booking_status = 'Confirmed'
                """),
                {"slot_id": slot_id}
            ).scalar()

            if active_bookings:
                raise ValueError(
                    "Cannot remove a timeslot with Confirmed bookings."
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


# ==========================================
# EQUIPMENT MANAGEMENT
# ==========================================

def create_equipment(db, data):

    validate_active_sport(db, data["sport_type"].strip())
    equipment_id = generate_id("EQP")

    total_quantity = data["total_quantity"]

    values = {
        "equipment_id": equipment_id,
        "equipment_name": data["equipment_name"].strip(),
        "sport_type": data["sport_type"].strip(),
        "total_quantity": total_quantity,
        "available_quantity": total_quantity,
        "equipment_status": data.get(
            "equipment_status",
            "Active"
        )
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

    for field in ("equipment_name", "sport_type"):
        if field in updates:
            updates[field] = updates[field].strip()

    if not updates:
        raise ValueError("No equipment fields provided for update.")
    if "sport_type" in updates:
        validate_active_sport(db, updates["sport_type"])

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

                reserved_quantity = db.execute(
                    text("""
                        SELECT COALESCE(
                            SUM(equipment_quantity),
                            0
                        )
                        FROM bookings
                        WHERE equipment_id = :equipment_id
                        AND booking_status = 'Confirmed'
                    """),
                    {"equipment_id": equipment_id}
                ).scalar() or 0

                new_total = updates["total_quantity"]

                if new_total < reserved_quantity:
                    raise ValueError(
                        f"Total quantity cannot be less than "
                        f"the {reserved_quantity} units currently reserved."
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
