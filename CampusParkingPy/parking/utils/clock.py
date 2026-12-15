"""The system asks a Clock for the current time instead of calling datetime.now() directly.

The program uses SystemClock; the tests use FixedClock so they can set any time
(for example the exact second a permit expires).
"""
from abc import ABC, abstractmethod
from datetime import datetime


class Clock(ABC):
    @abstractmethod
    def now(self):
        """Current time as "YYYY-MM-DD HH:MM:SS"."""


class SystemClock(Clock):
    def now(self):
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


class FixedClock(Clock):
    def __init__(self, time):
        self._time = time

    def now(self):
        return self._time

    def set(self, time):
        self._time = time
