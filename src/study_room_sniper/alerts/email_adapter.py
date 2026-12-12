"""A console-only sink for demonstrating email alerts locally."""

from __future__ import annotations

import sys
from typing import TextIO

from .dispatcher import EmailMessage


class ConsoleEmailSink:
    """Record and display messages without sending real email.

    The returned status is ``simulated``. It must not be counted as provider
    acceptance for QR-01 or represented to a student as a delivered email.
    """

    def __init__(self, stream: TextIO | None = None) -> None:
        self.messages: list[EmailMessage] = []
        self._stream = stream

    def send(self, message: EmailMessage) -> str:
        self.messages.append(message)
        target = sys.stdout if self._stream is None else self._stream
        preview = (
            f"--- SIMULATED EMAIL (not sent) ---\nTo: {message.recipient}\n"
            f"Subject: {message.subject}\n\n{message.body}\n--- END SIMULATED EMAIL ---"
        )
        try:
            print(preview, file=target)
        except UnicodeEncodeError as exc:
            # A redirected console can have a narrower encoding than the room catalogue.
            print(preview.encode(exc.encoding, errors="backslashreplace").decode(exc.encoding), file=target)
        return "simulated"
