"""Splitting a file into byte ranges that can be downloaded concurrently."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Optional

from hyperdownload.config import MIN_SEGMENT_SIZE, MIN_SPLIT_SIZE


@dataclass
class Segment:
    """A byte range of the remote file. `end` is inclusive; None means unknown size."""

    index: int
    start: int
    end: Optional[int]
    done: int = 0          # bytes already written for this range
    eof: bool = False      # the range was fully received (needed for unknown-size streams)
    active: bool = False   # currently assigned to a worker

    @property
    def length(self) -> Optional[int]:
        return None if self.end is None else self.end - self.start + 1

    @property
    def position(self) -> int:
        """File offset of the next byte to write."""
        return self.start + self.done

    @property
    def complete(self) -> bool:
        if self.eof:
            return True
        return self.length is not None and self.done >= self.length

    @property
    def remaining(self) -> Optional[int]:
        return None if self.end is None else max(0, self.end - self.position + 1)


def plan_segments(total: Optional[int], count: int) -> list[Segment]:
    """Split `total` bytes into at most `count` ranges, never smaller than MIN_SEGMENT_SIZE.

    Files below MIN_SPLIT_SIZE stay in a single segment. Unknown sizes produce one
    open-ended segment that is read until the server closes the stream.
    """
    if total is None:
        return [Segment(0, 0, None)]
    if total == 0:
        return [Segment(0, 0, -1, eof=True)]
    if total < MIN_SPLIT_SIZE or count <= 1:
        return [Segment(0, 0, total - 1)]
    parts = max(1, min(count, total // MIN_SEGMENT_SIZE))
    size = math.ceil(total / parts)
    segments: list[Segment] = []
    for i in range(parts):
        start = i * size
        if start >= total:
            break
        end = min(total, (i + 1) * size) - 1
        segments.append(Segment(len(segments), start, end))
    return segments
