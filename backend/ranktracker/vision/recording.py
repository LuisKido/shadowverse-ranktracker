"""Write the detector's matches into the app as they happen, through its HTTP API.

Only appends: what was sent is never changed nor sent again, so the player's own
corrections in the app always win. Turns follow the app's current turn, so a turn
the player advanced by hand is not advanced twice."""

from collections.abc import Callable, Mapping
from typing import Any, Protocol

from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.field_watch import CombatEvent
from ranktracker.vision.plays import DetectedPlay
from ranktracker.vision.report import PLAYER_LABEL
from ranktracker.vision.timeline import DetectedMatch, DetectedTurn
from ranktracker.vision.versus import Versus

NEUTRAL_CLASS_ID = 0
VERSUS_MAX_SECONDS_BEFORE = 60.0
"""The VS screen shows ~2 s before the mulligan: one seen longer before a match was of
another (live missed this match's)."""


class Response(Protocol):
    status_code: int

    def json(self) -> Any: ...


class Http(Protocol):
    """The subset of an httpx client (or FastAPI's TestClient) the recorder uses."""

    def get(self, url: str) -> Response: ...

    def post(self, url: str, json: Any = None) -> Response: ...

    def patch(self, url: str, json: Any = None) -> Response: ...

    def put(self, url: str, json: Any = None) -> Response: ...


class AppRecorder:
    def __init__(
        self,
        http: Http,
        deck_list: int | Callable[[], int | None],
        card_classes: Mapping[int, tuple[int, bool]],
        log: Callable[[str], None],
    ) -> None:
        """deck_list: a fixed list id, or how to ask which list the player chose in the
        app (asked when each match starts). card_classes: (class_id, is_token) by
        card_id, from the catalog."""
        self._http = http
        self._deck_list = deck_list
        self._card_classes = card_classes
        self._log = log
        self._key: float | None = None  # start second of the detected match being written
        self._match: dict | None = None  # the app's match, as last returned by the API
        self._sent: set[tuple] = set()
        self._reported: set = set()
        self._done: set[float] = set()  # detected matches closed or given up
        self._mulligan_done = False  # the mulligan of the match being written was handled
        self._dealt: tuple[int, ...] | None = None  # the cards dealt last shown in the app
        self._versus: tuple[float, Versus] | None = None  # the last VS screen seen, and when

    def field(self, field: dict) -> None:
        """Show the app the field as live reads it, for the live board. Sent every time:
        the watcher sends an unchanged one again now and then, to say live is running."""
        response = self._http.put("/api/live/field", json=field)
        if response.status_code != 200:
            self._report(("field",), f"No pude mostrar el campo en la app: {_message(response)}")

    def hand(self, hand: dict) -> None:
        """Show the app my hand as live reads it (ticket 14): the live board shows it, and
        the app keeps it as the hand at the start of my turn."""
        response = self._http.put("/api/live/hand", json=hand)
        if response.status_code != 200:
            self._report(("hand",), f"No pude mostrar tu mano en la app: {_message(response)}")

    def versus(self, second: float, versus: Versus) -> None:
        """The VS screen live read (ticket 32): the players of the match about to start,
        sent when the match is created in the app."""
        self._versus = (second, versus)

    def my_list(self) -> list[int]:
        """The cards of the list of the match in the app, where my hand is looked for
        first; none before the match is in the app."""
        if self._match is None:
            return []
        return [card["card_id"] for card in self._match["deck_list"]["cards"]]

    def combat(self, event: CombatEvent) -> None:
        """Record an attack or a destroyed follower that live deduced from the field, in
        the app's turn in progress (ticket 28)."""
        if self._match is None:
            self._log(f"Sin Partida en la app: no registro {event.kind} de {event.name}.")
            return
        body = {"card_id": event.card_id, "kind": event.kind, "other_card_id": event.other_card_id, "at_leader": event.at_leader}
        turns = self._match["turns"]
        if event.player is not None and turns and turns[-1]["player"] != event.player and len(turns) > 1:
            # It happened in the turn before: its result showed once the next had begun.
            body["turn"] = turns[-2]
        response = self._http.post(f"/api/matches/{self._match['id']}/events", json=body)
        if response.status_code != 201:
            self._log(f"No pude registrar {event.kind} de {event.name}: {_message(response)}")
            return
        self._match = response.json()["match"]

    def deal(self, cards: list[MatchedCard]) -> None:
        """Show the app the cards dealt while the mulligan is being chosen, so it can show
        their statistics; each hand once."""
        dealt = tuple(card.card_id for card in cards)
        if dealt == self._dealt:
            return
        self._dealt = dealt
        deck_list_id = self._deck_list() if callable(self._deck_list) else self._deck_list
        if deck_list_id is None:
            self._report(("deal_no_deck", dealt), "No sé con qué Mazo juegas: elígelo en la app para ver tu Mulligan.")
            return
        response = self._http.put("/api/live/mulligan", json={"deck_list_id": deck_list_id, "cards": list(dealt)})
        if response.status_code != 200:
            self._report(("deal", dealt), f"No pude mostrar el Mulligan en la app: {_message(response)}")
            return
        self._log("Mulligan en la app: " + ", ".join(card.name for card in cards))

    def sync(self, detected: DetectedMatch, finished: bool = False) -> dict | None:
        """Bring the app up to date with `detected`. When it is `finished`, close it
        and return the closed match as the API returned it."""
        if detected.start in self._done:
            return None
        if detected.start != self._key:
            self._key, self._match, self._sent, self._mulligan_done = detected.start, None, set(), False
        if self._match is not None and not self._refresh():
            return None
        if self._match is None and not self._open(detected):
            if finished:
                self._done.add(detected.start)
            return None
        self._send_mulligan(detected)
        for turn in sorted(detected.turns, key=self._index):
            self._advance_to(turn)
            for play in sorted(detected.plays, key=lambda play: play.second):
                if (play.player, play.turn_number) == (turn.player, turn.number):
                    self._record(play)
        return self._close(detected) if finished else None

    def _open(self, detected: DetectedMatch) -> bool:
        if not detected.turns:
            return False
        if detected.turn_order is None:
            self._report(
                ("no_order", detected.start),
                "Partida empezada antes de arrancar la detección (no se vio el mulligan): no se registra en la app.",
            )
            return False
        deck_list_id = self._deck_list() if callable(self._deck_list) else self._deck_list
        if deck_list_id is None:
            self._report(
                ("no_deck", detected.start),
                "No sé con qué Mazo juegas: elígelo en la app (Nueva Partida) y empieza otra Partida.",
            )
            return False
        body = {"deck_list_id": deck_list_id, "turn_order": detected.turn_order, "detected": True}
        versus = self._versus_before(detected.start)
        if versus is not None:
            body |= {"opponent_name": versus.opponent.name, "opponent_points": versus.opponent.points, "my_points": versus.me.points}
        response = self._http.post("/api/matches", json=body)
        if response.status_code != 201:
            self._report(("open", detected.start), f"No pude crear la Partida en la app: {_message(response)}")
            return False
        self._match = response.json()
        rival = self._match.get("opponent_name")
        against = f" contra {rival}" if rival else ""
        self._log(f"Partida registrada en la app (#{self._match['id']}) con {self._match['deck_list']['deck_name']}{against}.")
        return True

    def _versus_before(self, start: float) -> Versus | None:
        if self._versus is None:
            return None
        second, versus = self._versus
        return versus if 0.0 <= start - second <= VERSUS_MAX_SECONDS_BEFORE else None

    def _send_mulligan(self, detected: DetectedMatch) -> None:
        """Until it gets in, and only if the player did not register it by hand first.
        If the app rejects it (e.g. the match has the wrong deck), it is tried again on
        the next syncs, so correcting the deck in the app is enough."""
        if self._mulligan_done:
            return
        if self._match["mulligan"] is not None:
            self._mulligan_done = True
            return
        mulligan = detected.mulligan
        if mulligan is None:
            self._mulligan_done = True
            if detected.mulligan_problem:
                self._log(f"No pude leer el Mulligan: {detected.mulligan_problem}. Regístralo a mano en la app.")
            else:
                self._log("No pude leer el Mulligan: regístralo a mano en la app.")
            return
        response = self._http.put(
            f"/api/matches/{self._match['id']}/mulligan",
            json={
                "opening_hand": [{"card_id": card.card_id, "kept": kept} for card, kept in mulligan.opening_hand],
                "replacements": [card.card_id for card in mulligan.replacements],
            },
        )
        if response.status_code != 200:
            self._report(
                ("mulligan", self._match["id"]),
                f"No pude registrar el Mulligan: {_message(response)} Lo reintento si corriges el Mazo en la app.",
            )
            return
        self._mulligan_done = True
        self._match = response.json()
        self._log("Mulligan registrado en la app.")

    def _refresh(self) -> bool:
        """Re-read the match from the app: the player may have changed it by hand.
        If it is no longer in progress there (closed or deleted), stop writing it."""
        response = self._http.get("/api/matches/current")
        current = response.json() if response.status_code == 200 else None
        if current is None or current["id"] != self._match["id"]:
            self._log(f"La Partida #{self._match['id']} ya no está en curso en la app: dejo de registrarla.")
            self._done.add(self._key)
            self._match = None
            return False
        self._match = current
        return True

    def _index(self, turn: DetectedTurn) -> int:
        """Position of a turn among the explicit turn advances of the app's match."""
        starter = "me" if self._match is None or self._match["turn_order"] == "first" else "opponent"
        return (turn.number - 1) * 2 + (0 if turn.player == starter else 1)

    def _app_index(self) -> int:
        return len(self._match["turns"]) - 1

    def _advance_to(self, turn: DetectedTurn) -> None:
        while self._app_index() < self._index(turn):
            response = self._http.post(f"/api/matches/{self._match['id']}/turns/next")
            if response.status_code != 200:
                self._report(("advance", self._match["id"]), f"No pude avanzar el Turno en la app: {_message(response)}")
                return
            self._match = response.json()

    def _record(self, play: DetectedPlay) -> None:
        key = (play.player, play.turn_number, play.card_id, play.second, play.kind)
        if key in self._sent:
            return
        self._sent.add(key)
        kind = play.kind
        if kind == "card_added" and self._of_the_opponents_class(play.card_id):
            kind = "opponent_card_added"
            self._log(f"{play.name} fue a la mano del Rival (es de su Clase): la registro así.")
        turn = f"{PLAYER_LABEL[play.player]} T{play.turn_number}"
        what = play.name if play.kind == "card_play" else f"{play.name} (a tu mano)"
        if self._app_index() != self._index(DetectedTurn(play.player, play.turn_number, play.second)):
            self._log(f"{what} ({turn}) se vio tarde y ese Turno ya pasó en la app: no se registró.")
            return
        response = self._http.post(
            f"/api/matches/{self._match['id']}/events", json={"card_id": play.card_id, "kind": kind, "seen": True}
        )
        if response.status_code != 201:
            self._log(f"No pude registrar {what} ({turn}): {_message(response)}")
            return
        recorded = response.json()
        self._match = recorded["match"]
        for warning in recorded["warnings"]:
            self._log(f"Aviso de la app ({turn}): {warning['message']}")
        if play.player == "opponent" and play.kind == "card_play":
            self._learn_opponent_class(play)

    def _of_the_opponents_class(self, card_id: int) -> bool:
        """The opponent's additions can look like mine: a card of their class (known,
        and not my deck's) went to their hand."""
        class_id, _ = self._card_classes.get(card_id, (NEUTRAL_CLASS_ID, True))
        opponent = self._match["opponent_class_id"]
        return opponent is not None and class_id == opponent != self._match["deck_list"]["class_id"]

    def _learn_opponent_class(self, play: DetectedPlay) -> None:
        class_id, is_token = self._card_classes.get(play.card_id, (NEUTRAL_CLASS_ID, True))
        if is_token or class_id == NEUTRAL_CLASS_ID:
            return
        known = self._match["opponent_class_id"]
        if known is None:
            response = self._http.patch(f"/api/matches/{self._match['id']}", json={"opponent_class_id": class_id})
            if response.status_code == 200:
                self._match = response.json()
        elif known != class_id:
            self._report(
                ("class", self._match["id"], class_id),
                f"El Rival jugó {play.name}, de otra Clase que sus Cartas anteriores: revisa la Clase del Rival.",
            )

    def _close(self, detected: DetectedMatch) -> dict | None:
        self._done.add(detected.start)
        complete = detected.complete and detected.result is not None
        response = self._http.post(
            f"/api/matches/{self._match['id']}/close",
            json={"result": detected.result, "record_status": "complete" if complete else "incomplete"},
        )
        if response.status_code != 200:
            self._log(f"No pude cerrar la Partida en la app: {_message(response)}")
            return None
        return response.json()

    def _report(self, key: tuple, text: str) -> None:
        if key not in self._reported:
            self._reported.add(key)
            self._log(text)


def _message(response: Response) -> str:
    try:
        body = response.json()
    except ValueError:
        return f"HTTP {response.status_code}"
    if isinstance(body, dict) and "message" in body:
        return body["message"]
    return f"HTTP {response.status_code}"
