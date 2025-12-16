from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field
from datetime import datetime
from threading import Lock
from typing import Deque


@dataclass(slots=True)
class EventLog:
    max_items: int = 200

    _items: Deque[str] = field(init=False, repr=False)
    _lock: Lock = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._items = deque(maxlen=self.max_items)
        self._lock = Lock()

    def append(self, msg: str) -> None:
        ts = datetime.now().strftime("%H:%M:%S")
        line = f"[{ts}] {msg}"
        with self._lock:
            self._items.append(line)

    def items(self) -> list[str]:
        with self._lock:
            return list(self._items)
