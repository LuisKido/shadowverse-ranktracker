import pytest

from ranktracker.latam import InvalidDeckLink, extract_deck_hash
from tests.fakes.latam import SWORDCRAFT_HASH, SWORDCRAFT_LINK


def test_extracts_the_hash_from_a_deck_portal_link():
    assert extract_deck_hash(SWORDCRAFT_LINK) == SWORDCRAFT_HASH


def test_ignores_whitespace_pasted_around_the_link():
    assert extract_deck_hash(f"  {SWORDCRAFT_LINK}\n") == SWORDCRAFT_HASH


@pytest.mark.parametrize(
    "link",
    [
        "",
        "hola",
        "https://latam.shadowverse-wb.com/es-419/deck/detail/?lang=es",
        "https://latam.shadowverse-wb.com/es-419/deck/detail/?hash=&lang=es",
        f"https://example.com/deck/?hash={SWORDCRAFT_HASH}",
    ],
    ids=["empty", "not-a-url", "no-hash", "blank-hash", "other-site"],
)
def test_rejects_links_that_are_not_deck_portal_links(link):
    with pytest.raises(InvalidDeckLink):
        extract_deck_hash(link)
