"""Client data tools for the voice agent.

Read operations that go through the Conversation Worker's connection pool.
The LLM never accesses the database directly.
"""

from ..db.connection import get_connection

# Session cache for client profile (fetched once at call start)
_client_cache: dict[str, dict] = {}


def get_client_profile(client_id: str) -> dict:
    """Fetch client profile - called once at call start and cached for session.

    This is a READ operation through the Conversation Worker's connection pool.
    Results are cached for the duration of the call session.

    Args:
        client_id: The client's unique ID.

    Returns:
        Client profile including name, current plan, household, broker, and products.
    """
    # Check cache first
    if client_id in _client_cache:
        return {"success": True, "client": _client_cache[client_id], "cached": True}

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT
                    c.id, c.first_name, c.last_name, c.phone, c.email,
                    c.date_of_birth, c.zip_code,
                    c.current_plan_carrier, c.current_plan_name, c.current_plan_type,
                    c.monthly_premium, c.has_dental, c.has_vision,
                    c.household_size, c.assigned_broker_id, c.preferred_contact_time,
                    b.first_name as broker_first_name, b.last_name as broker_last_name
                FROM clients c
                LEFT JOIN brokers b ON c.assigned_broker_id = b.id
                WHERE c.id = %s
            """, (client_id,))

            row = cur.fetchone()

            if not row:
                return {"success": False, "error": "Client not found"}

            client = {
                "id": row[0],
                "first_name": row[1],
                "last_name": row[2],
                "phone": row[3],
                "email": row[4],
                "date_of_birth": str(row[5]) if row[5] else None,
                "zip_code": row[6],
                "current_plan": {
                    "carrier": row[7],
                    "plan_name": row[8],
                    "type": row[9],
                    "monthly_premium": float(row[10]) if row[10] else None,
                },
                "has_dental": row[11],
                "has_vision": row[12],
                "household_size": row[13],
                "assigned_broker_id": row[14],
                "preferred_contact_time": row[15],
                "broker_name": f"{row[16]} {row[17]}" if row[16] else None,
            }

            # Cache for session
            _client_cache[client_id] = client
            return {"success": True, "client": client, "cached": False}


def get_client_by_phone(phone: str) -> dict:
    """Look up client by phone number.

    Args:
        phone: The client's phone number.

    Returns:
        Client profile if found.
    """
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT id FROM clients WHERE phone = %s", (phone,))
            row = cur.fetchone()

            if not row:
                return {"success": False, "error": "Client not found"}

            # Use get_client_profile to get full profile and cache it
            return get_client_profile(row[0])


def clear_session_cache() -> None:
    """Clear the client cache at end of call session."""
    _client_cache.clear()
