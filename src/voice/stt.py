"""Speech-to-Text module using SpeechRecognition."""

import speech_recognition as sr
from dataclasses import dataclass


@dataclass
class TranscriptionResult:
    """Result of a speech transcription."""

    text: str | None
    confidence: float  # 0.0 to 1.0, where 1.0 is high confidence
    error: str | None = None


class SpeechToText:
    """Wrapper for SpeechRecognition library."""

    def __init__(self, timeout: int = 10, phrase_time_limit: int = 30):
        """Initialize the STT engine.

        Args:
            timeout: Maximum seconds to wait for speech to start.
            phrase_time_limit: Maximum seconds for a single phrase.
        """
        self.recognizer = sr.Recognizer()
        self.timeout = timeout
        self.phrase_time_limit = phrase_time_limit
        self._mic_available = self._check_microphone()
        self._initial_calibration_done = False

        # Configure recognizer
        self.recognizer.dynamic_energy_threshold = False  # We'll set it manually
        self.recognizer.energy_threshold = 300  # Fixed threshold
        self.recognizer.pause_threshold = 0.8
        self.recognizer.non_speaking_duration = 0.5

    def _check_microphone(self) -> bool:
        """Check if a microphone is available."""
        try:
            with sr.Microphone() as source:
                pass
            return True
        except (OSError, AttributeError):
            return False

    def listen(self) -> TranscriptionResult:
        """Listen for speech and convert to text.

        Returns:
            TranscriptionResult with text, confidence, and any error.
        """
        if not self._mic_available:
            return TranscriptionResult(
                text=None,
                confidence=0.0,
                error="Microphone not available",
            )

        try:
            # Create fresh microphone instance each time
            with sr.Microphone() as source:
                # Only calibrate once at the very beginning
                if not self._initial_calibration_done:
                    print("Calibrating for ambient noise (please wait)...")
                    self.recognizer.adjust_for_ambient_noise(source, duration=1.0)
                    # Set a reasonable threshold
                    if self.recognizer.energy_threshold < 300:
                        self.recognizer.energy_threshold = 300
                    print(f"[Energy threshold: {self.recognizer.energy_threshold:.0f}]")
                    self._initial_calibration_done = True

                print("Listening... (speak now)")
                audio = self.recognizer.listen(
                    source,
                    timeout=self.timeout,
                    phrase_time_limit=self.phrase_time_limit,
                )

            # Use Google's API with show_all to get confidence scores
            try:
                result = self.recognizer.recognize_google(audio, show_all=True)

                if not result or not result.get("alternative"):
                    return TranscriptionResult(
                        text=None,
                        confidence=0.0,
                        error="No transcription returned",
                    )

                # Get the best alternative
                best = result["alternative"][0]
                text = best.get("transcript", "").strip()
                confidence = best.get("confidence", 0.85)

                # Filter out very short transcriptions that are likely noise
                if len(text) < 2:
                    return TranscriptionResult(
                        text=None,
                        confidence=0.0,
                        error="No speech detected",
                    )

                return TranscriptionResult(text=text, confidence=confidence)

            except sr.UnknownValueError:
                return TranscriptionResult(
                    text=None,
                    confidence=0.0,
                    error="Could not understand audio",
                )

        except sr.WaitTimeoutError:
            return TranscriptionResult(
                text=None,
                confidence=0.0,
                error="No speech detected",
            )
        except sr.RequestError as e:
            return TranscriptionResult(
                text=None,
                confidence=0.0,
                error=f"Speech recognition service error: {e}",
            )

    def is_available(self) -> bool:
        """Check if speech recognition is available."""
        return self._mic_available


def get_text_input(prompt: str = "You: ") -> TranscriptionResult:
    """Fallback text input for when microphone is unavailable.

    Args:
        prompt: The prompt to display.

    Returns:
        TranscriptionResult with high confidence for typed input.
    """
    text = input(prompt).strip()
    return TranscriptionResult(text=text, confidence=1.0)
