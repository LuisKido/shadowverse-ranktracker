"""Play points: what a player can spend on a turn, to tell a play from a card the game
only shows enlarged (Sinciro, when its Fusion is used).

A player has as many play points as their turn number, up to MAX_PP, and the player
going second has one extra (Luis, 2026-12-09: Sinciro, cost 6, can be played on turn 5
going second at the earliest)."""

from typing import Literal

Player = Literal["me", "opponent"]
TurnOrder = Literal["first", "second"]
"""As in ranktracker.matches, which uses this module."""

MAX_PP = 10


def goes_second(player: Player, turn_order: TurnOrder) -> bool:
    """turn_order is mine: the opponent goes second when I go first."""
    return (turn_order == "second") == (player == "me")


def max_play_points(turn_number: int, player: Player, turn_order: TurnOrder) -> int:
    """The most a player can spend on their turn_number-th turn, the extra PP included."""
    return min(turn_number, MAX_PP) + (1 if goes_second(player, turn_order) else 0)


def play_doubt(name: str, cost: int, turn_number: int, player: Player, turn_order: TurnOrder) -> str | None:
    """Why a card play cannot be one, or None when the player could pay it."""
    points = max_play_points(turn_number, player, turn_order)
    if cost <= points:
        return None
    if player == "me":
        return (
            f"{name} cuesta {cost} y en tu Turno {turn_number} tienes como mucho {points} PP: "
            "pudo ser una Fusión u otro efecto que la muestra en grande. Si no la jugaste, quítala con ✕."
        )
    return (
        f"{name} cuesta {cost} y en su Turno {turn_number} el Rival tiene como mucho {points} PP: "
        "pudo ser una Fusión u otro efecto que la muestra en grande. Si no la jugó, quítala con ✕."
    )
