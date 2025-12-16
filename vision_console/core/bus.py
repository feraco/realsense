from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from threading import Lock
from typing import Callable, Deque, Generic, TypeVar

T = TypeVar("T")


@dataclass(slots=True)
class Subscriber(Generic[T]):
    name: str
    on_item: Callable[[T], None]
    max_queue: int


class FrameBus(Generic[T]):
    """A simple non-blocking pub/sub bus with a ring buffer.

    - `publish` never blocks; if a subscriber queue is full, it drops the oldest.
    - `latest()` returns the newest published item.
    """

    def __init__(self, *, ring_size: int = 30) -> None:
        self._ring: Deque[T] = deque(maxlen=ring_size)
        self._ring_lock = Lock()

        self._subs_lock = Lock()
        self._sub_queues: dict[str, Deque[T]] = {}
        self._sub_callbacks: dict[str, Callable[[T], None]] = {}
        self._sub_max: dict[str, int] = {}

        self._dropped_total = 0

    @property
    def dropped_total(self) -> int:
        return self._dropped_total

    def subscribe(self, name: str, on_item: Callable[[T], None], *, max_queue: int = 1) -> None:
        with self._subs_lock:
            self._sub_queues[name] = deque(maxlen=max_queue)
            self._sub_callbacks[name] = on_item
            self._sub_max[name] = max_queue

    def unsubscribe(self, name: str) -> None:
        with self._subs_lock:
            self._sub_queues.pop(name, None)
            self._sub_callbacks.pop(name, None)
            self._sub_max.pop(name, None)

    def publish(self, item: T) -> None:
        with self._ring_lock:
            # deque(maxlen=...) drops the oldest automatically; count it.
            if self._ring.maxlen is not None and len(self._ring) >= self._ring.maxlen:
                self._dropped_total += 1
            self._ring.append(item)

        callbacks: list[tuple[Deque[T], Callable[[T], None], int]] = []
        with self._subs_lock:
            for n, q in self._sub_queues.items():
                callbacks.append((q, self._sub_callbacks[n], self._sub_max[n]))

        for q, cb, maxlen in callbacks:
            # non-blocking: keep only latest `maxlen` items
            if len(q) >= maxlen:
                q.popleft()
                self._dropped_total += 1
            q.append(item)
            # fire callback on publisher thread; callback must be fast
            try:
                cb(item)
            except Exception:
                # swallow; callbacks must not bring down capture
                pass

    def latest(self) -> T | None:
        with self._ring_lock:
            if not self._ring:
                return None
            return self._ring[-1]
