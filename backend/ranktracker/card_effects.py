"""What a card does, for the record to deduce what follows a play (ticket 15 of phase 2).

Two sources. card_effects.json, written by hand for the cards of my decks, says what each
one draws, searches or generates. The effect text is free text, so it is not interpreted: only the keywords the site marks
(<color=Keyword>…</color>) are read. A keyword followed by a colon is an ability of the
card ("Fusión: Amuletos de Artefacto"); one in the middle of a sentence is only mentioned
("Cada vez que usas Fusión, …").
"""

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ranktracker.latam import Card

FUSION = "Fusión"
CARD_EFFECTS_FILE = Path(__file__).with_name("card_effects.json")
SEARCH_TYPES = ("follower", "amulet", "spell")

_ABILITY = re.compile(r"<color=Keyword>([^<]+)</color>(?:\s*\(\d+\))?(?:</b>)?\s*:")


def abilities(skill_text: str) -> set[str]:
    return set(_ABILITY.findall(skill_text))


def has_fusion(card: Card) -> bool:
    """The game shows a card with Fusion enlarged when the Fusion is used, without
    playing it (Luis, 2026-12-09: Sinciro, Heredero de la Usurpación)."""
    return FUSION in abilities(card.skill_text)


class InvalidCardEffects(Exception):
    """card_effects.json is badly written: the message says where."""


@dataclass(frozen=True)
class Search:
    """What an effect takes from my deck into my hand: a card by name, or any card that
    fits a cost and a type (then which one is not known)."""

    name: str | None = None
    cost: int | None = None
    type: str | None = None


@dataclass(frozen=True)
class Effect:
    draws: int = 0
    searches: tuple[Search, ...] = ()
    generates: tuple[int, ...] = ()
    """Generated cards put into my hand, by card_id."""
    banishes_duplicates: bool = False
    """It leaves one copy of each card in my deck (Losa de las Tribulaciones)."""
    conditional: bool = False
    """It only happens on a condition (Potenciar, Cristalizar, a target, Última Voluntad…):
    it counts only once the effect log shows it."""
    note: str = ""


@dataclass(frozen=True)
class CardEffects:
    base_card_id: int
    name: str
    """The card's name, to check the id against the catalog."""
    effects: tuple[Effect, ...]


def load_card_effects(path: Path | str = CARD_EFFECTS_FILE) -> dict[int, CardEffects]:
    """The cards with data, by base_card_id. A missing file means no card has data."""
    path = Path(path)
    if not path.is_file():
        return {}
    content = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(content, dict):
        raise InvalidCardEffects("el archivo debe ser un objeto con una entrada por base_card_id")
    return {card.base_card_id: card for card in (_card(key, value) for key, value in content.items())}


def problems(effects: Mapping[int, CardEffects], catalog: Mapping[int, Card]) -> list[str]:
    """What does not match the catalog (`catalog` by card_id), one line each."""
    names = {card.name for card in catalog.values()}
    found: list[str] = []
    for base, entry in sorted(effects.items()):
        card = catalog.get(base)
        if card is None:
            found.append(f"{base} ({entry.name}): no está en el catálogo")
            continue
        if card.name != entry.name:
            found.append(f"{base}: el catálogo la llama {card.name}, no {entry.name}")
        for effect in entry.effects:
            found += [f"{base} ({entry.name}): genera {card_id}, que no está en el catálogo" for card_id in effect.generates if card_id not in catalog]
            found += [
                f"{base} ({entry.name}): busca {search.name}, que no está en el catálogo"
                for search in effect.searches
                if search.name is not None and search.name not in names
            ]
    return found


def _card(key: str, value: Any) -> CardEffects:
    if not key.isdigit():
        raise InvalidCardEffects(f"{key}: la clave debe ser el base_card_id")
    if not isinstance(value, dict) or not isinstance(value.get("name"), str):
        raise InvalidCardEffects(f"{key}: falta name")
    where = f"{key} ({value['name']})"
    _known(where, value, {"name", "effects"})
    effects = value.get("effects", [])
    if not isinstance(effects, list):
        raise InvalidCardEffects(f"{where}: effects debe ser una lista")
    return CardEffects(base_card_id=int(key), name=value["name"], effects=tuple(_effect(where, effect) for effect in effects))


def _effect(where: str, value: Any) -> Effect:
    if not isinstance(value, dict):
        raise InvalidCardEffects(f"{where}: cada efecto debe ser un objeto")
    _known(where, value, {"draws", "searches", "generates", "banishes_duplicates", "conditional", "note"})
    draws = value.get("draws", 0)
    if not isinstance(draws, int) or isinstance(draws, bool) or draws < 0:
        raise InvalidCardEffects(f"{where}: draws debe ser un entero de 0 o más")
    generates = value.get("generates", [])
    if not isinstance(generates, list) or not all(isinstance(card_id, int) for card_id in generates):
        raise InvalidCardEffects(f"{where}: generates debe ser una lista de card_id")
    conditional = value.get("conditional", False)
    banishes = value.get("banishes_duplicates", False)
    if not isinstance(conditional, bool) or not isinstance(banishes, bool):
        raise InvalidCardEffects(f"{where}: conditional y banishes_duplicates deben ser true o false")
    searches = value.get("searches", [])
    if not isinstance(searches, list):
        raise InvalidCardEffects(f"{where}: searches debe ser una lista")
    return Effect(
        draws=draws,
        searches=tuple(_search(where, search) for search in searches),
        generates=tuple(generates),
        banishes_duplicates=banishes,
        conditional=conditional,
        note=str(value.get("note", "")),
    )


def _search(where: str, value: Any) -> Search:
    if not isinstance(value, dict):
        raise InvalidCardEffects(f"{where}: cada búsqueda debe ser un objeto")
    _known(where, value, {"name", "cost", "type"})
    if not value:
        raise InvalidCardEffects(f"{where}: una búsqueda necesita name, cost o type")
    if "type" in value and value["type"] not in SEARCH_TYPES:
        raise InvalidCardEffects(f"{where}: type debe ser {', '.join(SEARCH_TYPES)}")
    return Search(name=value.get("name"), cost=value.get("cost"), type=value.get("type"))


def _known(where: str, value: dict, fields: set[str]) -> None:
    for field in value:
        if field not in fields:
            raise InvalidCardEffects(f"{where}: campo desconocido {field}")
