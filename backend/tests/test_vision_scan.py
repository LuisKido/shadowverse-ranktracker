"""Seams: reading frames from a video file, and the scan report."""

import av
import numpy as np

from ranktracker.vision.scan import format_report
from ranktracker.vision.timeline import DetectedMatch, DetectedTurn
from ranktracker.vision.video import sample_frames


def write_video(path, seconds: float, fps: int = 10) -> None:
    with av.open(str(path), mode="w") as container:
        stream = container.add_stream("mpeg4", rate=fps)
        stream.width, stream.height, stream.pix_fmt = 64, 36, "yuv420p"
        for i in range(int(seconds * fps)):
            image = np.full((36, 64, 3), (i * 7) % 255, dtype=np.uint8)
            for packet in stream.encode(av.VideoFrame.from_ndarray(image, format="bgr24")):
                container.mux(packet)
        for packet in stream.encode():
            container.mux(packet)


def test_sample_frames_yields_one_bgr_frame_per_interval_with_its_time(tmp_path):
    video = tmp_path / "match.mp4"
    write_video(video, seconds=3)

    samples = list(sample_frames(video, every=0.5))

    assert [round(second, 2) for second, _ in samples] == [0.0, 0.5, 1.0, 1.5, 2.0, 2.5]
    assert all(frame.shape == (36, 64, 3) and frame.dtype == np.uint8 for _, frame in samples)


def test_report_lists_each_match_with_its_header_and_turns():
    complete = DetectedMatch(
        start=65.0,
        end=600.5,
        complete=True,
        turn_order="second",
        result="loss",
        turns=[
            DetectedTurn(player="opponent", number=1, start=70.0),
            DetectedTurn(player="me", number=1, start=95.5),
        ],
    )
    partial = DetectedMatch(
        start=3700.0, end=3725.0, complete=False, turn_order=None, result=None,
        turns=[DetectedTurn(player="me", number=1, start=3700.0)],
    )

    report = format_report([complete, partial])

    assert report.splitlines() == [
        "Partida 1: 01:05 - 10:00 | Segundo | Derrota | 2 Turnos",
        "  01:10 Rival T1",
        "  01:35 Yo T1",
        "Partida 2: 1:01:40 - 1:02:05 | Orden de turno desconocido (empezó antes de la grabación) | Sin resultado | 1 Turno",
        "  1:01:40 Yo T1",
    ]


def test_report_says_when_no_match_was_found():
    assert format_report([]) == "No se encontraron Partidas."
