"""Human-readable output of the detector, in Spanish."""

from collections.abc import Sequence

from ranktracker.vision.mulligan import DetectedMulligan
from ranktracker.vision.timeline import DetectedMatch

TURN_ORDER_LABEL = {"first": "Primero", "second": "Segundo"}
RESULT_LABEL = {"win": "Victoria", "loss": "Derrota"}
PLAYER_LABEL = {"me": "Yo", "opponent": "Rival"}


def format_report(matches: Sequence[DetectedMatch], first_number: int = 1) -> str:
    if not matches:
        return "No se encontraron Partidas."
    lines = []
    for index, match in enumerate(matches, start=first_number):
        turn_order = (
            TURN_ORDER_LABEL[match.turn_order]
            if match.turn_order
            else "Orden de turno desconocido (empezó antes de la grabación)"
        )
        result = RESULT_LABEL[match.result] if match.result else "Sin resultado"
        header = [
            f"Partida {index}: {clock(match.start)} - {clock(match.end)}",
            turn_order,
            result,
            f"{len(match.turns)} Turno" + ("" if len(match.turns) == 1 else "s"),
        ]
        played = sum(1 for play in match.plays if play.kind == "card_play")
        added = len(match.plays) - played
        if played:
            header.append(f"{played} Carta" + (" jugada" if played == 1 else "s jugadas"))
        if added:
            header.append(f"{added} Carta" + (" añadida" if added == 1 else "s añadidas") + " a tu mano")
        lines.append(" | ".join(header))
        if match.mulligan:
            lines.append(f"  {clock(match.mulligan.second)} Mulligan: {mulligan_text(match.mulligan)}")
        for turn in match.turns:
            lines.append(f"  {clock(turn.start)} {PLAYER_LABEL[turn.player]} T{turn.number}")
            lines.extend(
                f"    {clock(play.second)} {play.name}" + ("" if play.kind == "card_play" else " (a tu mano)")
                for play in match.plays
                if (play.player, play.turn_number) == (turn.player, turn.number)
            )
    return "\n".join(lines)


def mulligan_text(mulligan: DetectedMulligan) -> str:
    """The whole hand, so it can be registered by hand if the app could not take it."""
    kept = [entry.name for entry, keep in mulligan.opening_hand if keep]
    returned = [entry for entry, keep in mulligan.opening_hand if not keep]
    if not returned:
        return f"conservas las 4: {', '.join(kept)}"
    changes = "cambias " + ", ".join(f"{old.name} por {new.name}" for old, new in zip(returned, mulligan.replacements))
    return f"conservas {', '.join(kept)} · {changes}" if kept else changes


def clock(second: float) -> str:
    minutes, seconds = divmod(int(second), 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours}:{minutes:02d}:{seconds:02d}" if hours else f"{minutes:02d}:{seconds:02d}"
