"""Identify a card from text read on screen.

Card names are a closed list (the local catalog), so an imperfect OCR line is enough:
it is compared to every name and accepted only above a similarity threshold."""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from rapidfuzz import fuzz, process

from ranktracker.catalog import normalize_for_search

MIN_SCORE = 85.0
MIN_LENGTH = 4
AMBIGUITY_MARGIN = 6.0
"""A line whose two best cards score within this of each other is ambiguous (a name cut
short, e.g. "Congregante de la Dest"): it matches nothing unless it is exact."""
LOOKALIKES = str.maketrans({"α": "a", "β": "b", "ß": "b", "γ": "y", "Ω": "o", "ω": "o"})
"""Greek letters that tell tokens apart (Artefacto Ominoso α/β/γ), as OCR reads them."""


@dataclass(frozen=True)
class MatchedCard:
    card_id: int
    name: str
    score: float


def _normalize(text: str) -> str:
    """Accents, case and punctuation are what OCR gets wrong most often."""
    return " ".join(re.sub(r"[^\w\s]", " ", normalize_for_search(text.translate(LOOKALIKES))).split())


class CardNameMatcher:
    def __init__(self, names_by_id: Mapping[int, str]) -> None:
        self._names = dict(names_by_id)
        self._choices = {card_id: _normalize(name) for card_id, name in self._names.items()}

    def match(self, line: str) -> MatchedCard | None:
        query = _normalize(line)
        if len(query.replace(" ", "")) < MIN_LENGTH:
            return None
        found = process.extract(
            query, self._choices, scorer=fuzz.ratio, score_cutoff=MIN_SCORE - AMBIGUITY_MARGIN, limit=2
        )
        if not found or found[0][1] < MIN_SCORE:
            return None
        (_, score, card_id), *rest = found
        if score < 100 and rest and rest[0][1] >= score - AMBIGUITY_MARGIN:
            return None
        if score < 100 and self._begins_another(query, card_id):
            return None
        return MatchedCard(card_id=card_id, name=self._names[card_id], score=score)

    def _begins_another(self, query: str, card_id: int) -> bool:
        """Whether an inexact read is the start of another card's name: a name cut
        short ("Devota de la" of Devota de la Usurpación, close to Devota del Lazo)."""
        return any(
            choice.startswith(query) for other_id, choice in self._choices.items() if other_id != card_id
        )

    def best(self, lines: Iterable[str]) -> MatchedCard | None:
        matches = [match for line in lines if (match := self.match(line)) is not None]
        return max(matches, key=lambda match: match.score, default=None)
