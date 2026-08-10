from __future__ import annotations

from collections import defaultdict
from datetime import datetime, timezone


class Observer:
    """Small in-process event recorder with an optional exporter boundary."""

    def __init__(self):
        self._events: list[dict] = []
        self._counts = defaultdict(int)

    def record(self, event_type: str, payload: dict) -> None:
        self._events.append(
            {
                "event_type": event_type,
                "payload": payload,
                "created_at": datetime.now(timezone.utc),
            }
        )
        self._counts[event_type] += 1

    def count(self, event_type: str) -> int:
        return self._counts[event_type]

    def last(self, event_type: str) -> dict:
        for event in reversed(self._events):
            if event["event_type"] == event_type:
                return event["payload"]
        raise KeyError(event_type)
