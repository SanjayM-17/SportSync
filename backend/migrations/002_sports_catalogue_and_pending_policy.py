"""One-time SportSync migration for the sports catalogue.

Run from the project root after configuring backend/.env:
    python backend/migrations/002_sports_catalogue_and_pending_policy.py

Optional legacy stock repair (only if the previous application version had
already deducted equipment for Pending bookings):
    python backend/migrations/002_sports_catalogue_and_pending_policy.py --restore-pending-stock
"""
from pathlib import Path
import argparse
import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "backend" / ".env")
DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("DATABASE_URL is missing. Configure backend/.env first.")

parser = argparse.ArgumentParser()
parser.add_argument(
    "--restore-pending-stock",
    action="store_true",
    help="Restore stock previously deducted for Pending bookings (one time).",
)
args = parser.parse_args()
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

with engine.begin() as conn:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS sports (
            sport_id VARCHAR(32) PRIMARY KEY,
            sport_name VARCHAR(50) NOT NULL UNIQUE,
            description VARCHAR(255) NULL,
            sport_status VARCHAR(20) NOT NULL DEFAULT 'Active',
            created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
    """))
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS sport_sync_migrations (
            migration_key VARCHAR(120) PRIMARY KEY,
            applied_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
        ) ENGINE=InnoDB
    """))
    conn.execute(text("""
        INSERT INTO sports (sport_id, sport_name, sport_status)
        SELECT CONCAT('SPT-', UPPER(SUBSTRING(MD5(src.sport_name), 1, 16))), src.sport_name, 'Active'
        FROM (
            SELECT DISTINCT TRIM(sport_type) AS sport_name FROM facilities
            UNION
            SELECT DISTINCT TRIM(sport_type) AS sport_name FROM equipment
        ) src
        WHERE src.sport_name IS NOT NULL AND src.sport_name <> ''
        ON DUPLICATE KEY UPDATE sport_name = VALUES(sport_name)
    """))

if args.restore_pending_stock:
    migration_key = "002_restore_legacy_pending_equipment_once"
    with engine.begin() as conn:
        already = conn.execute(
            text("SELECT migration_key FROM sport_sync_migrations WHERE migration_key=:key"),
            {"key": migration_key},
        ).first()
        if already:
            print("Legacy Pending stock restoration was already applied; no changes made.")
        else:
            conn.execute(text("""
                UPDATE equipment e
                JOIN (
                    SELECT equipment_id, SUM(equipment_quantity) AS pending_quantity
                    FROM bookings
                    WHERE booking_status = 'Pending'
                      AND equipment_id IS NOT NULL
                      AND equipment_quantity > 0
                    GROUP BY equipment_id
                ) p ON p.equipment_id = e.equipment_id
                SET e.available_quantity = LEAST(e.total_quantity, e.available_quantity + p.pending_quantity)
            """))
            conn.execute(
                text("INSERT INTO sport_sync_migrations (migration_key) VALUES (:key)"),
                {"key": migration_key},
            )
            print("Restored legacy stock for Pending bookings exactly once.")

print("Sports catalogue migration completed.")
