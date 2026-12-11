"""A LibCal grid fixture serves only the dates requested by the worker."""

import json
from urllib.parse import parse_qs

from study_room_sniper.campus_time import CAMPUS_ZONE, as_utc


def slice_grid_reply(reply: bytes, request_body: bytes) -> bytes:
    dates = parse_qs(request_body.decode("ascii"))
    start, end = dates["start"][0], dates["end"][0]
    payload = json.loads(reply)
    payload["slots"] = [
        slot for slot in payload["slots"]
        if start <= as_utc(slot["start"]).astimezone(CAMPUS_ZONE).date().isoformat() < end
    ]
    return json.dumps(payload).encode()
