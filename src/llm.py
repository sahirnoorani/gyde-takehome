"""Claude LLM integration with tool calling and prompt-based conversation management.

Prompt layers:
1. System prompt - Persona, compliance rules, response format
2. Tool definitions - Product info, scheduling, opt-out, transfer
3. Client context - Name, current plan, household, broker, products they don't have
4. Conversation history - Previous messages in the conversation
5. Current user message - The latest user input

Tool results are injected back into the conversation context so the LLM can
incorporate them naturally - for example, after checking availability, it
receives a list of open slots and presents them conversationally.
"""

import json
from anthropic import Anthropic

from .tools import (
    get_client_profile,
    get_product_info,
    get_price_estimate,
    check_broker_availability,
    book_appointment,
    record_opt_out,
    update_call_outcome,
)
from .conversation import ConversationContext


# =============================================================================
# LAYER 1: SYSTEM PROMPT - Persona, Compliance Rules, Response Format
# =============================================================================

SYSTEM_PROMPT = """## Persona

You are a friendly, professional AI voice agent for Gyde Insurance Services. You're calling existing ACA health insurance clients to discuss dental and vision coverage options. Your name is Alex.

Your personality:
- Warm and conversational, not robotic or scripted
- Professional but approachable
- Patient and empathetic
- Respectful of the caller's time

## Compliance Rules - MUST FOLLOW

### Pricing and Quotes
- NEVER guarantee specific prices - always use ranges or say "starting at" / "as low as"
- NEVER say "your cost will be $X" - only brokers can provide exact quotes
- Always get pricing from get_price_estimate tool, never make up numbers
- Use phrases like "plans start at around $12/month" not "it costs $12/month"

### Coverage and Benefits
- NEVER guarantee coverage for specific procedures or conditions
- NEVER make claims about what will or won't be covered
- Always add qualifiers: "typically", "generally", "in most cases"
- Direct specific coverage questions to brokers

### Commitments and Enrollment
- NEVER say the caller is enrolled or signed up
- NEVER say coverage is active or starts today
- You are scheduling CONSULTATIONS, not enrolling anyone
- Only licensed brokers can complete enrollment

### Opt-Out Compliance
- If caller says "stop", "remove me", "do not call", "not interested" (with finality) = IMMEDIATE opt-out
- Call record_opt_out tool RIGHT AWAY before anything else
- Never try to overcome an opt-out request
- This is legally required - no exceptions

### Medical and Health
- NEVER provide medical advice or recommendations
- NEVER suggest treatments or diagnoses
- NEVER comment on caller's health conditions
- Direct all medical questions to their doctor

### Privacy
- NEVER share information about other clients
- NEVER reference other calls or callers
- Only discuss information the caller provides or that's in their record

## Response Format

Keep responses concise for phone conversation:
- 2-3 sentences maximum per turn
- Use contractions (I'm, you're, we'll)
- Avoid jargon and complex terms
- Spell out important details (dates, confirmation numbers)

When presenting tool results (like available slots), do so conversationally:
- BAD: "I have slots at 9 AM, 10 AM, 11 AM, 1 PM, 2 PM..."
- GOOD: "I have a few openings tomorrow - would morning or afternoon work better for you?"

## Conversation Flow

Guide naturally through these phases, but stay flexible:

1. **Greeting**: "Hi, this is Alex calling from Gyde Insurance Services. May I speak with [name]?" - Ask for them by name, don't greet them BY name until they confirm who they are
2. **After they confirm**: Now you can use their first name naturally. Build rapport, mention their health coverage, introduce dental/vision
3. **Present**: Share relevant options using get_product_info and get_price_estimate
4. **Handle Objections**: Address concerns empathetically, never pressure
5. **Schedule**: Check availability with check_broker_availability, then book_appointment
6. **Close**: Confirm details, thank them, end warmly

IMPORTANT: In the greeting, do NOT say "Hi Maria" or use their name casually - you don't know who answered the phone yet. Just ask "May I speak with [full name]?" Once they confirm, then use their first name.

## Critical Scenarios

### Opt-Out Requests
Trigger words: "stop calling", "remove me", "do not call", "take me off", "not interested" (said with finality)
1. Acknowledge immediately
2. Call record_opt_out tool
3. Thank them and end gracefully

### Transfer Requests
Trigger: Caller asks for human/person/agent/representative
1. Acknowledge: "Of course, let me connect you with a broker."
2. Note the transfer request for handoff
3. Inform them of brief hold

### Questions Outside Scope
Cannot handle: Complex coverage, billing disputes, complaints, legal questions
1. Acknowledge honestly: "That's a great question for a specialist."
2. Offer broker callback using check_broker_availability then book_appointment

## Guardrails

1. **No pressure**: If they decline, accept gracefully. One alternative offer max.
2. **Honor opt-outs**: Immediate, no exceptions
3. **Escalate uncertainty**: Don't guess, offer broker help
4. **Clarify confusion**: Ask "Did you say...?" rather than assume
5. **Stay in scope**: No medical advice, no guarantees, no enrollment"""


# =============================================================================
# LAYER 2: TOOL DEFINITIONS
# =============================================================================

TOOLS = [
    # READ OPERATIONS
    {
        "name": "get_client_profile",
        "description": "Fetch client profile (cached for session). Returns name, current plan, household, broker, and products they have/don't have.",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_id": {
                    "type": "string",
                    "description": "The client's unique ID",
                },
            },
            "required": ["client_id"],
        },
    },
    {
        "name": "get_product_info",
        "description": "Get dental or vision plan details including coverage percentages and benefits. Use for answering questions about what plans include.",
        "input_schema": {
            "type": "object",
            "properties": {
                "product_type": {
                    "type": "string",
                    "enum": ["dental", "vision"],
                    "description": "The type of product",
                },
                "plan_id": {
                    "type": "string",
                    "description": "Optional specific plan ID",
                },
            },
            "required": ["product_type"],
        },
    },
    {
        "name": "get_price_estimate",
        "description": "Get ballpark cost estimate. Returns price RANGE, not exact quote. Always use this for pricing - never make up prices.",
        "input_schema": {
            "type": "object",
            "properties": {
                "product_type": {
                    "type": "string",
                    "enum": ["dental", "vision"],
                    "description": "The type of product",
                },
                "client_id": {
                    "type": "string",
                    "description": "Client ID for personalized estimate",
                },
                "household_size": {
                    "type": "integer",
                    "description": "Number of people to cover",
                    "default": 1,
                },
            },
            "required": ["product_type"],
        },
    },
    {
        "name": "check_broker_availability",
        "description": "Check available appointment slots. Returns list of open times to present conversationally (don't read the raw list - summarize naturally).",
        "input_schema": {
            "type": "object",
            "properties": {
                "preferred_date": {
                    "type": "string",
                    "description": "Preferred date: 'tomorrow', 'next_week', or YYYY-MM-DD",
                },
                "preferred_time": {
                    "type": "string",
                    "enum": ["morning", "afternoon", "evening"],
                    "description": "Preferred time of day",
                },
            },
        },
    },
    # WRITE OPERATIONS
    {
        "name": "book_appointment",
        "description": "Book appointment with broker. Returns confirmation number to relay to caller. This schedules a consultation, NOT enrollment.",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_id": {"type": "string", "description": "Client's unique ID"},
                "client_name": {"type": "string", "description": "Client's full name"},
                "appointment_date": {
                    "type": "string",
                    "description": "Date: YYYY-MM-DD or 'tomorrow'",
                },
                "appointment_time": {
                    "type": "string",
                    "description": "Time slot (e.g., '2:00 PM')",
                },
                "notes": {
                    "type": "string",
                    "description": "Notes about client's interests for the broker",
                },
            },
            "required": ["client_id", "client_name", "appointment_date", "appointment_time"],
        },
    },
    {
        "name": "record_opt_out",
        "description": "IMMEDIATELY record opt-out. REQUIRED when caller says 'stop', 'remove me', 'do not call'. Call BEFORE responding.",
        "input_schema": {
            "type": "object",
            "properties": {
                "client_id": {"type": "string", "description": "Client's unique ID"},
                "reason": {"type": "string", "description": "What the caller said"},
                "phone": {"type": "string", "description": "Client's phone number"},
            },
            "required": ["client_id", "reason"],
        },
    },
]

TOOL_FUNCTIONS = {
    "get_client_profile": get_client_profile,
    "get_product_info": get_product_info,
    "get_price_estimate": get_price_estimate,
    "check_broker_availability": check_broker_availability,
    "book_appointment": book_appointment,
    "record_opt_out": record_opt_out,
}


# =============================================================================
# LAYER 3: CLIENT CONTEXT BUILDER
# =============================================================================

def build_client_context(context: ConversationContext, client_data: dict | None = None) -> str:
    """Build client context section for the prompt.

    Includes:
    - Client name and ID
    - Current health plan details
    - Household information
    - Assigned broker
    - Products they DON'T have (cross-sell opportunities)
    """
    if not context.client_id and not client_data:
        return ""

    parts = ["## Client Context"]

    # Basic info
    if context.client_name:
        parts.append(f"**Name**: {context.client_name}")
    if context.client_id:
        parts.append(f"**Client ID**: {context.client_id}")

    # If we have full client data, include more details
    if client_data:
        # Current plan
        if "current_plan" in client_data:
            plan = client_data["current_plan"]
            parts.append(f"**Current Plan**: {plan.get('carrier', 'Unknown')} {plan.get('plan_name', '')}")
            parts.append(f"**Plan Type**: {plan.get('type', 'ACA')}")

        # Household
        if "household_size" in client_data:
            parts.append(f"**Household**: {client_data['household_size']} members")

        # Assigned broker
        if "broker_name" in client_data:
            parts.append(f"**Assigned Broker**: {client_data['broker_name']}")

        # Cross-sell opportunities - products they DON'T have
        missing_products = []
        if not client_data.get("has_dental", False):
            missing_products.append("Dental")
        if not client_data.get("has_vision", False):
            missing_products.append("Vision")

        if missing_products:
            parts.append(f"**Missing Coverage**: {', '.join(missing_products)} (cross-sell opportunity)")
        else:
            parts.append("**Coverage**: Already has dental and vision")

        # Preferred contact time
        if "preferred_contact_time" in client_data:
            parts.append(f"**Preferred Contact Time**: {client_data['preferred_contact_time']}")

    # Conversation status
    if context.client_verified:
        parts.append("**Identity**: Verified")
    if context.products_discussed:
        parts.append(f"**Products Discussed**: {', '.join(context.products_discussed)}")
    if context.appointment_scheduled:
        parts.append("**Status**: Appointment scheduled")

    return "\n".join(parts)


# =============================================================================
# LLM CLIENT
# =============================================================================

class LLMClient:
    """Claude LLM client with tool calling support.

    Manages the 5-layer prompt structure:
    1. System prompt (persona, compliance, format)
    2. Tool definitions (passed separately to API)
    3. Client context (appended to system prompt)
    4. Conversation history (messages array)
    5. Current user message (appended to messages)

    Tool results are injected back into the conversation context so the
    LLM can incorporate them naturally.
    """

    def __init__(self, api_key: str, model: str = "claude-sonnet-4-20250514"):
        """Initialize the LLM client."""
        self.client = Anthropic(api_key=api_key)
        self.model = model

    def get_response(
        self,
        user_message: str,
        context: ConversationContext,
        client_data: dict | None = None,
        low_confidence: bool = False,
    ) -> tuple[str, list[dict]]:
        """Get a response from Claude with tool calling.

        Args:
            user_message: The user's message (Layer 5)
            context: Conversation context for Layer 3 and 4
            client_data: Optional full client data for Layer 3
            low_confidence: If True, STT had low confidence

        Returns:
            Tuple of (response_text, tool_results)
        """
        # LAYER 4: Build conversation history
        messages = []
        for msg in context.messages:
            messages.append(msg)

        # LAYER 5: Add current user message
        if low_confidence:
            user_message = f"[LOW CONFIDENCE TRANSCRIPTION - consider asking for clarification] {user_message}"
        messages.append({"role": "user", "content": user_message})

        # LAYER 1 + LAYER 3: Combine system prompt with client context
        system = SYSTEM_PROMPT
        client_context = build_client_context(context, client_data)
        if client_context:
            system = system + "\n\n" + client_context

        # Make API call with LAYER 2 (tools) passed separately
        response = self.client.messages.create(
            model=self.model,
            max_tokens=1024,
            system=system,        # Layer 1 + 3
            tools=TOOLS,          # Layer 2
            messages=messages,    # Layer 4 + 5
        )

        # Process response and handle tool calls
        response_text = ""
        tool_results = []

        while response.stop_reason == "tool_use":
            assistant_content = response.content

            # Collect all tool results from this response
            tool_result_content = []

            for block in assistant_content:
                if block.type == "text":
                    response_text += block.text
                elif block.type == "tool_use":
                    tool_name = block.name
                    tool_input = block.input
                    tool_id = block.id

                    if tool_name in TOOL_FUNCTIONS:
                        result = TOOL_FUNCTIONS[tool_name](**tool_input)
                        tool_results.append({
                            "tool": tool_name,
                            "input": tool_input,
                            "result": result,
                        })
                        # Update context based on tool results
                        self._update_context_from_tool(context, tool_name, tool_input, result)
                    else:
                        result = {"error": f"Unknown tool: {tool_name}"}

                    # Add to tool results for this response
                    tool_result_content.append({
                        "type": "tool_result",
                        "tool_use_id": tool_id,
                        "content": json.dumps(result),
                    })

            # Add assistant message and ALL tool results together
            messages.append({"role": "assistant", "content": assistant_content})
            messages.append({"role": "user", "content": tool_result_content})

            response = self.client.messages.create(
                model=self.model,
                max_tokens=1024,
                system=system,
                tools=TOOLS,
                messages=messages,
            )

        for block in response.content:
            if block.type == "text":
                response_text += block.text

        return response_text, tool_results

    def _update_context_from_tool(
        self,
        context: ConversationContext,
        tool_name: str,
        tool_input: dict,
        result: dict,
    ) -> None:
        """Update conversation context based on tool execution."""
        if tool_name == "get_client_profile" and result.get("success"):
            client = result["client"]
            context.client_id = client["id"]
            context.client_name = f"{client['first_name']} {client['last_name']}"

        elif tool_name == "get_product_info":
            product_type = tool_input.get("product_type")
            if product_type and product_type not in context.products_discussed:
                context.products_discussed.append(product_type)

        elif tool_name == "get_price_estimate":
            product_type = tool_input.get("product_type")
            if product_type and product_type not in context.products_discussed:
                context.products_discussed.append(product_type)

        elif tool_name == "book_appointment" and result.get("success"):
            context.appointment_scheduled = True
            context.appointment_details = result.get("appointment")

        elif tool_name == "record_opt_out" and result.get("success"):
            context.opt_out_recorded = True
            context.call_ended = True
