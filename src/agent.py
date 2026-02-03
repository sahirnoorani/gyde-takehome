"""Main voice agent orchestrator.

The Conversation Worker that:
1. Fetches client profile at call start (cached for session)
2. Orchestrates the speak → listen → LLM → tool execution loop
3. Records call outcome at call end
"""

import argparse
import os

from dotenv import load_dotenv

from .voice import TextToSpeech, SpeechToText, get_text_input
from .llm import LLMClient
from .conversation import ConversationContext
from .tools import (
    get_client_profile,
    update_call_outcome,
    clear_session_cache,
)
from .db import close_pool

# Confidence threshold below which we flag as low confidence
LOW_CONFIDENCE_THRESHOLD = 0.7


class VoiceAgent:
    """Voice AI agent for insurance cross-selling.

    Acts as the Conversation Worker that:
    - Executes tool calls on behalf of the LLM
    - Manages database operations through connection pool (PostgreSQL)
    - Never exposes raw data to caller - LLM presents naturally
    """

    def __init__(
        self,
        api_key: str | None = None,
        text_only: bool = False,
        client_id: str | None = None,
    ):
        """Initialize the voice agent.

        Args:
            api_key: Anthropic API key. If None, loads from environment.
            text_only: If True, use text input/output instead of voice.
            client_id: Client ID to call (profile fetched at start and cached).
        """
        load_dotenv()
        api_key = api_key or os.getenv("ANTHROPIC_API_KEY")

        if not api_key:
            raise ValueError("ANTHROPIC_API_KEY is required")

        self.llm = LLMClient(api_key=api_key)
        self.text_only = text_only
        self.client_id = client_id
        self.client_data: dict | None = None

        if not text_only:
            self.tts = TextToSpeech()
            self.stt = SpeechToText()
            if not self.stt.is_available():
                print("Microphone not available. Falling back to text mode.")
                self.text_only = True

        self.context = ConversationContext()

        # Fetch client profile at call start and cache for session
        if client_id:
            self._load_client_profile(client_id)

    def _load_client_profile(self, client_id: str) -> None:
        """Fetch client profile at call start (READ operation, cached)."""
        result = get_client_profile(client_id=client_id)
        if result.get("success"):
            self.client_data = result["client"]
            self.context.client_id = self.client_data["id"]
            self.context.client_name = f"{self.client_data['first_name']} {self.client_data['last_name']}"
        else:
            print(f"Warning: Could not load client {client_id}: {result.get('error')}")

    def speak(self, text: str) -> None:
        """Output text via speech or console."""
        print(f"Agent: {text}")
        if not self.text_only:
            self.tts.speak(text)

    def listen(self) -> tuple[str | None, bool]:
        """Get input via speech or console.

        Returns:
            Tuple of (user_input, is_low_confidence).
        """
        if self.text_only:
            result = get_text_input("You: ")
        else:
            result = self.stt.listen()
            if result.text:
                print(f"You: {result.text}")

        if result.error:
            print(f"[{result.error}]")
            return None, False

        is_low_confidence = result.confidence < LOW_CONFIDENCE_THRESHOLD
        if is_low_confidence and result.text:
            print(f"[Low confidence: {result.confidence:.0%}]")

        return result.text, is_low_confidence

    def run(self) -> None:
        """Run the main conversation loop."""
        print("\n" + "=" * 50)
        print("Gyde Voice AI Agent - Demo")
        print("=" * 50)

        if self.text_only:
            print("Running in TEXT mode. Type your responses.")
        else:
            print("Running in VOICE mode. Speak your responses.")
        print("Type 'quit' or say 'goodbye' to end the conversation.")
        print("=" * 50 + "\n")

        # Generate initial greeting
        initial_prompt = "Start the conversation by greeting the client."
        if self.context.client_name:
            initial_prompt += f" You're calling {self.context.client_name}."

        response, _ = self.llm.get_response(
            initial_prompt,
            self.context,
            client_data=self.client_data,
        )
        self.speak(response)
        self.context.add_message("assistant", response)

        # Track tool calls for outcome recording
        all_tool_calls = []

        # Main conversation loop
        consecutive_failures = 0
        max_failures = 5

        while not self.context.should_end_call():
            # Get user input
            user_input, is_low_confidence = self.listen()

            if not user_input:
                consecutive_failures += 1
                if consecutive_failures >= max_failures:
                    self.speak("I'm having trouble hearing you. Let me transfer you to a representative who can help.")
                    break
                self.speak("I'm sorry, I didn't catch that. Could you please repeat?")
                continue

            # Reset failure counter on successful input
            consecutive_failures = 0

            # Check for quit command
            if user_input.lower() in ["quit", "exit", "goodbye", "bye"]:
                self.speak("Thank you for your time. Have a wonderful day!")
                break

            # Add user message to context
            self.context.add_message("user", user_input)

            # Get LLM response, passing client data for context
            response, tool_results = self.llm.get_response(
                user_input,
                self.context,
                client_data=self.client_data,
                low_confidence=is_low_confidence,
            )

            all_tool_calls.extend(tool_results)

            # Output response
            self.speak(response)
            self.context.add_message("assistant", response)

            # Log tool calls for debugging
            for tool_call in tool_results:
                tool_name = tool_call["tool"]
                if tool_name in ["record_opt_out", "book_appointment"]:
                    print(f"[Tool: {tool_name}]")

        # Record call outcome (WRITE operation at call end)
        self._record_call_outcome(all_tool_calls)

        print("\n" + "=" * 50)
        print("Conversation ended.")

        if self.context.opt_out_recorded:
            print("Client opted out of future calls.")
        elif self.context.appointment_scheduled and self.context.appointment_details:
            appt = self.context.appointment_details
            print(f"Appointment scheduled: {appt.get('date', 'TBD')} at {appt.get('time', 'TBD')}")

        print("=" * 50)

        # Clear session cache
        clear_session_cache()

    def _record_call_outcome(self, tool_calls: list[dict]) -> None:
        """Record call outcome at call end (WRITE operation)."""
        if not self.client_id:
            return

        # Determine disposition based on what happened
        tool_names = [tc["tool"] for tc in tool_calls]

        if "record_opt_out" in tool_names:
            disposition = "opted_out"
        elif "book_appointment" in tool_names:
            disposition = "appointment_scheduled"
        elif self.context.transfer_initiated:
            disposition = "transferred"
        else:
            disposition = "other"

        # Build notes from conversation
        notes = f"Turn count: {self.context.turn_count}"
        if self.context.products_discussed:
            notes += f", Products discussed: {', '.join(self.context.products_discussed)}"

        try:
            update_call_outcome(
                client_id=self.client_id,
                disposition=disposition,
                notes=notes,
                appointment_id=self.context.appointment_details.get("confirmation_number")
                if self.context.appointment_details else None,
            )
        except Exception as e:
            print(f"[Warning: Could not record call outcome: {e}]")


def main():
    """Entry point for the voice agent."""
    parser = argparse.ArgumentParser(description="Gyde Voice AI Agent")
    parser.add_argument(
        "--text-only",
        action="store_true",
        help="Run in text-only mode (no microphone required)",
    )
    parser.add_argument(
        "--client",
        type=str,
        default="C001",
        help="Client ID to simulate calling (default: C001)",
    )
    args = parser.parse_args()

    try:
        agent = VoiceAgent(text_only=args.text_only, client_id=args.client)
        agent.run()
    finally:
        # Clean up database connections
        close_pool()


if __name__ == "__main__":
    main()
