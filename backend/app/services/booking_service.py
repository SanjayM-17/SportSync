
from backend.app.engines.dsa_engine import (
    get_suitable_facilities,
    get_free_time_slots,
    get_available_equipment
)

from backend.app.engines.conflict_engine import (
    detect_conflicts,
    is_facility_time_available
)

from backend.app.engines.recommendation_engine import recommend_options


# 1. GET AVAILABLE SPORTS

def get_sports(db):

    from sqlalchemy import text

    query = text("""
        SELECT DISTINCT sport_type
        FROM facilities
        WHERE LOWER(availability) = 'available'
          AND LOWER(facility_status) = 'active'
        ORDER BY sport_type
    """)

    return [
        row["sport_type"]
        for row in db.execute(query).mappings()
    ]


# 2. GET SUITABLE FACILITIES

def get_facilities(db, sport, participants):

    return get_suitable_facilities(
        db,
        sport,
        participants
    )


# 3. GET AVAILABLE TIMESLOTS

def get_timeslots(
    db,
    booking_date,
    facility_id=None,
    start_time=None,
    end_time=None
):

    return get_free_time_slots(
        db=db,
        booking_date=booking_date,
        facility_id=facility_id,
        start_time=start_time,
        end_time=end_time
    )


# 4. GET AVAILABLE EQUIPMENT

def get_equipment(
    db,
    sport,
    booking_date,
    start_time,
    end_time,
    equipment_quantity=1
):

    return get_available_equipment(
        db=db,
        sport=sport,
        booking_date=booking_date,
        start_time=start_time,
        end_time=end_time,
        equipment_quantity=equipment_quantity
    )


# 5. VALIDATE USER SELECTIONS

def get_recommended_options(db, request):

    # STEP 1: Validate facility

    facilities = get_suitable_facilities(
        db,
        request["sport"],
        request["participants"]
    )

    selected_facility = next(
        (
            facility for facility in facilities
            if str(facility["facility_id"])
            == str(request["facility_id"])
        ),
        None
    )

    if not selected_facility:
        return []

    # STEP 2: Validate timeslot

    if not is_facility_time_available(
        db,
        request["facility_id"],
        request["booking_date"],
        request["start_time"],
        request["end_time"]
    ):
        return []

    free_slots = get_free_time_slots(
        db=db,
        booking_date=request["booking_date"],
        facility_id=request["facility_id"],
        start_time=request["start_time"],
        end_time=request["end_time"]
    )

    selected_slot = next(
        (
            slot for slot in free_slots
            if str(slot["start_time"])[:5]
            <= str(request["start_time"])[:5]
            and str(slot["end_time"])[:5]
            >= str(request["end_time"])[:5]
        ),
        None
    )

    if not selected_slot:
        return []

    # STEP 3: Validate optional equipment

    equipment_id = request.get("equipment_id")
    equipment_quantity = request.get("equipment_quantity", 0) or 0

    selected_equipment = None

    if equipment_id:

        if equipment_quantity <= 0:
            return []

        equipment_options = get_available_equipment(
            db=db,
            sport=request["sport"],
            booking_date=request["booking_date"],
            start_time=request["start_time"],
            end_time=request["end_time"],
            equipment_quantity=equipment_quantity
        )

        selected_equipment = next(
            (
                equipment for equipment in equipment_options
                if str(equipment["equipment_id"]) == str(equipment_id)
            ),
            None
        )

        if not selected_equipment:
            return []

    # STEP 4: Final conflict validation

    conflicts = detect_conflicts(
        db=db,
        sport=request["sport"],
        participants=request["participants"],
        facility_id=request["facility_id"],
        booking_date=request["booking_date"],
        start_time=request["start_time"],
        end_time=request["end_time"],
        equipment_id=equipment_id,
        equipment_quantity=equipment_quantity
    )

    if conflicts:
        return []

    # STEP 5: Return feasible selection

    feasible_options = [{
        "facility": selected_facility,
        "equipment_options": (
            [selected_equipment] if selected_equipment else []
        ),
        "available_time_slots": [selected_slot]
    }]

    return recommend_options(feasible_options)
