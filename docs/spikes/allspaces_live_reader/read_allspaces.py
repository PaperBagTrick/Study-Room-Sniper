#!/usr/bin/env python3
"""Make one read-only request to LibCal's public all-spaces page."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
from hashlib import sha256
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


DEFAULT_URL = "https://libcal.utdallas.edu/allspaces"
DEFAULT_OUTPUT = Path(__file__).with_name("live_result.json")
MAX_BODY_BYTES = 1_000_000
MAX_TEXT_CHARS = 20_000


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


class VisibleText(HTMLParser):
    """Collect page text while ignoring script/style contents."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.title_parts: list[str] = []
        self.in_title = False
        self.ignored_depth = 0

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in {"script", "style", "noscript"}:
            self.ignored_depth += 1
        elif tag == "title":
            self.in_title = True

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style", "noscript"} and self.ignored_depth:
            self.ignored_depth -= 1
        elif tag == "title":
            self.in_title = False

    def handle_data(self, data: str) -> None:
        text = " ".join(data.split())
        if not text:
            return
        if self.in_title:
            self.title_parts.append(text)
        if not self.ignored_depth:
            self.parts.append(text)


def parse_page(body: bytes, charset: str | None) -> dict[str, object]:
    encoding = charset or "utf-8"
    decoded = body.decode(encoding, errors="replace")
    parser = VisibleText()
    parser.feed(decoded)
    full_text = " ".join(parser.parts)
    normalized = " ".join(full_text.split())
    lower_text = normalized.lower()
    return {
        "title": " ".join(parser.title_parts) or None,
        "visible_text_chars": len(normalized),
        "visible_text_truncated": len(normalized) > MAX_TEXT_CHARS,
        "visible_text_sample": normalized[:MAX_TEXT_CHARS],
        "signals": {
            "contains_availability_language": any(
                term in lower_text for term in ("available", "availability", "unavailable")
            ),
            "contains_room_capacity": bool(re.search(r"capacity\s*\d+", lower_text)),
            "contains_date_or_time": bool(
                re.search(r"\b\d{1,2}:\d{2}\s*(?:am|pm)?\b", lower_text)
                or re.search(r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\s+\d{1,2}", lower_text)
            ),
            "contains_rate_limit_message": any(
                term in lower_text for term in ("too many requests", "rate limit", "try again later")
            ),
        },
    }


def read_once(url: str, timeout_seconds: float) -> dict[str, object]:
    requested_at = utc_now()
    started = time.monotonic()
    request = Request(
        url,
        headers={
            "Accept": "text/html,application/xhtml+xml",
            "User-Agent": "StudyRoomSniperAvailabilityProbe/0.1 (manual one-shot read)",
        },
        method="GET",
    )
    status: int | None = None
    reason: str | None = None
    headers = None
    body = b""
    error: str | None = None

    try:
        with urlopen(request, timeout=timeout_seconds) as response:
            status = response.status
            reason = response.reason
            headers = response.headers
            body = response.read(MAX_BODY_BYTES + 1)
    except HTTPError as exc:
        status = exc.code
        reason = str(exc.reason)
        headers = exc.headers
        body = exc.read(MAX_BODY_BYTES + 1)
    except (URLError, TimeoutError, OSError) as exc:
        error = f"{type(exc).__name__}: {exc}"

    elapsed_ms = round((time.monotonic() - started) * 1000)
    truncated_body = len(body) > MAX_BODY_BYTES
    body = body[:MAX_BODY_BYTES]
    content_type = headers.get("Content-Type") if headers else None
    charset_match = re.search(r"charset=([^;\s]+)", content_type or "", re.IGNORECASE)
    charset = charset_match.group(1).strip('"\'') if charset_match else None
    parsed = parse_page(body, charset) if body else {
        "title": None,
        "visible_text_chars": 0,
        "visible_text_truncated": False,
        "visible_text_sample": "",
        "signals": {
            "contains_availability_language": False,
            "contains_room_capacity": False,
            "contains_date_or_time": False,
            "contains_rate_limit_message": False,
        },
    }

    if status == 429:
        interpretation = "rate_limited; no retry was attempted"
    elif status is not None and 200 <= status < 300:
        interpretation = "page_retrieved; inspect extracted text to determine whether dated availability is present"
    elif status is not None:
        interpretation = "http_error; no retry was attempted"
    else:
        interpretation = "request_failed_before_an_http_response; no retry was attempted"

    return {
        "schema_version": 1,
        "probe": "single public GET; no authentication, cookies, retries, or browser automation",
        "requested_at_utc": requested_at,
        "completed_at_utc": utc_now(),
        "request_count": 1,
        "url": url,
        "timeout_seconds": timeout_seconds,
        "duration_ms": elapsed_ms,
        "response": {
            "status_code": status,
            "reason": reason,
            "content_type": content_type,
            "retry_after": headers.get("Retry-After") if headers else None,
            "date": headers.get("Date") if headers else None,
            "body_bytes": len(body),
            "body_truncated": truncated_body,
            "body_sha256": sha256(body).hexdigest() if body else None,
            "error": error,
        },
        "page": parsed,
        "interpretation": interpretation,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default=DEFAULT_URL, help="public page URL (default: LibCal allspaces)")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSON output path")
    parser.add_argument("--timeout", type=float, default=15.0, help="single-request timeout in seconds")
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be greater than zero")

    result = read_once(args.url, args.timeout)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "status_code": result["response"]["status_code"],
        "interpretation": result["interpretation"],
    }, indent=2))
    return 0 if result["response"]["status_code"] is not None else 1


if __name__ == "__main__":
    raise SystemExit(main())
