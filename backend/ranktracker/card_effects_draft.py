"""A draft of card_effects.json for the cards of my decks, read from their effect text.

The text is free, so this is only a starting point to review by hand (ticket 15 of phase
2): it finds "Roba N cartas", "Roba N combatientes" (a search in the deck) and "Agrega X a
tu mano", and marks as conditional whatever does not happen just by playing the card.
What it does not understand but touches the deck is marked REVISAR.

    python -m ranktracker.card_effects_draft

adds the cards of every deck list missing from card_effects.json, keeping the ones there.
"""

import json
import os
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, select

from ranktracker.app import DEFAULT_DATABASE_URL
from ranktracker.card_effects import CARD_EFFECTS_FILE, load_card_effects, problems
from ranktracker.catalog import CardCatalog
from ranktracker.latam import Card
from ranktracker.tables import cards, deck_list_cards

SPELL = 4
ON_PLAY = "Aparición"
TARGETS = ("Selecciona", "Modo", "Vínculo")
"""Words that make an effect depend on a choice or a target."""
REPEAT_ON_PLAY = "Se repiten los efectos de la habilidad Aparición"

_LABEL = re.compile(r"^\s*(?:<(?:ev|sev)>)?<b><color=Keyword>([^<]+)</color>(?:\s*\((\d+)\))?</b>\s*:\s*")
_DRAWS = re.compile(r"\b[Rr]oba (\d+|una?) cartas?\b")
_SEARCHES = re.compile(r"\b[Rr]oba (\d+|una?) combatientes?\b")
_ADDS = re.compile(r"\b[Aa]grega (.+?) a tu mano")
_ARTICLE = re.compile(r"^(?:un|una|unos|unas|\d+)\s+")


def draft(card: Card, catalog: Mapping[int, Card]) -> dict[str, Any]:
    """The card's entry for card_effects.json; `catalog` by card_id, to name generated cards."""
    effects: list[dict[str, Any]] = []
    on_play: list[dict[str, Any]] = []
    for section in card.skill_text.split("<hr>"):
        match = _LABEL.match(section)
        label = match.group(1) if match else None
        if label == "Fusión":
            continue  # its filter; has_fusion reads it from the text
        text = _plain(section[match.end() :] if match else section)
        if not text:
            continue
        if match:
            title = f"{label} ({match.group(2)})" if match.group(2) else label
        else:
            title = "Al jugarla" if card.type == SPELL else "Habilidad"
        note = f"{title}: {text}"
        plays = label == ON_PLAY or (label is None and card.type == SPELL)
        if REPEAT_ON_PLAY in text:
            effects += [{key: value for key, value in effect.items() if key != "note"} | {"conditional": True, "note": note} for effect in on_play]
            continue
        found = _section(text, card, catalog, conditional=not plays or any(word in text for word in TARGETS))
        if not found and "mazo" in text:
            found = [{"note": f"REVISAR: {note}"}]
        else:
            found = [
                {key: value for key, value in effect.items() if key != "unresolved"}
                | {"note": f"REVISAR: no encontré {', '.join(effect['unresolved'])}. {note}" if "unresolved" in effect else note}
                for effect in found
            ]
        effects += found
        if label == ON_PLAY:
            on_play += found
    return {"name": card.name, "effects": effects}


def _section(text: str, card: Card, catalog: Mapping[int, Card], conditional: bool) -> list[dict[str, Any]]:
    grouped: dict[tuple[bool, int], dict[str, Any]] = {}
    mode = 0  # the modes of "Selecciona un Modo" are alternatives: one effect each
    for sentence in re.split(r"(?<=\.)\s+", text):
        if re.fullmatch(r"\d+\.", sentence):
            mode = int(sentence[:-1])
            continue
        found: dict[str, Any] = {}
        draws = sum(_count(count) for count in _DRAWS.findall(sentence))
        searches = sum(_count(count) for count in _SEARCHES.findall(sentence))
        named = [_generated(name, card, catalog) for names in _ADDS.findall(sentence) for name in _names(names)]
        generates = [card_id for card_id in named if isinstance(card_id, int)]
        if any(isinstance(name, str) for name in named):
            found["unresolved"] = [name for name in named if isinstance(name, str)]
        if draws:
            found["draws"] = draws
        if searches:
            found["searches"] = [{"type": "follower"}] * searches
        if generates:
            found["generates"] = generates
        if not found:
            continue
        is_conditional = conditional or sentence.startswith("Si ")
        effect = grouped.setdefault((is_conditional, mode), {})
        for key, value in found.items():
            effect[key] = effect.get(key, 0 if key == "draws" else []) + value  # unresolved names too
    return [effect | ({"conditional": True} if is_conditional else {}) for (is_conditional, _), effect in grouped.items()]


def _names(text: str) -> list[str]:
    return [_ARTICLE.sub("", part) for part in re.split(r"\s+y\s+", text)]


def _generated(name: str, card: Card, catalog: Mapping[int, Card]) -> int | str:
    """The card_id of the generated card `name`: among the card's related cards first,
    then the generated cards of the catalog. Not found: the name, to mark it REVISAR."""
    related = [catalog[card_id] for card_id in card.related_card_ids if card_id in catalog]
    tokens = [entry for entry in catalog.values() if entry.is_token]
    for entry in related + tokens:
        if entry.name == name:
            return entry.card_id
    return name


def _count(word: str) -> int:
    return int(word) if word.isdigit() else 1


def _plain(text: str) -> str:
    return " ".join(re.sub(r"<[^>]+>", "", text).replace("\xa0", " ").split())


def main() -> None:
    engine = create_engine(os.environ.get("RANKTRACKER_DATABASE_URL", DEFAULT_DATABASE_URL))
    catalog = CardCatalog(engine)
    with engine.connect() as connection:
        in_lists = connection.scalars(
            select(cards.c.base_card_id).distinct().select_from(deck_list_cards.join(cards)).where(cards.c.is_token.is_(False))
        ).all()
    everything = {card.card_id: card for card in catalog.search()}
    path = Path(CARD_EFFECTS_FILE)
    content: dict[str, Any] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    added = [base for base in in_lists if str(base) not in content and base in everything]
    for base in added:
        content[str(base)] = draft(everything[base], everything)
    ordered = {key: content[key] for key in sorted(content, key=int)}
    path.write_text(json.dumps(ordered, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(added)} Cartas agregadas a {path.name}; {len(ordered)} en total.")
    for line in problems(load_card_effects(path), everything):
        print("  ", line)


if __name__ == "__main__":
    main()
