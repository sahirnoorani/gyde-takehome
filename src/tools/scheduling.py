"""Scheduling and write operation tools for the voice agent.

Read operations:
- check_broker_availability: Get open appointment slots

Write operations (through Conversation Worker's connection pool to PostgreSQL):
- book_appointment: Insert to appointments table, return confirmation
- record_opt_out: Update client status and log reason
- update_call_outcome: Written at call end with disposition and notes
"""

from datetime import datetime, timedelta
from typing import Literal

from ..db.connection import get_connection


# =============================================================================
# READ OPERATIONS
# =============================================================================

def check_broker_availability(
    preferred_date: str = None,
    preferred_time: str = None,
    broker_id: str = None,
) -> dict:
    """Check available appointment slots with brokers.

    READ operation that returns open slots for the LLM to present
    conversationally (e.g., "I have openings tomorrow at 10 AM or 2 PM").

    Args:
        preferred_date: Preferred date: 'tomorrow', 'next_week', or YYYY-MM-DD.
        preferred_time: Preferred time: 'morning', 'afternoon', 'evening'.
        broker_id: Optional specific broker ID.

    Returns:
        List of available slots for the LLM to present naturally.
    """
    # Parse preferred date
    if preferred_date == "tomorrow":
        target_date = datetime.now().date() + timedelta(days=1)
    elif preferred_date == "next_week":
        target_date = datetime.now().date() + timedelta(days=7)
    elif preferred_date:
        try:
            target_date = datetime.strptime(preferred_date, "%Y-%m-%d").date()
        except ValueError:
            target_date = datetime.now().date() + timedelta(days=1)
    else:
        target_date = datetime.now().date() + timedelta(days=1)

    # Map time preference to time ranges
    time_filters = {
        "morning": ("09:00 AM", "11:59 AM"),
        "afternoon": ("12:00 PM", "04:59 PM"),
        "evening": ("05:00 PM", "07:00 PM"),
    }

    with get_connection() as conn:
        with conn.cursor() as cur:
            query = """
                SELECT ba.broker_id, b.first_name, b.last_name,
                       ba.slot_date, ba.slot_time
                FROM broker_availability ba
                JOIN brokers b ON ba.broker_id = b.id
                WHERE ba.is_available = TRUE
                  AND ba.slot_date >= %s
                  AND ba.slot_date <= %s
            """
            params = [target_date, target_date + timedelta(days=3)]

            if broker_id:
                query += " AND ba.broker_id = %s"
                params.append(broker_id)

            query += " ORDER BY ba.slot_date, ba.slot_time LIMIT 10"

            cur.execute(query, params)
            rows = cur.fetchall()

            available_slots = []
            for row in rows:
                slot_time = row[4]

                # Filter by preferred time if specified
                if preferred_time and preferred_time in time_filters:
                    # Simple time comparison (could be improved)
                    if preferred_time == "morning" and "AM" not in slot_time:
                        continue
                    if preferred_time == "afternoon" and ("AM" in slot_time or "5:" in slot_time or "6:" in slot_time):
                        continue
                    if preferred_time == "evening" and "PM" not in slot_time:
                        continue

                available_slots.append({
                    "broker_id": row[0],
                    "broker_name": f"{row[1]} {row[2]}",
                    "date": row[3].strftime("%A, %B %d"),
                    "date_iso": row[3].strftime("%Y-%m-%d"),
                    "time": slot_time,
                })

            return {
                "success": True,
                "available_slots": available_slots[:6],
                "message": f"Found {len(available_slots)} available slots",
            }


# =============================================================================
# WRITE OPERATIONS
# =============================================================================

def book_appointment(
    client_id: str,
    client_name: str,
    appointment_date: str,
    appointment_time: str,
    notes: str = None,
    broker_id: str = None,
) -> dict:
    """Book an appointment with a licensed broker.

    WRITE operation that inserts to the appointments table and returns
    a confirmation number. The LLM receives the confirmation to relay
    to the caller naturally.

    Args:
        client_id: The client's unique ID.
        client_name: The client's full name.
        appointment_date: Date in YYYY-MM-DD format or 'tomorrow'.
        appointment_time: Time slot (e.g., '2:00 PM').
        notes: Notes about client's interests/concerns for the broker.
        broker_id: Optional broker ID (will use client's assigned broker if not specified).

    Returns:
        Appointment confirmation with details for the LLM to present.
    """
    # Parse date
    if appointment_date == "tomorrow":
        appt_date = datetime.now().date() + timedelta(days=1)
    else:
        try:
            appt_date = datetime.strptime(appointment_date, "%Y-%m-%d").date()
        except ValueError:
            appt_date = datetime.now().date() + timedelta(days=1)

    with get_connection() as conn:
        with conn.cursor() as cur:
            # Get broker ID if not specified
            if not broker_id:
                cur.execute("SELECT assigned_broker_id FROM clients WHERE id = %s", (client_id,))
                row = cur.fetchone()
                broker_id = row[0] if row else None

            # Generate confirmation number
            cur.execute("SELECT COUNT(*) FROM appointments")
            count = cur.fetchone()[0]
            confirmation_number = f"APT-{count + 1001}"

            # Insert appointment
            cur.execute("""
                INSERT INTO appointments
                    (confirmation_number, client_id, broker_id, appointment_date,
                     appointment_time, appointment_type, status, notes)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id
            """, (
                confirmation_number,
                client_id,
                broker_id,
                appt_date,
                appointment_time,
                "Dental/Vision Consultation",
                "scheduled",
                notes or "",
            ))

            appointment_id = cur.fetchone()[0]

            # Mark the slot as unavailable
            if broker_id:
                cur.execute("""
                    UPDATE broker_availability
                    SET is_available = FALSE
                    WHERE broker_id = %s AND slot_date = %s AND slot_time = %s
                """, (broker_id, appt_date, appointment_time))

            return {
                "success": True,
                "appointment_id": appointment_id,
                "confirmation_number": confirmation_number,
                "appointment": {
                    "date": appt_date.strftime("%A, %B %d, %Y"),
                    "time": appointment_time,
                    "type": "Dental/Vision Consultation",
                },
                "message": f"Appointment confirmed for {appt_date.strftime('%A, %B %d, %Y')} at {appointment_time}",
            }


def record_opt_out(
    client_id: str,
    reason: str,
    phone: str = None,
) -> dict:
    """Record that a client has opted out of future calls.

    WRITE operation that updates client status and logs the reason.
    Must be called immediately when client requests removal from call list.

    Args:
        client_id: The client's unique ID.
        reason: The reason for opt-out (what the caller said).
        phone: The client's phone number.

    Returns:
        Confirmation that opt-out was recorded.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Update client consent status
            cur.execute("""
                UPDATE clients
                SET consent_status = 'opted_out', updated_at = CURRENT_TIMESTAMP
                WHERE id = %s
            """, (client_id,))

            # Get phone if not provided
            if not phone:
                cur.execute("SELECT phone FROM clients WHERE id = %s", (client_id,))
                row = cur.fetchone()
                phone = row[0] if row else None

            # Insert opt-out record
            cur.execute("""
                INSERT INTO opt_outs (client_id, phone, reason)
                VALUES (%s, %s, %s)
                RETURNING id
            """, (client_id, phone, reason))

            opt_out_id = cur.fetchone()[0]

            return {
                "success": True,
                "confirmation": f"OPT-{opt_out_id + 5000}",
                "message": "You have been removed from our call list and will not receive future calls.",
            }


def update_call_outcome(
    client_id: str,
    disposition: Literal[
        "appointment_scheduled",
        "callback_scheduled",
        "not_interested",
        "opted_out",
        "transferred",
        "no_answer",
        "wrong_number",
        "other",
    ],
    notes: str = None,
    appointment_id: str = None,
    duration_seconds: int = None,
) -> dict:
    """Record the outcome of a call at call end.

    WRITE operation that logs the call disposition and any notes.
    Called by the Conversation Worker when the call ends.

    Args:
        client_id: The client's unique ID.
        disposition: The call outcome category.
        notes: Additional notes about the call.
        appointment_id: If an appointment was scheduled, its confirmation number.
        duration_seconds: Duration of the call in seconds.

    Returns:
        Confirmation that outcome was recorded.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            # Look up appointment ID if confirmation number provided
            appt_id = None
            if appointment_id:
                cur.execute(
                    "SELECT id FROM appointments WHERE confirmation_number = %s",
                    (appointment_id,)
                )
                row = cur.fetchone()
                appt_id = row[0] if row else None

            cur.execute("""
                INSERT INTO call_outcomes
                    (client_id, disposition, notes, appointment_id, duration_seconds)
                VALUES (%s, %s, %s, %s, %s)
                RETURNING id
            """, (client_id, disposition, notes, appt_id, duration_seconds))

            outcome_id = cur.fetchone()[0]

            return {
                "success": True,
                "outcome_id": outcome_id,
                "disposition": disposition,
            }


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def clear_all_data() -> None:
    """Clear all appointment and call data (for testing)."""
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("DELETE FROM call_outcomes")
            cur.execute("DELETE FROM opt_outs")
            cur.execute("DELETE FROM appointments")
            # Reset broker availability
            cur.execute("UPDATE broker_availability SET is_available = TRUE")
            # Reset client consent status
            cur.execute("UPDATE clients SET consent_status = 'active'")
