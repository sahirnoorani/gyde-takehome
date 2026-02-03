#!/usr/bin/env python3
"""Database seed script for Gyde Voice AI Agent.

Usage:
    python scripts/seed.py              # Seed if empty
    python scripts/seed.py --force      # Clear and reseed
    python scripts/seed.py --clear      # Just clear data
"""

import argparse
import os
import sys
from datetime import datetime, timedelta
from decimal import Decimal

# Add parent directory to path for imports
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dotenv import load_dotenv

load_dotenv()

import psycopg2
from psycopg2.extras import Json


# =============================================================================
# SEED DATA
# =============================================================================

BROKERS = [
    {
        "id": "B001",
        "first_name": "Sarah",
        "last_name": "Mitchell",
        "phone": "555-100-0001",
        "email": "sarah.mitchell@gyde.com",
        "calendar_id": "cal_sarah_001",
        "agency_name": "Gyde Insurance Agency",
    },
    {
        "id": "B002",
        "first_name": "Michael",
        "last_name": "Torres",
        "phone": "555-100-0002",
        "email": "michael.torres@gyde.com",
        "calendar_id": "cal_michael_002",
        "agency_name": "Gyde Insurance Agency",
    },
]

CLIENTS = [
    {
        "id": "C001",
        "first_name": "Maria",
        "last_name": "Garcia",
        "phone": "555-123-4567",
        "email": "maria.garcia@email.com",
        "date_of_birth": "1985-03-15",
        "zip_code": "90210",
        "current_plan_carrier": "Blue Shield",
        "current_plan_name": "Silver 70",
        "current_plan_type": "ACA",
        "monthly_premium": Decimal("350.00"),
        "has_dental": False,
        "has_vision": False,
        "household_size": 1,
        "assigned_broker_id": "B001",
        "preferred_contact_time": "morning",
    },
    {
        "id": "C002",
        "first_name": "James",
        "last_name": "Wilson",
        "phone": "555-987-6543",
        "email": "jwilson@email.com",
        "date_of_birth": "1972-08-22",
        "zip_code": "10001",
        "current_plan_carrier": "Aetna",
        "current_plan_name": "Gold 80",
        "current_plan_type": "ACA",
        "monthly_premium": Decimal("480.00"),
        "has_dental": True,
        "has_vision": False,
        "household_size": 2,
        "assigned_broker_id": "B001",
        "preferred_contact_time": "evening",
    },
    {
        "id": "C003",
        "first_name": "Sarah",
        "last_name": "Chen",
        "phone": "555-456-7890",
        "email": "sarah.chen@email.com",
        "date_of_birth": "1990-11-08",
        "zip_code": "94102",
        "current_plan_carrier": "Kaiser",
        "current_plan_name": "Bronze 60",
        "current_plan_type": "ACA",
        "monthly_premium": Decimal("275.00"),
        "has_dental": False,
        "has_vision": False,
        "household_size": 1,
        "assigned_broker_id": "B002",
        "preferred_contact_time": "afternoon",
    },
    {
        "id": "C004",
        "first_name": "Robert",
        "last_name": "Johnson",
        "phone": "555-321-0987",
        "email": "rjohnson@email.com",
        "date_of_birth": "1968-05-30",
        "zip_code": "33101",
        "current_plan_carrier": "Cigna",
        "current_plan_name": "Silver 70",
        "current_plan_type": "ACA",
        "monthly_premium": Decimal("395.00"),
        "has_dental": False,
        "has_vision": True,
        "household_size": 3,
        "assigned_broker_id": "B002",
        "preferred_contact_time": "morning",
    },
]

DENTAL_PLANS = [
    {
        "id": "D001",
        "product_type": "dental",
        "name": "Essential Dental",
        "carrier": "Delta Dental",
        "monthly_premium_min": Decimal("25.00"),
        "monthly_premium_max": Decimal("25.00"),
        "annual_maximum": Decimal("1000.00"),
        "deductible": Decimal("50.00"),
        "coverage_details": {
            "preventive": "100%",
            "basic": "80%",
            "major": "50%",
        },
        "highlights": [
            "Two free cleanings per year",
            "X-rays covered at 100%",
            "Large network of dentists",
        ],
    },
    {
        "id": "D002",
        "product_type": "dental",
        "name": "Complete Dental Plus",
        "carrier": "Delta Dental",
        "monthly_premium_min": Decimal("45.00"),
        "monthly_premium_max": Decimal("45.00"),
        "annual_maximum": Decimal("2000.00"),
        "deductible": Decimal("25.00"),
        "coverage_details": {
            "preventive": "100%",
            "basic": "90%",
            "major": "60%",
        },
        "highlights": [
            "Two free cleanings per year",
            "Lower waiting periods",
            "Orthodontia coverage for children",
        ],
    },
]

VISION_PLANS = [
    {
        "id": "V001",
        "product_type": "vision",
        "name": "Basic Vision",
        "carrier": "VSP",
        "monthly_premium_min": Decimal("12.00"),
        "monthly_premium_max": Decimal("12.00"),
        "annual_maximum": None,
        "deductible": None,
        "coverage_details": {
            "eye_exam": "100% covered annually",
            "frames_allowance": 130,
            "lenses": "100% covered",
            "contacts_allowance": 150,
        },
        "highlights": [
            "Annual eye exam fully covered",
            "Wide selection of frames",
            "Discounts on LASIK",
        ],
    },
    {
        "id": "V002",
        "product_type": "vision",
        "name": "Premium Vision",
        "carrier": "VSP",
        "monthly_premium_min": Decimal("22.00"),
        "monthly_premium_max": Decimal("22.00"),
        "annual_maximum": None,
        "deductible": None,
        "coverage_details": {
            "eye_exam": "100% covered annually",
            "frames_allowance": 200,
            "lenses": "100% covered with premium options",
            "contacts_allowance": 200,
        },
        "highlights": [
            "Higher frame allowance",
            "Premium lens options included",
            "Greater LASIK discounts",
        ],
    },
]

TIME_SLOTS = [
    "9:00 AM",
    "10:00 AM",
    "11:00 AM",
    "1:00 PM",
    "2:00 PM",
    "3:00 PM",
    "4:00 PM",
    "5:00 PM",
]


# =============================================================================
# DATABASE OPERATIONS
# =============================================================================

def get_connection():
    """Create a database connection."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        database=os.getenv("POSTGRES_DB", "gyde"),
        user=os.getenv("POSTGRES_USER", "gyde"),
        password=os.getenv("POSTGRES_PASSWORD", "gyde"),
    )


def clear_data(conn):
    """Clear all data from tables (preserves schema)."""
    print("Clearing existing data...")
    with conn.cursor() as cur:
        # Delete in order respecting foreign keys
        cur.execute("DELETE FROM call_outcomes")
        cur.execute("DELETE FROM opt_outs")
        cur.execute("DELETE FROM appointments")
        cur.execute("DELETE FROM broker_availability")
        cur.execute("DELETE FROM clients")
        cur.execute("DELETE FROM products")
        cur.execute("DELETE FROM brokers")
    conn.commit()
    print("Data cleared.")


def is_seeded(conn) -> bool:
    """Check if database already has seed data."""
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM brokers")
        return cur.fetchone()[0] > 0


def seed_brokers(conn):
    """Seed brokers table."""
    print("Seeding brokers...")
    with conn.cursor() as cur:
        for broker in BROKERS:
            cur.execute("""
                INSERT INTO brokers (id, first_name, last_name, phone, email, calendar_id, agency_name)
                VALUES (%(id)s, %(first_name)s, %(last_name)s, %(phone)s, %(email)s, %(calendar_id)s, %(agency_name)s)
                ON CONFLICT (id) DO NOTHING
            """, broker)
    conn.commit()
    print(f"  Added {len(BROKERS)} brokers")


def seed_clients(conn):
    """Seed clients table."""
    print("Seeding clients...")
    with conn.cursor() as cur:
        for client in CLIENTS:
            cur.execute("""
                INSERT INTO clients (
                    id, first_name, last_name, phone, email, date_of_birth, zip_code,
                    current_plan_carrier, current_plan_name, current_plan_type, monthly_premium,
                    has_dental, has_vision, household_size, assigned_broker_id, preferred_contact_time
                )
                VALUES (
                    %(id)s, %(first_name)s, %(last_name)s, %(phone)s, %(email)s, %(date_of_birth)s, %(zip_code)s,
                    %(current_plan_carrier)s, %(current_plan_name)s, %(current_plan_type)s, %(monthly_premium)s,
                    %(has_dental)s, %(has_vision)s, %(household_size)s, %(assigned_broker_id)s, %(preferred_contact_time)s
                )
                ON CONFLICT (id) DO NOTHING
            """, client)
    conn.commit()
    print(f"  Added {len(CLIENTS)} clients")


def seed_products(conn):
    """Seed products table."""
    print("Seeding products...")
    all_products = DENTAL_PLANS + VISION_PLANS
    with conn.cursor() as cur:
        for product in all_products:
            cur.execute("""
                INSERT INTO products (
                    id, product_type, name, carrier, monthly_premium_min, monthly_premium_max,
                    annual_maximum, deductible, coverage_details, highlights
                )
                VALUES (
                    %(id)s, %(product_type)s, %(name)s, %(carrier)s, %(monthly_premium_min)s, %(monthly_premium_max)s,
                    %(annual_maximum)s, %(deductible)s, %(coverage_details)s, %(highlights)s
                )
                ON CONFLICT (id) DO NOTHING
            """, {
                **product,
                "coverage_details": Json(product["coverage_details"]),
                "highlights": Json(product["highlights"]),
            })
    conn.commit()
    print(f"  Added {len(all_products)} products ({len(DENTAL_PLANS)} dental, {len(VISION_PLANS)} vision)")


def seed_broker_availability(conn):
    """Seed broker availability for the next 7 days."""
    print("Seeding broker availability...")
    base_date = datetime.now().date()
    slot_count = 0

    with conn.cursor() as cur:
        for broker in BROKERS:
            for day_offset in range(1, 8):
                slot_date = base_date + timedelta(days=day_offset)
                for time_slot in TIME_SLOTS:
                    # Mark some slots as unavailable (simulate existing appointments)
                    is_available = not (day_offset % 3 == 0 and time_slot in ["10:00 AM", "2:00 PM"])
                    cur.execute("""
                        INSERT INTO broker_availability (broker_id, slot_date, slot_time, is_available)
                        VALUES (%s, %s, %s, %s)
                        ON CONFLICT (broker_id, slot_date, slot_time) DO UPDATE
                        SET is_available = EXCLUDED.is_available
                    """, (broker["id"], slot_date, time_slot, is_available))
                    slot_count += 1
    conn.commit()
    print(f"  Added {slot_count} availability slots")


def seed_all(conn):
    """Run all seed functions."""
    seed_brokers(conn)
    seed_clients(conn)
    seed_products(conn)
    seed_broker_availability(conn)


def print_summary(conn):
    """Print a summary of seeded data."""
    print("\n" + "=" * 50)
    print("SEED SUMMARY")
    print("=" * 50)

    with conn.cursor() as cur:
        tables = ["brokers", "clients", "products", "broker_availability", "appointments", "opt_outs", "call_outcomes"]
        for table in tables:
            cur.execute(f"SELECT COUNT(*) FROM {table}")
            count = cur.fetchone()[0]
            print(f"  {table}: {count} rows")

    print("=" * 50)
    print("\nTest clients:")
    print("  C001 - Maria Garcia (no dental, no vision)")
    print("  C002 - James Wilson (has dental, no vision)")
    print("  C003 - Sarah Chen (no dental, no vision)")
    print("  C004 - Robert Johnson (no dental, has vision)")
    print("\nRun with: docker compose up --build")
    print("Or: python demo.py --text-only --client C001")


# =============================================================================
# MAIN
# =============================================================================

def main():
    parser = argparse.ArgumentParser(description="Seed the Gyde database")
    parser.add_argument("--force", action="store_true", help="Clear existing data and reseed")
    parser.add_argument("--clear", action="store_true", help="Only clear data, don't seed")
    args = parser.parse_args()

    try:
        conn = get_connection()
        print(f"Connected to database: {os.getenv('POSTGRES_HOST', 'localhost')}:{os.getenv('POSTGRES_PORT', '5432')}")
    except Exception as e:
        print(f"Failed to connect to database: {e}")
        print("\nMake sure PostgreSQL is running:")
        print("  docker compose up postgres")
        sys.exit(1)

    try:
        if args.clear:
            clear_data(conn)
            print("Done.")
            return

        if args.force:
            clear_data(conn)
            seed_all(conn)
        elif is_seeded(conn):
            print("Database already seeded. Use --force to reseed.")
        else:
            seed_all(conn)

        print_summary(conn)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
