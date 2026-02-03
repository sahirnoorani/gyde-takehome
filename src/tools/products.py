"""Product information tools for the voice agent.

Read operations for product details and pricing.
"""

import json

from ..db.connection import get_connection


def get_product_info(product_type: str, plan_id: str = None) -> dict:
    """Get dental or vision plan details.

    READ operation through the Conversation Worker's connection pool.
    Returns plan details that the LLM can present conversationally.

    Args:
        product_type: Either 'dental' or 'vision'.
        plan_id: Optional specific plan ID.

    Returns:
        Product details including coverage, benefits, and features.
    """
    if product_type not in ("dental", "vision"):
        return {"success": False, "error": f"Unknown product type: {product_type}"}

    with get_connection() as conn:
        with conn.cursor() as cur:
            if plan_id:
                cur.execute("""
                    SELECT id, name, carrier, monthly_premium_min, monthly_premium_max,
                           annual_maximum, deductible, coverage_details, highlights
                    FROM products
                    WHERE id = %s AND product_type = %s AND is_active = TRUE
                """, (plan_id, product_type))

                row = cur.fetchone()
                if not row:
                    return {"success": False, "error": f"Plan {plan_id} not found"}

                plan = {
                    "id": row[0],
                    "name": row[1],
                    "carrier": row[2],
                    "monthly_premium": float(row[3]),
                    "annual_maximum": float(row[5]) if row[5] else None,
                    "deductible": float(row[6]) if row[6] else None,
                    "coverage": row[7] if isinstance(row[7], dict) else json.loads(row[7]) if row[7] else {},
                    "highlights": row[8] if isinstance(row[8], list) else json.loads(row[8]) if row[8] else [],
                }
                return {"success": True, "plan": plan}

            else:
                cur.execute("""
                    SELECT id, name, carrier, monthly_premium_min, monthly_premium_max,
                           annual_maximum, deductible, coverage_details, highlights
                    FROM products
                    WHERE product_type = %s AND is_active = TRUE
                    ORDER BY monthly_premium_min
                """, (product_type,))

                rows = cur.fetchall()
                plans = []
                for row in rows:
                    plans.append({
                        "id": row[0],
                        "name": row[1],
                        "carrier": row[2],
                        "monthly_premium": float(row[3]),
                        "annual_maximum": float(row[5]) if row[5] else None,
                        "deductible": float(row[6]) if row[6] else None,
                        "coverage": row[7] if isinstance(row[7], dict) else json.loads(row[7]) if row[7] else {},
                        "highlights": row[8] if isinstance(row[8], list) else json.loads(row[8]) if row[8] else [],
                    })

                return {
                    "success": True,
                    "plans": plans,
                    "bundle_discount": {
                        "dental_vision_combo": 10,
                        "description": "Save 10% when you bundle dental and vision coverage",
                    },
                }


def get_price_estimate(
    product_type: str,
    client_id: str = None,
    household_size: int = 1,
) -> dict:
    """Get ballpark cost estimate for a product.

    READ operation that returns price ranges for the LLM to present
    conversationally. Never returns exact quotes - those require a broker.

    Args:
        product_type: Either 'dental' or 'vision'.
        client_id: Optional client ID for personalized estimate.
        household_size: Number of people to cover.

    Returns:
        Price range and factors that may affect final cost.
    """
    if product_type not in ("dental", "vision"):
        return {"success": False, "error": f"Unknown product type: {product_type}"}

    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("""
                SELECT MIN(monthly_premium_min), MAX(monthly_premium_max)
                FROM products
                WHERE product_type = %s AND is_active = TRUE
            """, (product_type,))

            row = cur.fetchone()
            if not row or row[0] is None:
                return {"success": False, "error": "No products found"}

            min_price = float(row[0])
            max_price = float(row[1])

            # Adjust for household size (simplified)
            if household_size > 1:
                multiplier = 1 + (household_size - 1) * 0.7
                min_price = round(min_price * multiplier, 2)
                max_price = round(max_price * multiplier, 2)

            return {
                "success": True,
                "product_type": product_type,
                "price_range": {
                    "min": min_price,
                    "max": max_price,
                    "unit": "per month",
                },
                "household_size": household_size,
                "bundle_discount_percent": 10,
                "disclaimer": "This is an estimate. Final pricing requires broker consultation.",
                "factors_affecting_price": [
                    "Specific plan selected",
                    "Coverage level",
                    "Location/zip code",
                    "Any applicable discounts",
                ],
            }
