"""Read frames from a recording (OBS: MKV or MP4)."""

from collections.abc import Iterator
from pathlib import Path

import av
import numpy as np

_EPSILON = 1e-3


def sample_frames(path: Path | str, every: float = 0.5) -> Iterator[tuple[float, np.ndarray]]:
    """Yield (second, BGR frame) roughly every `every` seconds, decoding in order."""
    with av.open(str(path)) as container:
        stream = container.streams.video[0]
        stream.thread_type = "AUTO"
        target = 0.0
        for frame in container.decode(stream):
            second = frame.time
            if second is None or second + _EPSILON < target:
                continue
            yield second, frame.to_ndarray(format="bgr24")
            while target <= second + _EPSILON:
                target += every
