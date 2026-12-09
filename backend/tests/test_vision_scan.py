"""Seams: reading frames from a video file, and the scan report."""

import av
import numpy as np

from ranktracker.vision.plays import DetectedPlay
from ranktracker.vision.report import format_report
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


def test_report_lists_each_card_play_under_its_turn():
    match = DetectedMatch(
        start=0.0, end=100.0, complete=True, turn_order="first", result="win",
        turns=[DetectedTurn(player="me", number=1, start=10.0), DetectedTurn(player="opponent", number=1, start=20.0)],
        plays=[
            DetectedPlay(player="me", turn_number=1, card_id=1, name="Apolo, Emisario del Cielo", second=12.5),
            DetectedPlay(player="opponent", turn_number=1, card_id=2, name="Premonición", second=24.0),
            DetectedPlay(player="opponent", turn_number=1, card_id=3, name="Destructor Ardiente", second=31.0),
        ],
    )

    assert format_report([match]).splitlines() == [
        "Partida 1: 00:00 - 01:40 | Primero | Victoria | 2 Turnos | 3 Cartas jugadas",
        "  00:10 Yo T1",
        "    00:12 Apolo, Emisario del Cielo",
        "  00:20 Rival T1",
        "    00:24 Premonición",
        "    00:31 Destructor Ardiente",
    ]


def test_report_shows_the_mulligan_read_before_the_turns():
    from ranktracker.vision.cards import MatchedCard
    from ranktracker.vision.mulligan import DetectedMulligan

    entry = lambda name: MatchedCard(card_id=hash(name), name=name, score=100.0)
    match = DetectedMatch(
        start=0.0, end=100.0, complete=True, turn_order="first", result=None,
        turns=[DetectedTurn(player="me", number=1, start=10.0)],
        mulligan=DetectedMulligan(
            second=8.0,
            opening_hand=[(entry("A"), True), (entry("B"), False), (entry("C"), True), (entry("D"), True)],
            replacements=[entry("E")],
        ),
    )

    assert format_report([match]).splitlines()[1:] == ["  00:08 Mulligan: conservas A, C, D · cambias B por E", "  00:10 Yo T1"]
