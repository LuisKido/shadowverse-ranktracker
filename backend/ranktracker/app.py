import os
from collections.abc import Callable
from contextlib import asynccontextmanager
from dataclasses import asdict
from pathlib import Path

from typing import Annotated, Literal

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StringConstraints, model_validator
from sqlalchemy import create_engine

from ranktracker.card_thumbs import THUMBS_DIR, CardThumbnails
from ranktracker.card_effects import CardEffects, has_fusion, load_card_effects
from ranktracker.catalog import CardCatalog, UnknownCard
from ranktracker.decks import DeckInUse, DeckNotFound, Decks
from ranktracker.fusion import FusionCheck
from ranktracker.matches import (
    CardNotInDeckList,
    EventKind,
    InconsistentMulligan,
    MatchClosed,
    OPENING_HAND_SIZE,
    MatchInProgress,
    Matches,
    NotFound,
    OpponentClassRequired,
    Player,
    RecordStatus,
    Result,
    ResultRequired,
    Turn,
    TurnNotReached,
    TurnOrder,
    VersusPlayers,
)
from ranktracker.live_board import BoardField, BoardFollower, LiveBoard, LiveField, LiveHand, ReadHand, ReadHandCard, build_board
from ranktracker.live_mulligan import LiveCard, LiveMulligan, LiveMulliganView, SideAdvice
from ranktracker.stats import DEFAULT_SMALL_SAMPLE, Filters, Stats
from ranktracker.tags import BlankTag
from ranktracker.db import migrate_to_head, schema_version
from ranktracker.latam import InvalidDeckLink, LatamSiteClient, LatamSource, LatamUnavailable

DEFAULT_DATABASE_URL = f"sqlite:///{Path(__file__).parent.parent / 'ranktracker.db'}"


class DeckLinkBody(BaseModel):
    link: str


class NewDeckBody(DeckLinkBody):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class NewMatchBody(BaseModel):
    deck_list_id: int
    turn_order: TurnOrder
    mode: str = "ranked"
    format: str = "rotation"
    detected: bool = False
    # Both players as the VS screen showed them (ticket 32); live sends them when it saw it.
    opponent_name: str | None = None
    opponent_points: int | None = None
    my_points: int | None = None


class TurnBody(BaseModel):
    player: Player
    number: int


class NewEventBody(BaseModel):
    card_id: int
    kind: EventKind = "card_play"
    turn: TurnBody | None = None  # by default, the current turn
    seen: bool = False
    """live saw it on screen (rather than the player recording it): a card with Fusion
    seen enlarged may not have been played (ranktracker.fusion)."""
    other_card_id: int | None = None
    """An attack's target, or the follower that destroyed this one (ticket 28)."""
    at_leader: bool = False

    @model_validator(mode="after")
    def _one_target(self) -> "NewEventBody":
        if self.kind == "attack" and (self.other_card_id is None) == (not self.at_leader):
            raise ValueError("an attack has a target follower or the leader, not both")
        if self.at_leader and self.kind != "attack":
            raise ValueError("only an attack can be at the leader")
        if self.other_card_id is not None and self.kind not in ("attack", "destroyed", "opponent_destroyed"):
            raise ValueError("only attacks and destroyed followers have another card")
        return self


class TagBody(BaseModel):
    tag: str


class OpeningHandCard(BaseModel):
    card_id: int
    kept: bool


def stats_filters(
    turn_order: TurnOrder | None = None,
    opponent_class_id: int | None = None,
    deck_id: int | None = None,
    deck_list_id: int | None = None,
    mode: str = "ranked",
    format: str = "rotation",
    origin: Literal["all", "manual", "detected"] = "all",
    opponent_tag: str | None = None,
) -> Filters:
    """The filters every statistic shares, from the query string."""
    return Filters(turn_order, opponent_class_id, deck_id, deck_list_id, mode, format, origin, opponent_tag)


StatsFilters = Annotated[Filters, Depends(stats_filters)]
SmallSample = Annotated[int, Query(ge=1)]


class LiveFollowerBody(BaseModel):
    name: str | None = None
    attack: int | None = None
    defense: int | None = None


class LiveFieldBody(BaseModel):
    """The field as live reads it: None where a number could not be read."""

    opponent_leader: int | None = None
    my_leader: int | None = None
    opponent: list[LiveFollowerBody] = []
    me: list[LiveFollowerBody] = []


class LiveHandCardBody(BaseModel):
    card_id: int | None = None
    cost: int | None = None
    doubtful: bool = False


class LiveHandBody(BaseModel):
    """My hand as live reads it (ticket 14 of phase 2): the cards left to right, and what
    the hand counter says."""

    count: int | None = None
    my_turn: bool = True
    cards: list[LiveHandCardBody] = []


class LiveMulliganBody(BaseModel):
    deck_list_id: int
    cards: list[int]
    """The cards dealt, in screen order."""


class MulliganBody(BaseModel):
    opening_hand: list[OpeningHandCard]
    replacements: list[int]


class MatchChangesBody(BaseModel):
    opponent_class_id: int | None = None
    note: str | None = None
    deck_list_id: int | None = None


class ChosenDeckListBody(BaseModel):
    deck_list_id: int


class CloseMatchBody(BaseModel):
    result: Result | None = None
    concession: bool = False
    record_status: RecordStatus = "complete"
    note: str | None = None
    opponent_class_id: int | None = None


def domain_error(status_code: int, code: str, message: str) -> JSONResponse:
    """Domain errors share one shape: a stable code for the UI and a message in Spanish."""
    return JSONResponse(status_code=status_code, content={"code": code, "message": message})


def create_app(
    database_url: str | None = None,
    latam_source: LatamSource | None = None,
    clock: Callable[[], float] | None = None,
    card_effects: dict[int, CardEffects] | None = None,
    card_thumbs_dir: Path = THUMBS_DIR,
) -> FastAPI:
    """clock: for the live field's age and the Fusion window (time.monotonic by default).
    card_effects: what the cards of my decks do (card_effects.json by default).
    card_thumbs_dir: where the thumbnails of the cards' art are kept."""
    database_url = database_url or os.environ.get("RANKTRACKER_DATABASE_URL", DEFAULT_DATABASE_URL)
    latam_source = latam_source or LatamSiteClient()
    engine = create_engine(database_url)
    catalog = CardCatalog(engine)
    decks = Decks(engine, catalog, latam_source)
    card_effects = load_card_effects() if card_effects is None else card_effects
    matches = Matches(engine, decks, catalog, card_effects)
    stats = Stats(engine)
    card_thumbnails = CardThumbnails(lambda image_hash: latam_source.fetch_card_image(image_hash), card_thumbs_dir)
    live_mulligan = LiveMulligan()
    live_field = LiveField(clock) if clock else LiveField()
    live_hand = LiveHand(clock) if clock else LiveHand()
    fusion_check = FusionCheck(clock) if clock else FusionCheck()

    def resolve_fusions() -> None:
        for event_id, state in fusion_check.resolve(live_field.current()).items():
            matches.set_fusion(event_id, state)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        migrate_to_head(database_url)
        yield
        engine.dispose()

    app = FastAPI(title="Shadowverse RankTracker", lifespan=lifespan)

    @app.exception_handler(LatamUnavailable)
    def latam_unavailable(request: Request, error: LatamUnavailable):
        return domain_error(502, "latam_unavailable", "El sitio de Shadowverse LatAm no respondió. Intenta más tarde.")

    @app.exception_handler(NotFound)
    def not_found(request: Request, error: NotFound):
        return domain_error(404, "not_found", "No existe lo que buscas.")

    @app.exception_handler(MatchInProgress)
    def match_in_progress(request: Request, error: MatchInProgress):
        return domain_error(409, "match_in_progress", "Ya hay una Partida en curso. Ciérrala antes de empezar otra.")

    @app.exception_handler(MatchClosed)
    def match_closed(request: Request, error: MatchClosed):
        return domain_error(409, "match_closed", "La Partida ya está cerrada.")

    @app.exception_handler(OpponentClassRequired)
    def opponent_class_required(request: Request, error: OpponentClassRequired):
        return domain_error(422, "opponent_class_required", "Indica la Clase rival antes de cerrar la Partida.")

    @app.exception_handler(DeckNotFound)
    def deck_not_found(request: Request, error: DeckNotFound):
        return domain_error(404, "not_found", "No existe ese Mazo.")

    @app.exception_handler(DeckInUse)
    def deck_in_use(request: Request, error: DeckInUse):
        return domain_error(409, "deck_in_use", "Hay una Partida en curso con este Mazo: ciérrala antes de borrarlo.")

    @app.exception_handler(TurnNotReached)
    def turn_not_reached(request: Request, error: TurnNotReached):
        return domain_error(422, "turn_not_reached", "Ese Turno todavía no llega.")

    @app.exception_handler(ResultRequired)
    def result_required(request: Request, error: ResultRequired):
        return domain_error(422, "result_required", "Indica el Resultado antes de cerrar la Partida.")

    @app.exception_handler(BlankTag)
    def blank_tag(request: Request, error: BlankTag):
        return domain_error(422, "blank_tag", "La Etiqueta no puede estar vacía.")

    @app.exception_handler(InconsistentMulligan)
    def inconsistent_mulligan(request: Request, error: InconsistentMulligan):
        return domain_error(
            422,
            "inconsistent_mulligan",
            "El Mulligan necesita 4 Cartas en la Mano inicial y un Reemplazo por cada Carta Devuelta.",
        )

    @app.exception_handler(CardNotInDeckList)
    def card_not_in_deck_list(request: Request, error: CardNotInDeckList):
        return domain_error(422, "card_not_in_deck_list", "Las Cartas del Mulligan tienen que estar en tu Lista.")

    @app.exception_handler(UnknownCard)
    def unknown_card(request: Request, error: UnknownCard):
        ids = ", ".join(str(card_id) for card_id in error.card_ids)
        return domain_error(422, "unknown_card", f"Hay Cartas que no están en el catálogo: {ids}.")

    @app.exception_handler(InvalidDeckLink)
    def invalid_deck_link(request: Request, error: InvalidDeckLink):
        return domain_error(
            422,
            "invalid_deck_link",
            "El link no corresponde a un mazo válido de 40 Cartas. Cópialo de nuevo desde el Deck Portal.",
        )

    @app.get("/api/health")
    def health():
        return {"status": "ok", "schema_version": schema_version(engine)}

    @app.get("/api/catalog")
    def catalog_summary():
        return catalog.summary()

    @app.post("/api/catalog/sync")
    def sync_catalog():
        return catalog.sync(latam_source)

    @app.get("/api/cards/{card_id}/art")
    def card_art(card_id: int):
        card = catalog.cards_by_id([card_id]).get(card_id)
        if card is None or not card.card_image_hash:
            raise NotFound()
        return Response(
            card_thumbnails.get(card.card_image_hash),
            media_type="image/jpeg",
            headers={"Cache-Control": "public, max-age=604800"},  # a card's art does not change
        )

    @app.get("/api/cards")
    def search_cards(
        q: str = "",
        class_id: Annotated[list[int], Query()] = [],
        is_token: bool | None = None,
    ):
        return [
            asdict(card) | {"has_fusion": has_fusion(card)}
            for card in catalog.search(q, class_ids=class_id, is_token=is_token)
        ]

    @app.post("/api/decks/import/preview")
    def preview_deck_import(body: DeckLinkBody):
        return decks.preview(body.link)

    @app.get("/api/decks")
    def list_decks():
        return decks.list()

    @app.post("/api/decks", status_code=201)
    def create_deck(body: NewDeckBody):
        deck = decks.create(body.name, body.link)
        matches.choose_deck_list(deck.current_list.id)  # imported to be played next
        return deck

    @app.post("/api/matches", status_code=201)
    def start_match(body: NewMatchBody):
        players = VersusPlayers(body.opponent_name, body.opponent_points, body.my_points)
        match = matches.start(body.deck_list_id, body.turn_order, body.mode, body.format, body.detected, players)
        live_mulligan.clear()
        # The field is not cleared here: live may send the first turn's field just before
        # it creates the match. Closing a match clears it.
        return match

    @app.post("/api/matches/{match_id}/turns/next")
    def next_turn(match_id: int):
        return matches.next_turn(match_id)

    @app.post("/api/matches/{match_id}/events", status_code=201)
    def record_event(match_id: int, body: NewEventBody):
        turn = Turn(player=body.turn.player, number=body.turn.number) if body.turn else None
        card = catalog.cards_by_id([body.card_id]).get(body.card_id)
        if not body.seen or body.kind != "card_play" or card is None:
            return matches.record_event(match_id, body.card_id, body.kind, turn, other_card_id=body.other_card_id, at_leader=body.at_leader)
        field = live_field.current()
        player = turn.player if turn else matches.get(match_id).current_turn.player
        fusion = fusion_check.judge(card, player, field)
        recorded = matches.record_event(match_id, body.card_id, body.kind, turn, fusion=fusion)
        if fusion == "pending" and field is not None:
            fusion_check.wait(recorded.match.events[-1].id, card, player, field)
        return recorded

    @app.put("/api/matches/{match_id}/mulligan")
    def set_mulligan(match_id: int, body: MulliganBody):
        return matches.set_mulligan(
            match_id,
            opening_hand=[(card.card_id, card.kept) for card in body.opening_hand],
            replacements=body.replacements,
        )

    @app.post("/api/matches/{match_id}/opponent-tags")
    def add_opponent_tag(match_id: int, body: TagBody):
        return matches.add_opponent_tag(match_id, body.tag)

    @app.delete("/api/matches/{match_id}/opponent-tags")
    def remove_opponent_tag(match_id: int, tag: str):
        return matches.remove_opponent_tag(match_id, tag)

    @app.get("/api/opponent-tags")
    def opponent_tag_suggestions():
        return matches.opponent_tag_suggestions()

    @app.delete("/api/matches/{match_id}/events/{event_id:int}")
    def remove_event(match_id: int, event_id: int):
        return matches.remove_event(match_id, event_id)

    @app.delete("/api/matches/{match_id}/events/last")
    def undo_last_event(match_id: int):
        return matches.undo_last_event(match_id)

    @app.patch("/api/matches/{match_id}")
    def update_match(match_id: int, body: MatchChangesBody):
        return matches.update(match_id, **body.model_dump(exclude_unset=True))

    @app.post("/api/matches/{match_id}/close")
    def close_match(match_id: int, body: CloseMatchBody):
        closed = matches.close(match_id, **body.model_dump())
        live_field.clear()
        live_hand.clear()
        fusion_check.clear()
        return closed

    @app.delete("/api/decks/{deck_id}", status_code=204)
    def delete_deck(deck_id: int):
        decks.delete(deck_id)

    @app.get("/api/matches/defaults")
    def new_match_defaults():
        return matches.defaults()

    @app.put("/api/matches/defaults")
    def choose_deck_list(body: ChosenDeckListBody):
        return matches.choose_deck_list(body.deck_list_id)

    @app.get("/api/matches/current")
    def current_match():
        return matches.current()

    @app.get("/api/matches")
    def match_history():
        return matches.history()

    @app.get("/api/matches/{match_id:int}")
    def get_match(match_id: int):
        return matches.get(match_id)

    @app.delete("/api/matches/{match_id:int}", status_code=204)
    def delete_match(match_id: int):
        matches.delete(match_id)

    @app.get("/api/stats/winrate")
    def winrate_stats(filters: StatsFilters, small_sample: SmallSample = DEFAULT_SMALL_SAMPLE):
        return stats.winrate(filters, small_sample)

    @app.get("/api/stats/cards")
    def card_stats(filters: StatsFilters, small_sample: SmallSample = DEFAULT_SMALL_SAMPLE):
        return stats.cards(filters, small_sample)

    @app.get("/api/stats/mulligan")
    def mulligan_stats(filters: StatsFilters, small_sample: SmallSample = DEFAULT_SMALL_SAMPLE):
        return stats.mulligan(filters, small_sample)

    @app.get("/api/stats/opponent-cards")
    def opponent_card_stats(filters: StatsFilters, small_sample: SmallSample = DEFAULT_SMALL_SAMPLE):
        return stats.opponent_cards(filters, small_sample)

    @app.put("/api/live/field")
    def report_live_field(body: LiveFieldBody):
        """`live` reports the field each time its reading settles on something new."""
        follower = lambda entry: BoardFollower(name=entry.name, attack=entry.attack, defense=entry.defense)
        live_field.set(
            BoardField(
                opponent_leader=body.opponent_leader,
                my_leader=body.my_leader,
                opponent=[follower(entry) for entry in body.opponent],
                me=[follower(entry) for entry in body.me],
            )
        )
        resolve_fusions()
        return {"ok": True}

    @app.put("/api/live/hand")
    def report_live_hand(body: LiveHandBody):
        """`live` reports my hand each time its reading settles on something new."""
        cards = [ReadHandCard(card_id=entry.card_id, cost=entry.cost, doubtful=entry.doubtful) for entry in body.cards]
        live_hand.set(ReadHand(count=body.count, cards=cards, my_turn=body.my_turn))
        if body.my_turn:
            matches.keep_hand([(card.card_id, card.cost, card.doubtful) for card in cards], body.count)
        return {"ok": True}

    @app.get("/api/live/board")
    def current_live_board(small_sample: SmallSample = DEFAULT_SMALL_SAMPLE) -> LiveBoard | None:
        """The coach's board of the match in progress, or None."""
        resolve_fusions()
        match = matches.current()
        if match is None:
            return None
        card_ids = {event.card_id for event in match.events}
        if match.mulligan is not None:
            card_ids |= {entry.card_id for entry in match.mulligan.opening_hand + match.mulligan.replacements}
        hand = live_hand.current()
        if hand is not None:
            card_ids |= {card.card_id for card in hand.cards if card.card_id is not None}
        known = catalog.cards_by_id(card_ids)
        generated = {
            card_id
            for card in known.values()
            for effect in (card_effects[card.base_card_id].effects if card.base_card_id in card_effects else ())
            for card_id in effect.generates
        }
        known |= catalog.cards_by_id(generated - known.keys())
        record = (0, 0) if match.opponent_name is None else matches.record_against(match.opponent_name, match.id)
        return build_board(match, live_field.current(), stats, known, small_sample, card_effects, hand, record)

    @app.put("/api/live/mulligan")
    def report_live_mulligan(body: LiveMulliganBody):
        """`live` reports the cards dealt while the player is choosing the mulligan."""
        if len(body.cards) != OPENING_HAND_SIZE:
            raise InconsistentMulligan()
        deck_list = decks.deck_list(body.deck_list_id)
        if deck_list is None:
            raise NotFound()
        if not set(body.cards) <= {entry.card_id for entry in deck_list.cards}:
            raise CardNotInDeckList()
        live_mulligan.set(body.deck_list_id, body.cards)
        return {"deck_list_id": body.deck_list_id, "cards": body.cards}

    @app.get("/api/live/mulligan")
    def current_live_mulligan(small_sample: Annotated[int, Query(ge=1)] = DEFAULT_SMALL_SAMPLE) -> LiveMulliganView | None:
        """The mulligan being chosen, each card with its statistics going first and second
        (the turn order is not known yet), or None. A card counts every match of a deck of
        mine that carries it: a new version of a deck starts with no matches of its own."""
        current = live_mulligan.current()
        if current is None:
            return None
        deck_list_id, card_ids = current
        deck_list = decks.deck_list(deck_list_id)
        if deck_list is None:
            return None
        sides = {
            order: {
                card.base_card_id: card
                for card in stats.mulligan(Filters(turn_order=order), small_sample).cards
            }
            for order in ("first", "second")
        }
        known = catalog.cards_by_id(card_ids)

        def advice(order: str, base_id: int) -> SideAdvice | None:
            card = sides[order].get(base_id)
            return None if card is None else SideAdvice.of(card)

        return LiveMulliganView(
            deck_list_id=deck_list_id,
            deck_id=deck_list.deck_id,
            deck_name=deck_list.deck_name,
            cards=[
                LiveCard(
                    card_id=card_id,
                    base_card_id=known[card_id].base_card_id,
                    name=known[card_id].name,
                    cost=known[card_id].cost,
                    first=advice("first", known[card_id].base_card_id),
                    second=advice("second", known[card_id].base_card_id),
                )
                for card_id in card_ids
            ],
        )

    return app
