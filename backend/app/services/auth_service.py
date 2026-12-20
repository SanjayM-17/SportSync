
from sqlalchemy import text
from argon2 import PasswordHasher
from argon2.exceptions import (
    VerifyMismatchError,
    VerificationError,
    InvalidHashError
)

from backend.app.security.jwt import create_access_token


# ==================================================
# PASSWORD SECURITY
# ==================================================

password_hasher = PasswordHasher()


# ==================================================
# ROLE NORMALIZATION
# ==================================================

ALLOWED_ROLES = {
    "student": "Student",
    "coach": "Coach",
    "faculty": "Faculty",
    "administrator": "Administrator"
}


def normalize_db_role(role):

    normalized = str(role or "").strip().lower()

    if normalized not in ALLOWED_ROLES:
        raise ValueError("Invalid user role.")

    return ALLOWED_ROLES[normalized]


# ==================================================
# FRONTEND USER RESPONSE
# ==================================================

def get_user_response(row):

    user = dict(row)

    # Never expose password hashes.
    user.pop("password_hash", None)

    return user


# ==================================================
# VALIDATE ACADEMIC DETAILS
# ==================================================

def validate_academic_details(data, role):

    if role != "Student":
        return None, None

    year = data.get("year")
    semester = data.get("semester")

    academic_year = str(
        data.get("academic_year") or ""
    ).strip()

    try:
        year = int(year)
        semester = int(semester)

    except (TypeError, ValueError):
        raise ValueError(
            "Academic year and semester must be valid numbers."
        )

    academic_years = {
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

    if year not in academic_years:
        raise ValueError("Invalid academic year.")

    if academic_year != academic_years[year]:
        raise ValueError(
            "Academic year and year number do not match."
        )

    if semester not in allowed_semesters[year]:
        raise ValueError(
            f"Invalid semester for {academic_years[year]}."
        )

    return year, semester


# ==================================================
# REGISTER USER
# ==================================================

def register_user(db, data):

    user_id = str(data["user_id"]).strip()
    email = str(data["email"]).strip().lower()

    requested_role = normalize_db_role(
        data["user_role"]
    )

    # ----------------------------------------------
    # ROLE VALIDATION
    # ----------------------------------------------

    if requested_role == "Administrator":
        raise ValueError(
            "Administrator accounts cannot be created through public registration."
        )

    # ----------------------------------------------
    # FACULTY VALIDATION
    # ----------------------------------------------

    if requested_role == "Faculty":

        if (
            not str(data.get("staff_id") or "").strip()
            or not str(data.get("designation") or "").strip()
        ):
            raise ValueError(
                "Staff ID and designation are required for Faculty registration."
            )

    # ----------------------------------------------
    # ACADEMIC DETAILS
    # ----------------------------------------------

    year, semester = validate_academic_details(
        data,
        requested_role
    )

    # ----------------------------------------------
    # ACCOUNT STATUS
    # ----------------------------------------------

    if requested_role == "Faculty":
        account_status = "Pending"
    else:
        account_status = "Active"

    try:

        # ------------------------------------------
        # CHECK EXISTING USER
        # ------------------------------------------

        existing = db.execute(
            text("""
                SELECT *
                FROM users
                WHERE user_id = :user_id
                LIMIT 1
                FOR UPDATE
            """),
            {
                "user_id": user_id
            }
        ).mappings().first()

        # ------------------------------------------
        # CHECK DUPLICATE EMAIL
        # ------------------------------------------

        email_exists = db.execute(
            text("""
                SELECT user_id
                FROM users
                WHERE LOWER(email) = :email
                  AND user_id != :user_id
                LIMIT 1
            """),
            {
                "email": email,
                "user_id": user_id
            }
        ).mappings().first()

        if email_exists:
            raise ValueError(
                "This email address is already registered."
            )

        # ------------------------------------------
        # HASH PASSWORD
        # ------------------------------------------

        password_hash = password_hasher.hash(
            data["password"]
        )

        # ------------------------------------------
        # REGISTRATION DATA
        # ------------------------------------------

        values = {
            "user_id": user_id,
            "user_role": requested_role,
            "full_name": str(data["full_name"]).strip(),
            "email": email,
            "password_hash": password_hash,
            "department": data.get("department"),
            "academic_year": (
                data.get("academic_year")
                if requested_role == "Student"
                else None
            ),
            "year": year,
            "semester": semester,
            "mobile_number": data.get("mobile_number"),
            "college_name": data.get("college_name"),
            "club_name": data.get("club_name"),
            "sport_type": data.get("sport_type"),
            "staff_id": data.get("staff_id"),
            "designation": data.get("designation"),
            "account_status": account_status
        }

        # ------------------------------------------
        # ACTIVATE EXISTING COLLEGE ACCOUNT
        # ------------------------------------------

        if existing:

            existing_role = normalize_db_role(
                existing["user_role"]
            )

            if existing_role != requested_role:
                raise ValueError(
                    "The selected role does not match your existing college account."
                )

            if existing["password_hash"]:
                raise ValueError(
                    "This user ID is already registered. Please log in."
                )

            # Preserve existing values when optional
            # registration fields are not supplied.
            for field in (
                "department",
                "mobile_number",
                "college_name",
                "club_name",
                "sport_type",
                "staff_id",
                "designation"
            ):
                if values[field] is None:
                    values[field] = existing.get(field)

            if requested_role == "Student":
                if values["academic_year"] is None:
                    values["academic_year"] = existing.get("academic_year")

                if values["year"] is None:
                    values["year"] = existing.get("year")

                if values["semester"] is None:
                    values["semester"] = existing.get("semester")

            db.execute(
                text("""
                    UPDATE users
                    SET
                        user_role = :user_role,
                        department = :department,
                        `year` = :year,
                        email = :email,
                        password_hash = :password_hash,
                        full_name = :full_name,
                        mobile_number = :mobile_number,
                        college_name = :college_name,
                        academic_year = :academic_year,
                        semester = :semester,
                        club_name = :club_name,
                        sport_type = :sport_type,
                        staff_id = :staff_id,
                        designation = :designation,
                        account_status = :account_status,
                        approved_by = NULL,
                        approved_at = NULL,
                        rejection_reason = NULL
                    WHERE user_id = :user_id
                      AND password_hash IS NULL
                """),
                values
            )

        # ------------------------------------------
        # CREATE NEW USER
        # ------------------------------------------

        else:

            db.execute(
                text("""
                    INSERT INTO users (
                        user_id,
                        user_role,
                        department,
                        `year`,
                        email,
                        password_hash,
                        full_name,
                        mobile_number,
                        college_name,
                        academic_year,
                        semester,
                        club_name,
                        sport_type,
                        staff_id,
                        designation,
                        account_status,
                        approved_by,
                        approved_at,
                        rejection_reason
                    )
                    VALUES (
                        :user_id,
                        :user_role,
                        :department,
                        :year,
                        :email,
                        :password_hash,
                        :full_name,
                        :mobile_number,
                        :college_name,
                        :academic_year,
                        :semester,
                        :club_name,
                        :sport_type,
                        :staff_id,
                        :designation,
                        :account_status,
                        NULL,
                        NULL,
                        NULL
                    )
                """),
                values
            )

        # ------------------------------------------
        # COMMIT REGISTRATION
        # ------------------------------------------

        db.commit()

        if requested_role == "Faculty":
            return {
                "success": True,
                "account_status": "Pending",
                "message": (
                    "Faculty registration submitted successfully. "
                    "Please wait for Administrator approval."
                )
            }

        return {
            "success": True,
            "account_status": "Active",
            "message": (
                "Registration successful. You can now log in."
            )
        }

    except Exception:
        db.rollback()
        raise


# ==================================================
# LOGIN USER
# ==================================================

def authenticate_user(
    db,
    user_id,
    password,
    role,
    remember_me=False
):

    requested_role = normalize_db_role(role)

    # ----------------------------------------------
    # FIND USER
    # ----------------------------------------------

    result = db.execute(
        text("""
            SELECT *
            FROM users
            WHERE user_id = :user_id
            LIMIT 1
        """),
        {
            "user_id": str(user_id).strip()
        }
    ).mappings().first()

    if not result:
        raise ValueError(
            "Invalid user ID or password."
        )

    user = dict(result)

    # ----------------------------------------------
    # CHECK ACCOUNT ACTIVATION
    # ----------------------------------------------

    if not user.get("password_hash"):
        raise ValueError(
            "This account has not been activated. Please complete registration."
        )

    # ----------------------------------------------
    # VERIFY ACCOUNT ROLE
    # ----------------------------------------------

    actual_role = normalize_db_role(
        user.get("user_role")
    )

    if actual_role != requested_role:
        raise ValueError(
            "The selected login category does not match this account."
        )

    # ----------------------------------------------
    # VERIFY PASSWORD
    # ----------------------------------------------

    try:

        password_hasher.verify(
            user["password_hash"],
            password
        )

    except (
        VerifyMismatchError,
        VerificationError,
        InvalidHashError,
        TypeError
    ):
        raise ValueError(
            "Invalid user ID or password."
        )

    # ----------------------------------------------
    # CHECK ACCOUNT APPROVAL STATUS
    # ----------------------------------------------

    account_status = str(
        user.get("account_status") or ""
    ).strip().lower()

    if account_status == "pending":

        if actual_role == "Faculty":
            raise ValueError(
                "Your Faculty registration is pending Administrator approval."
            )

        raise ValueError(
            "Your account is pending approval."
        )

    if account_status == "rejected":

        rejection_reason = user.get("rejection_reason")

        message = "Your registration has been rejected."

        if rejection_reason:
            message += f" Reason: {rejection_reason}"

        raise ValueError(message)

    if account_status != "active":
        raise ValueError(
            "Your account is not active. Please contact the Administrator."
        )

    # ----------------------------------------------
    # UPGRADE ARGON2 HASH IF REQUIRED
    # ----------------------------------------------

    if password_hasher.check_needs_rehash(
        user["password_hash"]
    ):

        new_hash = password_hasher.hash(password)

        try:
            db.execute(
                text("""
                    UPDATE users
                    SET password_hash = :password_hash
                    WHERE user_id = :user_id
                """),
                {
                    "password_hash": new_hash,
                    "user_id": user["user_id"]
                }
            )

            db.commit()

        except Exception:
            db.rollback()
            raise

        user["password_hash"] = new_hash

    # ----------------------------------------------
    # GENERATE JWT TOKEN
    # ----------------------------------------------

    token = create_access_token(
        user_id=user["user_id"],
        user_role=actual_role,
        remember_me=remember_me
    )

    # ----------------------------------------------
    # RETURN AUTHENTICATION RESPONSE
    # ----------------------------------------------

    return {
        "message": "Login successful.",
        "access_token": token,
        "token_type": "bearer",
        "user": get_user_response(user)
    }
