#!/usr/bin/env python3
"""Demo runner for the Gyde Voice AI Agent."""

import argparse
import sys

from src.agent import VoiceAgent


def main():
    """Run the voice agent demo."""
    parser = argparse.ArgumentParser(
        description="Gyde Voice AI Agent Demo",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python demo.py --text-only           Run in text mode (no microphone)
  python demo.py --client C002         Call a specific client
  python demo.py                       Run with voice (requires microphone)

Available test clients:
  C001 - Maria Garcia (no dental, no vision)
  C002 - James Wilson (has dental, no vision)
  C003 - Sarah Chen (no dental, no vision)
  C004 - Robert Johnson (no dental, has vision)
        """,
    )
    parser.add_argument(
        "--text-only",
        action="store_true",
        help="Run in text-only mode (no microphone required)",
    )
    parser.add_argument(
        "--client",
        type=str,
        default="C001",
        help="Client ID to call (default: C001)",
    )

    args = parser.parse_args()

    try:
        agent = VoiceAgent(text_only=args.text_only, client_id=args.client)
        agent.run()
    except ValueError as e:
        print(f"Error: {e}")
        print("\nMake sure you have set ANTHROPIC_API_KEY in your .env file.")
        print("Copy .env.example to .env and add your API key.")
        sys.exit(1)
    except KeyboardInterrupt:
        print("\n\nConversation interrupted.")
        sys.exit(0)


if __name__ == "__main__":
    main()
