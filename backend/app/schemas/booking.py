
from typing import Literal

from pydantic import BaseModel, Field


# ==========================================
# FACILITY SELECTION
# ==========================================

class FacilitySelectionRequest(BaseModel):
    sport: str = Field(min_length=2, max_length=50)
    participants: int = Field(gt=0)
    booking_date: str


# ==========================================
# TIMESLOT SELECTION
# ==========================================

class TimeslotSelectionRequest(BaseModel):
    facility_id: str = Field(min_length=1)
    booking_date: str


# ==========================================
# EQUIPMENT SELECTION
# ==========================================

class EquipmentSelectionRequest(BaseModel):
    sport: str = Field(min_length=2, max_length=50)
    booking_date: str
    slot_id: str = Field(min_length=1)


# ==========================================
# BOOKING RECOMMENDATION
# ==========================================

class BookingRecommendationRequest(BaseModel):
    sport: str
    participants: int
    facility_id: str
    booking_date: str
    start_time: str
    end_time: str
    equipment_id: str
    equipment_quantity: int


# ==========================================
# BOOKING CONFIRMATION REQUEST
# ==========================================

class BookingConfirmationRequest(BaseModel):
    user_id: str | None = None

    request_id: str = Field(
        min_length=1,
        max_length=64
    )

    sport: str = Field(
        min_length=2,
        max_length=50
    )

    participants: int = Field(gt=0)

    facility_id: str = Field(min_length=1)

    booking_date: str
    start_time: str
    end_time: str

    equipment_id: str | None = None

    equipment_quantity: int = Field(
        default=0,
        ge=0
    )


# ==========================================
# FACULTY BOOKING REVIEW REQUEST
# ==========================================

class BookingReviewRequest(BaseModel):

    decision: Literal["approve", "reject"]

    rejection_reason: str | None = Field(
        default=None,
        max_length=500
    )


# ==========================================
# FACILITY MANAGEMENT
# FACULTY / ADMINISTRATOR
# ==========================================

class FacilityCreateRequest(BaseModel):

    facility_name: str = Field(
        min_length=2,
        max_length=100
    )

    facility_type: str = Field(
        min_length=2,
        max_length=50
    )

    sport_type: str = Field(
        min_length=2,
        max_length=50
    )

    capacity: int = Field(gt=0)

    location: str = Field(
        min_length=2,
        max_length=150
    )

    availability: Literal[
        "Available",
        "Unavailable"
    ] = "Available"

    facility_status: Literal[
        "Active",
        "Inactive",
        "Maintenance"
    ] = "Active"


class FacilityUpdateRequest(BaseModel):

    facility_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    facility_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=50
    )

    sport_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=50
    )

    capacity: int | None = Field(
        default=None,
        gt=0
    )

    location: str | None = Field(
        default=None,
        min_length=2,
        max_length=150
    )

    availability: Literal[
        "Available",
        "Unavailable"
    ] | None = None

    facility_status: Literal[
        "Active",
        "Inactive",
        "Maintenance"
    ] | None = None


# ==========================================
# TIMESLOT MANAGEMENT
# FACULTY / ADMINISTRATOR
# ==========================================

class TimeslotCreateRequest(BaseModel):

    facility_id: str = Field(min_length=1)

    booking_date: str

    start_time: str

    end_time: str

    slot_status: Literal[
        "Available",
        "Booked",
        "Unavailable"
    ] = "Available"


class TimeslotUpdateRequest(BaseModel):

    booking_date: str | None = None

    start_time: str | None = None

    end_time: str | None = None

    slot_status: Literal[
        "Available",
        "Booked",
        "Unavailable"
    ] | None = None


# ==========================================
# EQUIPMENT MANAGEMENT
# FACULTY / ADMINISTRATOR
# ==========================================

class EquipmentCreateRequest(BaseModel):

    equipment_name: str = Field(
        min_length=2,
        max_length=100
    )

    sport_type: str = Field(
        min_length=2,
        max_length=50
    )

    total_quantity: int = Field(gt=0)

    equipment_status: Literal[
        "Active",
        "Inactive",
        "Maintenance"
    ] = "Active"


class EquipmentUpdateRequest(BaseModel):

    equipment_name: str | None = Field(
        default=None,
        min_length=2,
        max_length=100
    )

    sport_type: str | None = Field(
        default=None,
        min_length=2,
        max_length=50
    )

    total_quantity: int | None = Field(
        default=None,
        gt=0
    )

    equipment_status: Literal[
        "Active",
        "Inactive",
        "Maintenance"
    ] | None = None
