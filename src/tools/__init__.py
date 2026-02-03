"""Tools for the Conversation Worker.

Read Operations:
- get_client_profile: Fetched once at call start and cached
- get_product_info: Plan details
- get_price_estimate: Ballpark costs
- check_broker_availability: Open appointment slots

Write Operations:
- book_appointment: Insert to appointments table
- record_opt_out: Update client consent status
- update_call_outcome: Written at call end
"""

from .client_data import get_client_profile, get_client_by_phone, clear_session_cache
from .products import get_product_info, get_price_estimate
from .scheduling import (
    check_broker_availability,
    book_appointment,
    record_opt_out,
    update_call_outcome,
    clear_all_data,
)
