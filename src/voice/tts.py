"""Text-to-Speech module using macOS say command (with pyttsx3 fallback)."""

import subprocess
import sys
import time


class TextToSpeech:
    """Text-to-speech using macOS say command for reliability."""

    def __init__(self, rate: int = 175, volume: float = 0.9):
        """Initialize the TTS engine.

        Args:
            rate: Speech rate in words per minute.
            volume: Volume level from 0.0 to 1.0 (not used with say command).
        """
        self.rate = rate
        self.available = sys.platform == "darwin"  # macOS only

        if not self.available:
            print("[TTS: macOS 'say' command not available on this platform]")

    def speak(self, text: str) -> None:
        """Speak the given text. Blocks until speech is complete.

        Args:
            text: The text to speak aloud.
        """
        if not self.available:
            return

        try:
            # Use macOS say command - it blocks until complete
            subprocess.run(
                ["say", "-r", str(self.rate), text],
                check=True,
                capture_output=True,
            )
            # Small delay after speech completes
            time.sleep(0.5)
        except subprocess.CalledProcessError as e:
            print(f"[TTS error: {e}]")
        except FileNotFoundError:
            print("[TTS error: 'say' command not found]")
            self.available = False

    def set_rate(self, rate: int) -> None:
        """Set the speech rate."""
        self.rate = rate

    def set_volume(self, volume: float) -> None:
        """Set the volume level (not supported with say command)."""
        pass
