"""Tags: free text labels the player puts on decks and on the opponent of a match."""

import re


class BlankTag(Exception):
    """A tag needs some text."""


def normalize_tag(text: str) -> str:
    """Trimmed, with inner whitespace collapsed to single spaces."""
    tag = re.sub(r"\s+", " ", text).strip()
    if not tag:
        raise BlankTag()
    return tag


def tag_key(tag: str) -> str:
    """Tags are compared ignoring case: "Aggro" and "aggro" are the same tag."""
    return normalize_tag(tag).casefold()
