
from uuid import uuid4

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status,
    Body
)
from sqlalchemy import text
from sqlalchemy.orm import Session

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


# ==================================================
# ROLE AUTHORIZATION
# FACULTY AND ADMINISTRATOR ONLY
# ==================================================

def normalize_role(role):
    return str(role or "").strip().lower()


def require_resource_manager(current_user):

    role = normalize_role(current_user.get("user_role"))

    if role not in {"faculty", "administrator"}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only Faculty and Administrators can manage sports resources."
        )


# ==================================================
# COMMON SERVICE EXECUTOR
# ==================================================

def execute_service(service_function, db, *args):

    try:
        result = service_function(db, *args)

        if isinstance(result, dict) and result.get("success") is False:
            db.rollback()

            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=result.get(
                    "message",
                    "Resource management operation failed."
                )
            )

        return result

    except HTTPException:
        db.rollback()
        raise

    except ValueError as error:
        db.rollback()

        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(error)
        )

    except Exception as error:
        db.rollback()

        print(
            f"[RESOURCE MANAGEMENT ERROR] "
            f"{type(error).__name__}: {error}",
            flush=True
        )

        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Resource management operation failed."
        )


# ==================================================
# SPORTS MANAGEMENT
# ==================================================

@router.get("/sports")
def list_sports(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    try:
        result = db.execute(text("""
            SELECT
                sport_id,
                sport_name,
                sport_status
            FROM sports
            ORDER BY sport_name
        """)).mappings()

        return {
            "success": True,
            "sports": [dict(row) for row in result]
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve sports."
        )


@router.post("/sports")
def add_sport(
    request: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    sport_name = str(request.get("sport_name", "")).strip()

    if not sport_name:
        raise HTTPException(
            status_code=400,
            detail="Sport name is required."
        )

    try:
        existing = db.execute(
            text("""
                SELECT sport_id
                FROM sports
                WHERE LOWER(TRIM(sport_name)) = LOWER(:sport_name)
                LIMIT 1
            """),
            {"sport_name": sport_name}
        ).first()

        if existing:
            raise HTTPException(
                status_code=409,
                detail="This sport already exists."
            )

        sport_id = f"SPORT-{uuid4().hex[:16]}"

        db.execute(
            text("""
                INSERT INTO sports (
                    sport_id,
                    sport_name,
                    sport_status
                )
                VALUES (
                    :sport_id,
                    :sport_name,
                    'Active'
                )
            """),
            {
                "sport_id": sport_id,
                "sport_name": sport_name
            }
        )

        db.commit()

        return {
            "success": True,
            "message": "Sport created successfully.",
            "sport_id": sport_id,
            "sport_name": sport_name
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to create sport."
        )


@router.put("/sports/{sport_id}")
def edit_sport(
    sport_id: str,
    request: dict = Body(...),
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    sport_name = request.get("sport_name")
    sport_status = request.get("sport_status")

    if sport_name is None and sport_status is None:
        raise HTTPException(
            status_code=400,
            detail="Provide sport_name or sport_status."
        )

    if sport_name is not None:
        sport_name = str(sport_name).strip()

        if not sport_name:
            raise HTTPException(
                status_code=400,
                detail="Sport name cannot be empty."
            )

    if sport_status is not None:
        if sport_status not in {"Active", "Inactive"}:
            raise HTTPException(
                status_code=400,
                detail="Sport status must be Active or Inactive."
            )

    try:
        existing = db.execute(
            text("""
                SELECT sport_id
                FROM sports
                WHERE sport_id = :sport_id
            """),
            {"sport_id": sport_id}
        ).first()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Sport not found."
            )

        if sport_name is not None:
            db.execute(
                text("""
                    UPDATE sports
                    SET sport_name = :sport_name
                    WHERE sport_id = :sport_id
                """),
                {
                    "sport_name": sport_name,
                    "sport_id": sport_id
                }
            )

        if sport_status is not None:
            db.execute(
                text("""
                    UPDATE sports
                    SET sport_status = :sport_status
                    WHERE sport_id = :sport_id
                """),
                {
                    "sport_status": sport_status,
                    "sport_id": sport_id
                }
            )

        db.commit()

        return {
            "success": True,
            "message": "Sport updated successfully."
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to update sport."
        )


@router.delete("/sports/{sport_id}")
def remove_sport(
    sport_id: str,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    try:
        existing = db.execute(
            text("""
                SELECT sport_id
                FROM sports
                WHERE sport_id = :sport_id
            """),
            {"sport_id": sport_id}
        ).first()

        if not existing:
            raise HTTPException(
                status_code=404,
                detail="Sport not found."
            )

        # Soft delete: retain historical references.
        db.execute(
            text("""
                UPDATE sports
                SET sport_status = 'Inactive'
                WHERE sport_id = :sport_id
            """),
            {"sport_id": sport_id}
        )

        db.commit()

        return {
            "success": True,
            "message": "Sport deactivated successfully."
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to deactivate sport."
        )


# ==================================================
# FACILITY MANAGEMENT
# ==================================================

@router.get("/facilities")
def list_facilities(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    try:
        result = db.execute(text("""
            SELECT *
            FROM facilities
            ORDER BY facility_name
        """)).mappings()

        return {
            "success": True,
            "facilities": [dict(row) for row in result]
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve facilities."
        )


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

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No facility fields provided for update."
        )

    return execute_service(
        update_facility,
        db,
        facility_id,
        update_data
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


# ==================================================
# TIMESLOT MANAGEMENT
# ==================================================

@router.get("/slots")
def list_timeslots(
    facility_id: str = None,
    booking_date: str = None,
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    query = """
        SELECT
            slot_id,
            facility_id,
            booking_date,
            start_time,
            end_time,
            slot_status
        FROM timeslots
        WHERE 1 = 1
    """

    params = {}

    if facility_id:
        query += " AND facility_id = :facility_id"
        params["facility_id"] = facility_id

    if booking_date:
        query += " AND booking_date = :booking_date"
        params["booking_date"] = booking_date

    query += " ORDER BY booking_date, start_time"

    try:
        result = db.execute(
            text(query),
            params
        ).mappings()

        slots = []

        for row in result:
            item = dict(row)

            for field in ("start_time", "end_time"):
                value = item.get(field)

                if value is not None:
                    from backend.app.engines.filtering_engine import normalize_time
                    item[field] = normalize_time(value)

            if item.get("booking_date") is not None:
                item["booking_date"] = str(item["booking_date"])

            slots.append(item)

        return {
            "success": True,
            "timeslots": slots
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve timeslots."
        )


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

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No timeslot fields provided for update."
        )

    return execute_service(
        update_timeslot,
        db,
        slot_id,
        update_data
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


# ==================================================
# EQUIPMENT MANAGEMENT
# ==================================================

@router.get("/equipment")
def list_equipment(
    db: Session = Depends(get_db),
    current_user: dict = Depends(get_current_user)
):

    require_resource_manager(current_user)

    try:
        result = db.execute(text("""
            SELECT *
            FROM equipment
            ORDER BY equipment_name
        """)).mappings()

        return {
            "success": True,
            "equipment": [dict(row) for row in result]
        }

    except Exception:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve equipment."
        )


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

    update_data = request.model_dump(exclude_unset=True)

    if not update_data:
        raise HTTPException(
            status_code=400,
            detail="No equipment fields provided for update."
        )

    return execute_service(
        update_equipment,
        db,
        equipment_id,
        update_data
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
