
from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator
)


# ==========================================
# REGISTRATION REQUEST
# ==========================================

class RegisterRequest(BaseModel):

    full_name: str = Field(min_length=2, max_length=150)
    email: str = Field(min_length=5, max_length=255)
    mobile_number: str = Field(min_length=8, max_length=20)

    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=128)

    college_name: str = Field(min_length=2, max_length=200)
    department: str = Field(min_length=2, max_length=100)

    academic_year: str | None = None
    year: int | None = Field(default=None, ge=1, le=4)
    semester: int | None = Field(default=None, ge=1, le=8)

    user_role: str = Field(min_length=1)

    # Team registration fields
    club_name: str | None = None
    sport_type: str | None = None

    # Faculty registration fields
    staff_id: str | None = None
    designation: str | None = None

    # ======================================
    # ACADEMIC VALIDATION
    # ======================================

    @model_validator(mode="after")
    def validate_academic_details(self):

        # Academic details are required only for students.
        if self.user_role.strip().lower() != "student":
            return self

        if self.year is None or self.semester is None:
            raise ValueError(
                "Year and semester are required for students."
            )

        if not self.academic_year:
            raise ValueError(
                "Academic year is required for students."
            )

        year_labels = {
            1: "1st Year",
            2: "2nd Year",
            3: "3rd Year",
            4: "4th Year"
        }

        allowed_semesters = {
            1: [1, 2],
            2: [3, 4],
            3: [5, 6],
            4: [7, 8]
        }

        expected_year = year_labels[self.year]

        if self.academic_year.strip() != expected_year:
            raise ValueError(
                "Academic year and year number do not match."
            )

        if self.semester not in allowed_semesters[self.year]:
            raise ValueError(
                f"Invalid semester for {self.academic_year}."
            )

        return self

    # ======================================
    # ROLE VALIDATION
    # ======================================

    @model_validator(mode="after")
    def validate_user_role(self):

        allowed_roles = {
            "Student",
            "Team",
            "Faculty",
            "Coach",
            "Coach / PE Staff",
            "Sports Club / Team"
        }

        allowed_normalized = {
            role.lower() for role in allowed_roles
        }

        if self.user_role.strip().lower() not in allowed_normalized:
            raise ValueError("Invalid registration role.")

        return self


# ==========================================
# LOGIN REQUEST
# ==========================================

class LoginRequest(BaseModel):

    user_id: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=1, max_length=128)
    role: str = Field(min_length=1)
    remember_me: bool = False


# ==========================================
# USER RESPONSE
# ==========================================

class UserResponse(BaseModel):

    user_id: str
    user_role: str

    full_name: str | None = None
    email: str | None = None
    department: str | None = None

    year: int | None = None
    academic_year: str | None = None
    semester: int | None = None

    college_name: str | None = None
    mobile_number: str | None = None

    # Team details
    club_name: str | None = None
    sport_type: str | None = None

    # Faculty details
    staff_id: str | None = None
    designation: str | None = None

    model_config = ConfigDict(from_attributes=True)


# ==========================================
# AUTHENTICATION RESPONSE
# ==========================================

class AuthResponse(BaseModel):

    message: str
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ==========================================
# SESSION RESPONSE
# ==========================================

class SessionResponse(BaseModel):

    authenticated: bool
    user: UserResponse
