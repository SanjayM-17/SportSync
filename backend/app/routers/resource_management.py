
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import text

from backend.app.database.connection import get_db
from backend.app.routers.auth import get_current_user

from backend.app.schemas.booking import (
    FacilityCreateRequest,
    FacilityUpdateRequest,
    TimeslotCreateRequest,
    TimeslotUpdateRequest,
    EquipmentCreateRequest,
    EquipmentUpdateRequest
)

from backend.app.services.resource_management_service import (
    create_facility,
    update_facility,
    delete_facility,
    create_timeslot,
    update_timeslot,
    delete_timeslot,
    create_equipment,
    update_equipment,
    delete_equipment
)


router = APIRouter(
    prefix="/resources",
    tags=["Resource Management"]
)



# ==========================================
# ROLE AUTHORIZATION
# ==========================================

def normalize_role(role):
    return str(role or "").strip().lower()


def require_administrator(current_user):

    role = normalize_role(current_user.get("user_role"))

    allowed_roles = {
        "sports / resource administrator",
        "sports/resource administrator",
        "administrator",
        "admin"
    }

    if role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Only Administrators can manage facilities."
        )


def require_resource_manager(current_user):

    role = normalize_role(current_user.get("user_role"))

    allowed_roles = {
        "sports / resource administrator",
        "sports/resource administrator",
        "administrator",
        "admin",
        "faculty"
    }

    if role not in allowed_roles:
        raise HTTPException(
            status_code=403,
            detail="Only Faculty and Administrators can manage resources."
        )


def execute_service(service_function, db, *args):

    try:
        return service_function(db, *args)

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Resource management operation failed."
        )


# ==========================================
# FACILITY MANAGEMENT
# ==========================================

@router.post("/facilities")
def add_facility(
    request: FacilityCreateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        create_facility,
        db,
        request.model_dump()
    )


@router.put("/facilities/{facility_id}")
def edit_facility(
    facility_id: str,
    request: FacilityUpdateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        update_facility,
        db,
        facility_id,
        request.model_dump(exclude_unset=True)
    )


@router.delete("/facilities/{facility_id}")
def remove_facility(
    facility_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        delete_facility,
        db,
        facility_id
    )


# ==========================================
# TIMESLOT MANAGEMENT
# ==========================================

@router.post("/slots")
def add_timeslot(
    request: TimeslotCreateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        create_timeslot,
        db,
        request.model_dump()
    )


@router.put("/slots/{slot_id}")
def edit_timeslot(
    slot_id: str,
    request: TimeslotUpdateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        update_timeslot,
        db,
        slot_id,
        request.model_dump(exclude_unset=True)
    )


@router.delete("/slots/{slot_id}")
def remove_timeslot(
    slot_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        delete_timeslot,
        db,
        slot_id
    )


# ==========================================
# EQUIPMENT MANAGEMENT
# ==========================================

@router.post("/equipment")
def add_equipment(
    request: EquipmentCreateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        create_equipment,
        db,
        request.model_dump()
    )


@router.put("/equipment/{equipment_id}")
def edit_equipment(
    equipment_id: str,
    request: EquipmentUpdateRequest,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        update_equipment,
        db,
        equipment_id,
        request.model_dump(exclude_unset=True)
    )


@router.delete("/equipment/{equipment_id}")
def remove_equipment(
    equipment_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)

    return execute_service(
        delete_equipment,
        db,
        equipment_id
    )


# ==========================================
# RESOURCE LISTS FOR ADMIN CONSOLE
# ==========================================

@router.get("/facilities")
def list_facilities(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)
    rows = db.execute(text("""
        SELECT facility_id, facility_name, facility_type, sport_type,
               capacity, location, availability, facility_status
        FROM facilities ORDER BY facility_name
    """)).mappings().all()
    return {"success": True, "facilities": [dict(row) for row in rows]}


@router.get("/slots")
def list_slots(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)
    rows = db.execute(text("""
        SELECT t.slot_id, t.facility_id, f.facility_name,
               t.booking_date, t.start_time, t.end_time, t.slot_status
        FROM timeslots t LEFT JOIN facilities f ON f.facility_id=t.facility_id
        ORDER BY t.booking_date DESC, t.start_time
    """)).mappings().all()
    return {"success": True, "timeslots": [dict(row) for row in rows]}


@router.get("/equipment")
def list_equipment(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):
    require_resource_manager(current_user)
    rows = db.execute(text("""
        SELECT equipment_id, equipment_name, sport_type, total_quantity,
               available_quantity, equipment_status
        FROM equipment ORDER BY equipment_name
    """)).mappings().all()
    return {"success": True, "equipment": [dict(row) for row in rows]}
