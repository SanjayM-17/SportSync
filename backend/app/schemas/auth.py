
from pydantic import (
    BaseModel,
    Field,
    ConfigDict,
    model_validator
)


# ==================================================
# ALLOWED USER ROLES
# ==================================================

ALLOWED_ROLES = {
    "Student",
    "Coach",
    "Faculty",
    "Administrator"
}


# ==================================================
# REGISTRATION REQUEST
# ==================================================

class RegisterRequest(BaseModel):

    full_name: str = Field(min_length=2, max_length=100)
    email: str = Field(min_length=5, max_length=150)
    mobile_number: str = Field(min_length=8, max_length=15)

    user_id: str = Field(min_length=1, max_length=30)
    password: str = Field(min_length=8, max_length=128)

    college_name: str = Field(min_length=2, max_length=150)
    department: str = Field(min_length=2, max_length=100)

    academic_year: str | None = Field(default=None, max_length=20)

    year: int | None = Field(default=None, ge=1, le=4)
    semester: int | None = Field(default=None, ge=1, le=8)

    user_role: str = Field(min_length=1, max_length=30)

    # Club details
    club_name: str | None = None
    sport_type: str | None = None

    # Faculty details
    staff_id: str | None = None
    designation: str | None = None

    # ----------------------------------------------
    # INPUT CLEANUP
    # ----------------------------------------------

    @model_validator(mode="before")
    @classmethod
    def clean_input(cls, values):

        if not isinstance(values, dict):
            return values

        values = values.copy()

        string_fields = [
            "full_name",
            "user_id",
            "email",
            "college_name",
            "department",
            "academic_year",
            "club_name",
            "sport_type",
            "staff_id",
            "designation"
        ]

        for field in string_fields:
            if isinstance(values.get(field), str):
                values[field] = values[field].strip()

        if isinstance(values.get("email"), str):
            values["email"] = values["email"].lower()

        if isinstance(values.get("user_role"), str):
            values["user_role"] = values["user_role"].strip().title()

        return values

    # ----------------------------------------------
    # ROLE VALIDATION
    # ----------------------------------------------

    @model_validator(mode="after")
    def validate_user_role(self):

        if self.user_role not in ALLOWED_ROLES:
            raise ValueError(
                "Invalid registration role. "
                "Allowed roles: Student, Coach, Faculty, Administrator."
            )

        if self.user_role == "Administrator":
            raise ValueError(
                "Administrator accounts cannot be created through public registration."
            )

        return self

    # ----------------------------------------------
    # STUDENT ACADEMIC VALIDATION
    # ----------------------------------------------

    @model_validator(mode="after")
    def validate_academic_details(self):

        if self.user_role != "Student":
            return self

        if (
            self.academic_year is None
            or self.year is None
            or self.semester is None
        ):
            raise ValueError(
                "Academic year, year and semester are required for Students."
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

        if self.academic_year != expected_year:
            raise ValueError(
                "Academic year and year number do not match."
            )

        if self.semester not in allowed_semesters[self.year]:
            raise ValueError(
                f"Invalid semester for {self.academic_year}. "
                f"Allowed semesters: {allowed_semesters[self.year]}"
            )

        return self

    # ----------------------------------------------
    # FACULTY VALIDATION
    # ----------------------------------------------

    @model_validator(mode="after")
    def validate_faculty_details(self):

        if self.user_role != "Faculty":
            return self

        if not self.staff_id or not self.staff_id.strip():
            raise ValueError(
                "Staff ID is required for Faculty registration."
            )

        if not self.designation or not self.designation.strip():
            raise ValueError(
                "Designation is required for Faculty registration."
            )

        return self


# ==================================================
# LOGIN REQUEST
# ==================================================

class LoginRequest(BaseModel):

    user_id: str = Field(min_length=1, max_length=30)

    password: str = Field(min_length=1, max_length=128)

    role: str = Field(min_length=1, max_length=30)

    remember_me: bool = False

    @model_validator(mode="before")
    @classmethod
    def clean_login_input(cls, values):

        if not isinstance(values, dict):
            return values

        values = values.copy()

        if isinstance(values.get("user_id"), str):
            values["user_id"] = values["user_id"].strip()

        if isinstance(values.get("role"), str):
            values["role"] = values["role"].strip().title()

        return values

    @model_validator(mode="after")
    def validate_login_role(self):

        if self.role not in ALLOWED_ROLES:
            raise ValueError("Invalid login role.")

        return self


# ==================================================
# USER RESPONSE
# ==================================================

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

    # Club details
    club_name: str | None = None
    sport_type: str | None = None

    # Faculty details
    staff_id: str | None = None
    designation: str | None = None

    model_config = ConfigDict(
        from_attributes=True
    )


# ==================================================
# AUTHENTICATION RESPONSE
# ==================================================

class AuthResponse(BaseModel):

    message: str
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


# ==================================================
# SESSION RESPONSE
# ==================================================

class SessionResponse(BaseModel):

    authenticated: bool
    user: UserResponse
