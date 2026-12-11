"""Tests for the shared rolling-minute rate limiter (QR-05, ADR-02).

Each oracle comes from a numbered requirement or decision, not from a run:
- QR-05: at most 20 requests to the library in any rolling 60 seconds,
  counting polls, confirmations and retries together.
- ADR-02: room reads share one budget, and scheduled polls keep a reserved
  share so confirmations and retries cannot starve them.
- Retry-After handling: an HTTP 429 pauses all requests for the delay the
  library asks for, bounded so the worker never spins or stalls forever.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import unittest

from study_room_libcal.limiter import (
    HARD_MAX_REQUESTS_PER_MINUTE,
    MAX_RETRY_AFTER_SECONDS,
    RollingRateLimiter,
    parse_retry_after,
)
from study_room_libcal.models import RateLimitError, ValidationError


NOW_UTC = datetime(2026, 12, 11, 15, 0, tzinfo=timezone.utc)


class FakeClock:
    """A manual clock so each test controls time exactly."""

    def __init__(self, start: float = 1000.0) -> None:
        self.now = start

    def __call__(self) -> float:
        return self.now

    def advance(self, seconds: float) -> None:
        self.now += seconds


class RollingWindowCapTests(unittest.TestCase):
    """QR-05: no rolling minute may exceed the configured cap."""

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.limiter = RollingRateLimiter(clock=self.clock)

    def test_admits_exactly_twenty_then_refuses_the_twenty_first(self) -> None:
        for _ in range(HARD_MAX_REQUESTS_PER_MINUTE):
            self.limiter.acquire_or_raise("poll")
        self.assertEqual(self.limiter.current_count(), 20)
        self.assertEqual(self.limiter.remaining("poll"), 0)

        with self.assertRaises(RateLimitError) as raised:
            self.limiter.acquire_or_raise("poll")
        self.assertAlmostEqual(raised.exception.retry_after_seconds, 60.0)
        self.assertEqual(self.limiter.current_count(), 20)

    def test_slot_frees_exactly_when_the_oldest_request_leaves_the_window(self) -> None:
        self.limiter.acquire_or_raise("poll")
        self.clock.advance(10)
        for _ in range(19):
            self.limiter.acquire_or_raise("poll")

        self.clock.advance(49.9)
        self.assertFalse(self.limiter.has_capacity_for(1))

        self.clock.advance(0.1)  # first request is now exactly 60 s old
        self.assertTrue(self.limiter.has_capacity_for(1))
        self.limiter.acquire_or_raise("poll")
        self.assertEqual(self.limiter.current_count(), 20)

    def test_confirmations_and_retries_count_against_the_same_cap(self) -> None:
        for kind in ("poll", "confirm", "retry") * 6:
            self.limiter.acquire_or_raise(kind)
        self.limiter.acquire_many_or_raise(2, "poll")
        self.assertEqual(self.limiter.current_count(), 20)
        for kind in ("poll", "confirm", "retry"):
            with self.subTest(kind=kind):
                with self.assertRaises(RateLimitError):
                    self.limiter.acquire_or_raise(kind)

    def test_stricter_configured_cap_is_respected(self) -> None:
        limiter = RollingRateLimiter(5, clock=self.clock)
        for _ in range(5):
            limiter.acquire_or_raise("poll")
        with self.assertRaises(RateLimitError):
            limiter.acquire_or_raise("poll")

    def test_cap_above_twenty_or_below_one_is_rejected(self) -> None:
        for bad in (0, 21, True, 20.0, "20"):
            with self.subTest(cap=bad):
                with self.assertRaises(ValidationError):
                    RollingRateLimiter(bad, clock=self.clock)

    def test_clock_going_backwards_cannot_reopen_the_window(self) -> None:
        for _ in range(20):
            self.limiter.acquire_or_raise("poll")
        self.clock.advance(-30)
        with self.assertRaises(RateLimitError):
            self.limiter.acquire_or_raise("poll")


class AtomicMultiRequestTests(unittest.TestCase):
    """ADR-02: a full sweep reserves its whole budget up front or uses none."""

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.limiter = RollingRateLimiter(clock=self.clock)
        for _ in range(17):
            self.limiter.acquire_or_raise("poll")

    def test_acquire_many_takes_nothing_when_the_batch_does_not_fit(self) -> None:
        with self.assertRaises(RateLimitError):
            self.limiter.acquire_many_or_raise(4, "poll")
        self.assertEqual(self.limiter.current_count(), 17)
        self.limiter.acquire_many_or_raise(3, "poll")
        self.assertEqual(self.limiter.current_count(), 20)

    def test_min_capacity_refuses_the_first_request_of_a_sweep_that_cannot_finish(self) -> None:
        with self.assertRaises(RateLimitError):
            self.limiter.acquire_or_raise("poll", min_capacity=4)
        self.assertEqual(self.limiter.current_count(), 17)
        self.limiter.acquire_or_raise("poll", min_capacity=3)
        self.assertEqual(self.limiter.current_count(), 18)

    def test_require_capacity_checks_without_charging(self) -> None:
        self.limiter.require_capacity(3, "poll")
        self.assertEqual(self.limiter.current_count(), 17)
        with self.assertRaises(RateLimitError):
            self.limiter.require_capacity(4, "poll")
        self.assertEqual(self.limiter.current_count(), 17)

    def test_invalid_counts_and_kinds_are_rejected(self) -> None:
        for bad_count in (0, -1, True, 1.5):
            with self.subTest(count=bad_count):
                with self.assertRaises(ValidationError):
                    self.limiter.acquire_many_or_raise(bad_count)
        for bad_kind in ("booking", "", None):
            with self.subTest(kind=bad_kind):
                with self.assertRaises(ValidationError):
                    self.limiter.acquire_or_raise(bad_kind)


class ScheduledPollReservationTests(unittest.TestCase):
    """ADR-02: confirmations and retries cannot use the slots reserved for polls."""

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.limiter = RollingRateLimiter(clock=self.clock, reserved_for_scheduled=5)

    def test_non_poll_requests_stop_at_cap_minus_reservation(self) -> None:
        for _ in range(15):
            self.limiter.acquire_or_raise("confirm")
        self.assertEqual(self.limiter.remaining("retry"), 0)
        self.assertEqual(self.limiter.remaining("poll"), 5)

        with self.assertRaises(RateLimitError) as raised:
            self.limiter.acquire_or_raise("retry")
        self.assertIn("scheduled poll", str(raised.exception))

        for _ in range(5):
            self.limiter.acquire_or_raise("poll")
        self.assertEqual(self.limiter.current_count(), 20)

    def test_reserved_slots_return_to_non_poll_use_after_the_window(self) -> None:
        for _ in range(15):
            self.limiter.acquire_or_raise("confirm")
        self.clock.advance(60)
        self.assertEqual(self.limiter.remaining("confirm"), 15)
        self.limiter.acquire_or_raise("confirm")

    def test_reservation_must_leave_room_for_at_least_one_request(self) -> None:
        with self.assertRaises(ValidationError):
            RollingRateLimiter(clock=self.clock, reserved_for_scheduled=20)
        with self.assertRaises(ValidationError):
            RollingRateLimiter(clock=self.clock, reserved_for_scheduled=-1)


class CooldownTests(unittest.TestCase):
    """A library HTTP 429 pauses every request kind until the cooldown ends."""

    def setUp(self) -> None:
        self.clock = FakeClock()
        self.limiter = RollingRateLimiter(clock=self.clock)

    def test_cooldown_blocks_all_kinds_then_lifts(self) -> None:
        remaining = self.limiter.record_retry_after("30", now_utc=NOW_UTC)
        self.assertAlmostEqual(remaining, 30.0)
        for kind in ("poll", "confirm", "retry"):
            with self.subTest(kind=kind):
                with self.assertRaises(RateLimitError) as raised:
                    self.limiter.acquire_or_raise(kind)
                self.assertAlmostEqual(raised.exception.retry_after_seconds, 30.0)
        self.assertFalse(self.limiter.has_capacity_for(1))
        self.assertEqual(self.limiter.cooldown_until_monotonic, 1030.0)

        self.clock.advance(30)
        self.assertEqual(self.limiter.cooldown_remaining(), 0.0)
        self.assertIsNone(self.limiter.cooldown_until_monotonic)
        self.limiter.acquire_or_raise("poll")

    def test_shorter_cooldown_never_shortens_an_active_longer_one(self) -> None:
        self.limiter.apply_cooldown(120)
        self.clock.advance(10)
        remaining = self.limiter.apply_cooldown(5)
        self.assertAlmostEqual(remaining, 110.0)
        self.assertAlmostEqual(self.limiter.cooldown_remaining(), 110.0)

    def test_a_cooldown_does_not_erase_requests_already_counted(self) -> None:
        for _ in range(3):
            self.limiter.acquire_or_raise("poll")
        self.limiter.apply_cooldown(5)
        self.assertEqual(self.limiter.current_count(), 3)

    def test_non_positive_cooldown_is_rejected(self) -> None:
        for bad in (0, -1, float("inf"), float("nan")):
            with self.subTest(delay=bad):
                with self.assertRaises(ValidationError):
                    self.limiter.apply_cooldown(bad)


class ParseRetryAfterTests(unittest.TestCase):
    """Retry-After values are honoured, but bounded and fail safe."""

    def test_delta_seconds_are_used_as_given(self) -> None:
        self.assertEqual(parse_retry_after("45", now_utc=NOW_UTC), 45.0)
        self.assertEqual(parse_retry_after(" 2.5 ", now_utc=NOW_UTC), 2.5)

    def test_tiny_values_are_raised_to_one_second(self) -> None:
        self.assertEqual(parse_retry_after("0", now_utc=NOW_UTC), 1.0)

    def test_huge_values_are_capped_at_one_day(self) -> None:
        self.assertEqual(
            parse_retry_after("999999999", now_utc=NOW_UTC), MAX_RETRY_AFTER_SECONDS
        )

    def test_http_date_is_converted_to_seconds_from_now(self) -> None:
        later = NOW_UTC + timedelta(seconds=90)
        header = later.strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.assertAlmostEqual(parse_retry_after(header, now_utc=NOW_UTC), 90.0)

    def test_http_date_in_the_past_waits_the_minimum(self) -> None:
        earlier = NOW_UTC - timedelta(minutes=5)
        header = earlier.strftime("%a, %d %b %Y %H:%M:%S GMT")
        self.assertEqual(parse_retry_after(header, now_utc=NOW_UTC), 1.0)

    def test_missing_or_malformed_values_fall_back_to_the_default(self) -> None:
        for bad in (None, "", "   ", "-5", "nan", "inf", "1e3", "+10", "soon", "1_000"):
            with self.subTest(header=bad):
                self.assertEqual(parse_retry_after(bad, now_utc=NOW_UTC), 60.0)

    def test_custom_default_and_cap_apply(self) -> None:
        self.assertEqual(
            parse_retry_after("soon", now_utc=NOW_UTC, default_seconds=15), 15.0
        )
        self.assertEqual(
            parse_retry_after("500", now_utc=NOW_UTC, max_seconds=120), 120.0
        )

    def test_naive_now_is_rejected(self) -> None:
        with self.assertRaises(ValidationError):
            parse_retry_after("10", now_utc=datetime(2026, 12, 11, 15, 0))


if __name__ == "__main__":
    unittest.main()
