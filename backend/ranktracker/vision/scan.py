"""Scan a recording and list the matches it contains.

    python -m ranktracker.vision.scan "samples/grabaciones/partida.mp4"
"""

import argparse
import sys
import time
from collections.abc import Sequence

from ranktracker.vision.screen import FrameClassifier
from ranktracker.vision.timeline import DEFAULT_IDLE_GAP, DetectedMatch, build_matches
from ranktracker.vision.video import sample_frames

_TURN_ORDER = {"first": "Primero", "second": "Segundo"}
_RESULT = {"win": "Victoria", "loss": "Derrota"}
_PLAYER = {"me": "Yo", "opponent": "Rival"}


def format_report(matches: Sequence[DetectedMatch]) -> str:
    if not matches:
        return "No se encontraron Partidas."
    lines = []
    for index, match in enumerate(matches, start=1):
        turn_order = (
            _TURN_ORDER[match.turn_order]
            if match.turn_order
            else "Orden de turno desconocido (empezó antes de la grabación)"
        )
        result = _RESULT[match.result] if match.result else "Sin resultado"
        turns = f"{len(match.turns)} Turno" + ("" if len(match.turns) == 1 else "s")
        lines.append(
            f"Partida {index}: {_clock(match.start)} - {_clock(match.end)} | {turn_order} | {result} | {turns}"
        )
        lines.extend(f"  {_clock(turn.start)} {_PLAYER[turn.player]} T{turn.number}" for turn in match.turns)
    return "\n".join(lines)


def _clock(second: float) -> str:
    minutes, seconds = divmod(int(second), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Lista las Partidas de una grabación.")
    parser.add_argument("video", help="grabación de OBS (MKV o MP4)")
    parser.add_argument("--every", type=float, default=0.5, help="segundos entre fotogramas analizados")
    parser.add_argument("--idle-gap", type=float, default=DEFAULT_IDLE_GAP, help="segundos sin Turnos que cierran una Partida")
    args = parser.parse_args(argv)

    classifier = FrameClassifier()
    started = time.monotonic()
    samples = [(second, classifier.classify(frame)) for second, frame in sample_frames(args.video, args.every)]
    print(format_report(build_matches(samples, idle_gap=args.idle_gap)))
    print(f"\n{len(samples)} fotogramas analizados en {time.monotonic() - started:.0f} s.", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
