from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Deque


@dataclass(slots=True)
class RateEstimator:
    window_s: float = 2.0

    _t: Deque[float] = field(init=False, repr=False)

    def __post_init__(self) -> None:
        self._t = deque()

    def tick(self, t: float | None = None) -> float:
        now = time.time() if t is None else t
        self._t.append(now)
        cutoff = now - self.window_s
        while self._t and self._t[0] < cutoff:
            self._t.popleft()
        if len(self._t) < 2:
            return 0.0
        dt = self._t[-1] - self._t[0]
        if dt <= 0:
            return 0.0
        return (len(self._t) - 1) / dt
