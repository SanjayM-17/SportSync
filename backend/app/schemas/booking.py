
from datetime import date, datetime
from typing import Literal

from pydantic import (
    BaseModel,
    Field,
    field_validator,
    model_validator,
    ConfigDict
)


# ==================================================
# COMMON VALIDATORS
# ==================================================

def validate_booking_date(value):

    if isinstance(value, datetime):
        return value.date().isoformat()

    if isinstance(value, date):
        return value.isoformat()

    try:
        return date.fromisoformat(str(value)).isoformat()

    except (ValueError, TypeError):
        raise ValueError("Date must use YYYY-MM-DD format.")


def validate_time(value):

    if isinstance(value, datetime):
        value = value.time()

    if hasattr(value, "total_seconds"):
        seconds = int(value.total_seconds())

        if not 0 <= seconds < 86400:
            raise ValueError("Invalid time value.")

        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        seconds = seconds % 60

        return f"{hours:02d}:{minutes:02d}:{seconds:02d}"

    if hasattr(value, "hour") and hasattr(value, "minute"):
        return (
            f"{value.hour:02d}:"
            f"{value.minute:02d}:"
            f"{value.second:02d}"
        )

    for fmt in ("%H:%M", "%H:%M:%S"):

        try:
            return datetime.strptime(
                str(value).strip(),
                fmt
            ).strftime("%H:%M:%S")

        except (ValueError, TypeError):
            continue

    raise ValueError(
        "Time must use HH:MM or HH:MM:SS format."
    )


def validate_time_range(start_time, end_time):

    if start_time >= end_time:
        raise ValueError("End time must be after start time.")


# ==================================================
# FACILITY SELECTION
# ==================================================

class FacilitySelectionRequest(BaseModel):

    sport: str = Field(min_length=2, max_length=50)
    participants: int = Field(gt=0)
    booking_date: str

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)


# ==================================================
# TIMESLOT SELECTION
# ==================================================

class TimeslotSelectionRequest(BaseModel):

    facility_id: str = Field(min_length=1)
    booking_date: str

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)


# ==================================================
# EQUIPMENT SELECTION
# ==================================================

class EquipmentSelectionRequest(BaseModel):

    sport: str = Field(min_length=2, max_length=50)
    booking_date: str
    slot_id: str = Field(min_length=1)

    equipment_quantity: int = Field(
        default=1,
        ge=0
    )

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)


# ==================================================
# BOOKING RECOMMENDATION
# ==================================================

class BookingRecommendationRequest(BaseModel):

    sport: str = Field(min_length=2, max_length=50)
    participants: int = Field(gt=0)
    facility_id: str = Field(min_length=1)

    booking_date: str
    start_time: str
    end_time: str

    equipment_id: str | None = None
    equipment_quantity: int = Field(default=0, ge=0)

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)

    @field_validator("start_time", "end_time")
    @classmethod
    def check_times(cls, value):
        return validate_time(value)

    @model_validator(mode="after")
    def validate_booking(self):

        validate_time_range(
            self.start_time,
            self.end_time
        )

        if self.equipment_id is None and self.equipment_quantity != 0:
            raise ValueError(
                "Equipment quantity must be zero when no equipment is selected."
            )

        if self.equipment_id is not None and self.equipment_quantity <= 0:
            raise ValueError(
                "Equipment quantity must be greater than zero."
            )

        return self


# ==================================================
# BOOKING CONFIRMATION REQUEST
# ==================================================

class BookingConfirmationRequest(BaseModel):

    user_id: str | None = None

    request_id: str = Field(
        min_length=1,
        max_length=36
    )

    sport: str = Field(min_length=2, max_length=50)
    participants: int = Field(gt=0)
    facility_id: str = Field(min_length=1)

    booking_date: str
    start_time: str
    end_time: str

    equipment_id: str | None = None
    equipment_quantity: int = Field(default=0, ge=0)

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)

    @field_validator("start_time", "end_time")
    @classmethod
    def check_times(cls, value):
        return validate_time(value)

    @model_validator(mode="after")
    def validate_booking(self):

        validate_time_range(
            self.start_time,
            self.end_time
        )

        if self.equipment_id is None and self.equipment_quantity != 0:
            raise ValueError(
                "Equipment quantity must be zero when no equipment is selected."
            )

        if self.equipment_id is not None and self.equipment_quantity <= 0:
            raise ValueError(
                "Equipment quantity must be greater than zero."
            )

        return self


# ==================================================
# FACULTY BOOKING REVIEW REQUEST
# ==================================================

class BookingReviewRequest(BaseModel):

    decision: Literal["approve", "reject"]

    rejection_reason: str | None = Field(
        default=None,
        max_length=500
    )


# ==================================================
# FACILITY MANAGEMENT
# ==================================================

class FacilityCreateRequest(BaseModel):

    facility_name: str = Field(min_length=2, max_length=100)
    facility_type: str = Field(min_length=2, max_length=50)
    sport_type: str = Field(min_length=2, max_length=50)

    capacity: int = Field(gt=0)

    location: str = Field(min_length=2, max_length=150)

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

    capacity: int | None = Field(default=None, gt=0)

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


# ==================================================
# TIMESLOT MANAGEMENT
# ==================================================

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

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        return validate_booking_date(value)

    @field_validator("start_time", "end_time")
    @classmethod
    def check_times(cls, value):
        return validate_time(value)

    @model_validator(mode="after")
    def validate_slot(self):

        validate_time_range(
            self.start_time,
            self.end_time
        )

        return self


class TimeslotUpdateRequest(BaseModel):

    booking_date: str | None = None
    start_time: str | None = None
    end_time: str | None = None

    slot_status: Literal[
        "Available",
        "Booked",
        "Unavailable"
    ] | None = None

    @field_validator("booking_date")
    @classmethod
    def check_date(cls, value):
        if value is not None:
            return validate_booking_date(value)
        return value

    @field_validator("start_time", "end_time")
    @classmethod
    def check_times(cls, value):
        if value is not None:
            return validate_time(value)
        return value

    model_config = ConfigDict(extra="forbid")


# ==================================================
# EQUIPMENT MANAGEMENT
# ==================================================

class EquipmentCreateRequest(BaseModel):

    equipment_name: str = Field(min_length=2, max_length=100)
    sport_type: str = Field(min_length=2, max_length=50)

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

    total_quantity: int | None = Field(default=None, gt=0)

    equipment_status: Literal[
        "Active",
        "Inactive",
        "Maintenance"
    ] | None = None
