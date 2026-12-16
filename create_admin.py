
from getpass import getpass

from argon2 import PasswordHasher
from sqlalchemy import text

from backend.app.database.connection import SessionLocal


password_hasher = PasswordHasher()


def create_admin():

    print("\n===== SportSync Administrator Setup =====\n")

    user_id = input("Administrator User ID: ").strip()
    full_name = input("Full Name: ").strip()
    email = input("Email: ").strip().lower()
    mobile_number = input("Mobile Number: ").strip()
    college_name = input("College Name: ").strip()

    password = getpass("Enter Administrator Password: ")
    confirm_password = getpass("Confirm Password: ")

    if not all([
        user_id,
        full_name,
        email,
        mobile_number,
        college_name
    ]):
        print("Error: All fields are required.")
        return

    if password != confirm_password:
        print("Error: Passwords do not match.")
        return

    if len(password) < 8:
        print("Error: Password must contain at least 8 characters.")
        return

    db = SessionLocal()

    try:

        existing_user = db.execute(
            text("""
                SELECT user_id
                FROM users
                WHERE user_id = :user_id
                   OR LOWER(email) = :email
                LIMIT 1
            """),
            {
                "user_id": user_id,
                "email": email
            }
        ).first()

        if existing_user:
            print("Error: User ID or email already exists.")
            return

        password_hash = password_hasher.hash(password)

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
                    'Administrator',
                    NULL,
                    NULL,
                    :email,
                    :password_hash,
                    :full_name,
                    :mobile_number,
                    :college_name,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    NULL,
                    'Sports / Resource Administrator',
                    'Active',
                    NULL,
                    NULL,
                    NULL
                )
            """),
            {
                "user_id": user_id,
                "email": email,
                "password_hash": password_hash,
                "full_name": full_name,
                "mobile_number": mobile_number,
                "college_name": college_name
            }
        )

        db.commit()

        print("\nAdministrator account created successfully!")
        print("User ID:", user_id)
        print("Role: Administrator")
        print("Account Status: Active")
        print("You can now log in through the Administrator login tab.")

    except Exception as error:

        db.rollback()

        print("\nAdministrator creation failed.")
        print("Error:", str(error))

    finally:
        db.close()


if __name__ == "__main__":
    create_admin()
