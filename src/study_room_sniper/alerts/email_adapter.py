"""A console-only sink for demonstrating email alerts locally."""

from __future__ import annotations

from .dispatcher import EmailMessage


class ConsoleEmailSink:
    """Record and display messages without sending real email.

    The returned status is ``simulated``. It must not be counted as provider
    acceptance for QR-01 or represented to a student as a delivered email.
    """

    def __init__(self) -> None:
        self.messages: list[EmailMessage] = []

    def send(self, message: EmailMessage) -> str:
        self.messages.append(message)
        print("--- SIMULATED EMAIL (not sent) ---")
        print(f"To: {message.recipient}")
        print(f"Subject: {message.subject}")
        print()
        print(message.body)
        print("--- END SIMULATED EMAIL ---")
        return "simulated"
