"""Conversation context tracking for the voice agent."""

from dataclasses import dataclass, field


@dataclass
class ConversationContext:
    """Tracks conversation context without enforcing state transitions."""

    client_id: str | None = None
    client_name: str | None = None
    client_verified: bool = False
    products_discussed: list = field(default_factory=list)
    appointment_scheduled: bool = False
    appointment_details: dict | None = None
    opt_out_recorded: bool = False
    transfer_initiated: bool = False
    call_ended: bool = False
    turn_count: int = 0
    messages: list = field(default_factory=list)

    def add_message(self, role: str, content: str) -> None:
        """Add a message to the conversation history."""
        self.messages.append({"role": role, "content": content})
        if role == "user":
            self.turn_count += 1

    def should_end_call(self) -> bool:
        """Check if the call should end."""
        return self.call_ended or self.opt_out_recorded or self.transfer_initiated
