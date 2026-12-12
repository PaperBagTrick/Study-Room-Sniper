"""Regression checks for the local saved-calendar walkthrough."""

from contextlib import closing
from io import BytesIO, TextIOWrapper
import os
from pathlib import Path
import sqlite3
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from study_room_sniper import create_app
from study_room_sniper.alerts import ConsoleEmailSink, build_email


class SavedAvailabilityTests(unittest.TestCase):
    def test_home_relative_database_uses_the_same_file_after_restart(self):
        with TemporaryDirectory() as directory:
            env = {"HOME": directory, "USERPROFILE": directory, "SRS_DATABASE": "~/demo/calendar.sqlite"}
            with patch.dict(os.environ, env):
                app = create_app({"TESTING": True})
                result = app.test_cli_runner().invoke(args=["fixture-cycle"])
                self.assertEqual(result.exit_code, 0, result.output)
                reopened = create_app({"TESTING": True}).extensions["db"]
                self.assertEqual(Path(reopened.path), Path(directory) / "demo" / "calendar.sqlite")
                self.assertEqual(reopened.health_summary()["active_rooms_count"], 17)

    def test_invalid_import_leaves_the_previous_calendar_unchanged(self):
        snapshot = (
            '{"rooms":[{"source_room_id":"1","name":"Room 1","capacity":4,"active":true}],'
            '"slots":[{"room_id":"1","slot_start":"2026-12-13T11:00Z",'
            '"slot_end":"2026-12-13T11:30Z","is_free":false}]}'
        )
        with TemporaryDirectory() as directory:
            path = Path(directory) / "calendar.sqlite"
            runner = create_app({"TESTING": True, "DATABASE": str(path)}).test_cli_runner()
            args = ["fixture-cycle", "--snapshot", "-"]
            initial = runner.invoke(args=args, input=snapshot)
            self.assertEqual(initial.exit_code, 0, initial.output)
            for invalid in (
                snapshot.replace('"is_free":false', '"is_free":false,"is_free":true'),
                snapshot.replace('"slots":', '"slots":[],"slots":'),
                snapshot.replace("2026-12-13T11:00Z", "0001-01-01T00:00Z"),
            ):
                with self.subTest(snapshot=invalid):
                    rejected = runner.invoke(args=args, input=invalid)
                    self.assertEqual(rejected.exit_code, 1, rejected.output)
                    self.assertIn("Invalid availability snapshot", rejected.output)
            with closing(sqlite3.connect(path)) as connection:
                self.assertEqual(connection.execute("SELECT status FROM read_cycles").fetchall(), [("succeeded",)])
                self.assertEqual(connection.execute("SELECT is_free FROM availability_slots").fetchall(), [(0,)])

    def test_simulated_alert_handles_a_limited_console_encoding(self):
        name = "Smart Jalapeño Room"
        message = build_email("demo@example.test", [{"room_name": name}], is_live=False)
        for encoding, expected in (("ascii", r"Smart Jalape\xf1o Room"), ("utf-8", name)):
            with self.subTest(encoding=encoding):
                output = BytesIO()
                with TextIOWrapper(output, encoding=encoding, write_through=True) as stream:
                    sink = ConsoleEmailSink(stream=stream)
                    self.assertEqual(sink.send(message), "simulated")
                    self.assertIn(expected, output.getvalue().decode(encoding))
                    self.assertIn(name, sink.messages[0].body)
