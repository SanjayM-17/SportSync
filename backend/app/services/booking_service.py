
from sqlalchemy import text

from backend.app.engines.dsa_engine import (
    get_suitable_facilities,
    get_free_time_slots,
    get_available_equipment,
    time_to_seconds,
    validate_booking_date
)

from backend.app.engines.conflict_engine import (
    detect_conflicts,
    is_facility_time_available
)

from backend.app.engines.recommendation_engine import (
    recommend_options
)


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
    if not isinstance(sport, str) or not sport.strip():
        raise ValueError("Sport is required.")

    return get_suitable_facilities(
        db=db,
        sport=sport.strip(),
        participants=participants
    )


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
    booking_date = validate_booking_date(booking_date)

    return get_free_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id,
        start_time=start_time,
        end_time=end_time
    )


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
    if not isinstance(sport, str) or not sport.strip():
        raise ValueError("Sport is required.")

    booking_date = validate_booking_date(booking_date)

    if (
        not isinstance(equipment_quantity, int)
        or isinstance(equipment_quantity, bool)
        or equipment_quantity <= 0
    ):
        raise ValueError(
            "Equipment quantity must be greater than zero."
        )

    return get_available_equipment(
        db=db,
        sport=sport.strip(),
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time,
        equipment_quantity=equipment_quantity
    )


# ==================================================
# 5. VALIDATE USER SELECTIONS
# ==================================================

def get_recommended_options(db, request):
    """
    Validate selected facility, timeslot and optional equipment.

    This function only validates and recommends.
    It does not create bookings or deduct equipment.

    Booking creation, approval and equipment deduction
    are handled by their respective services.
    """

    # ------------------------------------------
    # STEP 0: VALIDATE REQUEST
    # ------------------------------------------

    if not isinstance(request, dict):
        raise ValueError(
            "Booking request must be a dictionary."
        )

    required_fields = (
        "sport",
        "participants",
        "facility_id",
        "booking_date",
        "start_time",
        "end_time"
    )

    for field in required_fields:
        if request.get(field) is None:
            raise ValueError(
                f"Missing required field: {field}"
            )

    sport = str(request["sport"]).strip()
    participants = request["participants"]
    facility_id = request["facility_id"]
    booking_date = validate_booking_date(
        request["booking_date"]
    )

    start_time = request["start_time"]
    end_time = request["end_time"]

    if not sport:
        raise ValueError("Sport is required.")

    if not str(facility_id).strip():
        raise ValueError("Facility ID is required.")

    if (
        not isinstance(participants, int)
        or isinstance(participants, bool)
        or participants <= 0
    ):
        raise ValueError(
            "Participants must be greater than zero."
        )

    # ------------------------------------------
    # STEP 1: VALIDATE TIME
    # ------------------------------------------

    start_seconds = time_to_seconds(start_time)
    end_seconds = time_to_seconds(end_time)

    if start_seconds >= end_seconds:
        raise ValueError(
            "End time must be after start time."
        )

    # ------------------------------------------
    # STEP 2: VALIDATE EQUIPMENT INPUT
    # ------------------------------------------

    equipment_id = request.get("equipment_id")

    if isinstance(equipment_id, str):
        equipment_id = equipment_id.strip() or None

    equipment_quantity = request.get(
        "equipment_quantity",
        1 if equipment_id else 0
    )

    if equipment_quantity is None:
        equipment_quantity = 0

    if (
        not isinstance(equipment_quantity, int)
        or isinstance(equipment_quantity, bool)
        or equipment_quantity < 0
    ):
        raise ValueError(
            "Equipment quantity must be a non-negative integer."
        )

    if equipment_id and equipment_quantity <= 0:
        raise ValueError(
            "Equipment quantity must be greater than zero "
            "when equipment is selected."
        )

    if not equipment_id and equipment_quantity > 0:
        raise ValueError(
            "Equipment ID is required when equipment quantity "
            "is provided."
        )

    # ------------------------------------------
    # STEP 3: VALIDATE FACILITY
    # ------------------------------------------

    facilities = get_suitable_facilities(
        db=db,
        sport=sport,
        participants=participants
    )

    selected_facility = next(
        (
            facility
            for facility in facilities
            if str(facility["facility_id"]) == str(facility_id)
        ),
        None
    )

    if selected_facility is None:
        return []

    # ------------------------------------------
    # STEP 4: CHECK FACILITY AVAILABILITY
    # ------------------------------------------

    if not is_facility_time_available(
        db=db,
        facility_id=facility_id,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time
    ):
        return []

    # ------------------------------------------
    # STEP 5: VALIDATE SELECTED TIMESLOT
    # ------------------------------------------

    free_slots = get_free_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id,
        start_time=start_time,
        end_time=end_time
    )

    selected_slot = next(
        (
            slot
            for slot in free_slots
            if (
                time_to_seconds(slot["start_time"])
                <= start_seconds
                and
                time_to_seconds(slot["end_time"])
                >= end_seconds
            )
        ),
        None
    )

    if selected_slot is None:
        return []

    # ------------------------------------------
    # STEP 6: VALIDATE OPTIONAL EQUIPMENT
    # ------------------------------------------

    selected_equipment = None

    if equipment_id:

        equipment_options = get_available_equipment(
            db=db,
            sport=sport,
            booking_date=booking_date,
            start_time=start_time,
            end_time=end_time,
            equipment_quantity=equipment_quantity
        )

        selected_equipment = next(
            (
                equipment
                for equipment in equipment_options
                if (
                    str(equipment["equipment_id"])
                    == str(equipment_id)
                    and
                    isinstance(
                        equipment["available_quantity"], int
                    )
                    and
                    equipment["available_quantity"]
                    >= equipment_quantity
                )
            ),
            None
        )

        if selected_equipment is None:
            return []

    # ------------------------------------------
    # STEP 7: FINAL CONFLICT VALIDATION
    # ------------------------------------------

    conflicts = detect_conflicts(
        db=db,
        sport=sport,
        participants=participants,
        facility_id=facility_id,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time,
        equipment_id=equipment_id,
        equipment_quantity=equipment_quantity
    )

    if conflicts:
        return []

    # ------------------------------------------
    # STEP 8: BUILD FEASIBLE OPTIONS
    # ------------------------------------------

    feasible_options = [{
        "facility": selected_facility,

        "equipment_options": (
            [selected_equipment]
            if selected_equipment is not None
            else []
        ),

        "available_time_slots": [
            selected_slot
        ]
    }]

    # ------------------------------------------
    # STEP 9: RANK RECOMMENDATIONS
    # ------------------------------------------

    return recommend_options(feasible_options)
