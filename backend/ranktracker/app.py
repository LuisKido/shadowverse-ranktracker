import os
from contextlib import asynccontextmanager
from pathlib import Path

from typing import Annotated

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, StringConstraints
from sqlalchemy import create_engine

from ranktracker.catalog import CardCatalog, UnknownCard
from ranktracker.decks import Decks
from ranktracker.matches import (
    CardNotInDeckList,
    EventKind,
    InconsistentMulligan,
    MatchClosed,
    Matches,
    MatchInProgress,
    NotFound,
    OpponentClassRequired,
    RecordStatus,
    Result,
    TurnOrder,
)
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


class NewEventBody(BaseModel):
    card_id: int
    kind: EventKind = "card_play"


class TagBody(BaseModel):
    tag: str


class OpeningHandCard(BaseModel):
    card_id: int
    kept: bool


class MulliganBody(BaseModel):
    opening_hand: list[OpeningHandCard]
    replacements: list[int]


class MatchChangesBody(BaseModel):
    opponent_class_id: int | None = None
    note: str | None = None


class CloseMatchBody(BaseModel):
    result: Result
    concession: bool = False
    record_status: RecordStatus = "complete"
    note: str | None = None
    opponent_class_id: int | None = None


def domain_error(status_code: int, code: str, message: str) -> JSONResponse:
    """Domain errors share one shape: a stable code for the UI and a message in Spanish."""
    return JSONResponse(status_code=status_code, content={"code": code, "message": message})


def create_app(database_url: str | None = None, latam_source: LatamSource | None = None) -> FastAPI:
    database_url = database_url or os.environ.get("RANKTRACKER_DATABASE_URL", DEFAULT_DATABASE_URL)
    latam_source = latam_source or LatamSiteClient()
    engine = create_engine(database_url)
    catalog = CardCatalog(engine)
    decks = Decks(engine, catalog, latam_source)
    matches = Matches(engine, decks, catalog)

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

    @app.get("/api/cards")
    def search_cards(
        q: str = "",
        class_id: Annotated[list[int], Query()] = [],
        is_token: bool | None = None,
    ):
        return catalog.search(q, class_ids=class_id, is_token=is_token)

    @app.post("/api/decks/import/preview")
    def preview_deck_import(body: DeckLinkBody):
        return decks.preview(body.link)

    @app.get("/api/decks")
    def list_decks():
        return decks.list()

    @app.post("/api/decks", status_code=201)
    def create_deck(body: NewDeckBody):
        return decks.create(body.name, body.link)

    @app.post("/api/matches", status_code=201)
    def start_match(body: NewMatchBody):
        return matches.start(body.deck_list_id, body.turn_order, body.mode, body.format)

    @app.post("/api/matches/{match_id}/turns/next")
    def next_turn(match_id: int):
        return matches.next_turn(match_id)

    @app.post("/api/matches/{match_id}/events", status_code=201)
    def record_event(match_id: int, body: NewEventBody):
        return matches.record_event(match_id, body.card_id, body.kind)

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

    @app.delete("/api/matches/{match_id}/events/last")
    def undo_last_event(match_id: int):
        return matches.undo_last_event(match_id)

    @app.patch("/api/matches/{match_id}")
    def update_match(match_id: int, body: MatchChangesBody):
        return matches.update(match_id, **body.model_dump(exclude_unset=True))

    @app.post("/api/matches/{match_id}/close")
    def close_match(match_id: int, body: CloseMatchBody):
        return matches.close(match_id, **body.model_dump())

    @app.get("/api/matches/defaults")
    def new_match_defaults():
        return matches.defaults()

    @app.get("/api/matches/current")
    def current_match():
        return matches.current()

    return app
