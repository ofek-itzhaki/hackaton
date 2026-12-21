"""The samples this server has read, so that a tool can answer for a moment in the past.

The simulator's API serves only its last sample. This server reads it every few seconds and keeps
the samples of the current run. A new run starts an empty history, as its earlier samples
belong to a run that is gone.
"""

from collections import deque

from .components import Reading

KEEP = 256


class History:
    def __init__(self, keep: int = KEEP):
        self.samples: deque[Reading] = deque(maxlen=keep)

    def add(self, reading: Reading) -> None:
        if self.samples and self.samples[-1].run_id != reading.run_id:
            self.samples.clear()
        if self.samples and reading.as_of_s <= self.samples[-1].as_of_s:
            return
        self.samples.append(reading)

    def run_id(self) -> str | None:
        return self.samples[-1].run_id if self.samples else None

    def at(self, at_s: int) -> Reading:
        """The last sample at or before at_s. Raises ValueError with a reason that may be shown."""
        if not self.samples:
            raise ValueError("No sample was kept yet")
        first, last = self.samples[0].as_of_s, self.samples[-1].as_of_s
        if not first <= at_s <= last:
            raise ValueError(f"Only seconds {first} to {last} of the current run are kept")
        return max((s for s in self.samples if s.as_of_s <= at_s), key=lambda s: s.as_of_s)

    def until(self, at_s: int) -> list[Reading]:
        return [s for s in self.samples if s.as_of_s <= at_s]
