"""Seam 1: the mulligan being chosen, as live reports it, with the statistics of each
card dealt for going first and second (ticket 10 of phase 2)."""

import pytest

from ranktracker.live_mulligan import LIVE_MULLIGAN_SECONDS, LiveMulligan, habit, leaning, warning
from tests.fakes.latam import SWORDCRAFT_LINK
from tests.matches import start_match
from tests.test_mulligan_stats_api import ALBERT, AMALIA, COCHERA, LANCERA, PHILDAU, ZIRCONIA, counts, mulligan_match

MAY = 10012110  # Forestcraft: not in the list


@pytest.fixture
def client(make_client):
    client = make_client()
    client.post("/api/catalog/sync")
    return client


def deal(client, deck_list_id, cards):
    return client.put("/api/live/mulligan", json={"deck_list_id": deck_list_id, "cards": cards})


def live_mulligan(client):
    response = client.get("/api/live/mulligan")
    assert response.status_code == 200, response.json()
    return response.json()


def test_there_is_no_mulligan_until_live_reports_one(client):
    assert live_mulligan(client) is None


def test_each_card_dealt_comes_with_its_statistics_going_first_and_second(client, deck_list_id):
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand, turn_order="first")
    mulligan_match(client, deck_list_id, "loss", hand, turn_order="second")
    mulligan_match(client, deck_list_id, "loss", hand, turn_order="second")

    assert deal(client, deck_list_id, [PHILDAU, ZIRCONIA, AMALIA, PHILDAU]).status_code == 200
    shown = live_mulligan(client)

    assert shown["deck_list_id"] == deck_list_id
    assert shown["deck_name"] == "Swordcraft Imperial"
    assert [card["card_id"] for card in shown["cards"]] == [PHILDAU, ZIRCONIA, AMALIA, PHILDAU]
    phildau = shown["cards"][0]
    assert phildau["name"] == "Phildau, Guardia Leonino"
    assert counts(phildau["first"]["in_hand"]) == (1, 1)
    assert counts(phildau["second"]["in_hand"]) == (2, 0)
    zirconia = shown["cards"][1]  # never in a hand yet
    assert (zirconia["first"], zirconia["second"]) == (None, None)


def test_the_mulligan_is_over_once_the_match_starts(client, deck_list_id):
    deal(client, deck_list_id, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])

    start_match(client, deck_list_id)

    assert live_mulligan(client) is None


@pytest.mark.parametrize(
    ("cards", "code"),
    [
        ([PHILDAU, ZIRCONIA, AMALIA], "inconsistent_mulligan"),
        ([PHILDAU, ZIRCONIA, AMALIA, MAY], "card_not_in_deck_list"),
    ],
    ids=["three-cards", "card-of-another-class"],
)
def test_a_hand_that_cannot_be_the_opening_hand_is_rejected(client, deck_list_id, cards, code):
    response = deal(client, deck_list_id, cards)

    assert response.status_code == 422
    assert response.json()["code"] == code
    assert live_mulligan(client) is None


def test_a_mulligan_nobody_finished_expires():
    now = [100.0]
    live = LiveMulligan(clock=lambda: now[0])
    live.set(1, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])

    now[0] += LIVE_MULLIGAN_SECONDS - 1
    assert live.current() == (1, [PHILDAU, ZIRCONIA, AMALIA, COCHERA])
    now[0] += 2
    assert live.current() is None


def test_keep_or_return_is_suggested_only_on_a_notable_difference(client, deck_list_id):
    rest = [(COCHERA, True), (LANCERA, True), (ZIRCONIA, True)]
    for result in ["win"] * 14 + ["loss"] * 6:
        mulligan_match(client, deck_list_id, result, [(PHILDAU, True), *rest])
    for result in ["win"] * 6 + ["loss"] * 14:
        mulligan_match(client, deck_list_id, result, [(AMALIA, True), *rest])
    mulligan_match(client, deck_list_id, "loss", [(ALBERT, True), *rest])

    deal(client, deck_list_id, [PHILDAU, AMALIA, COCHERA, ALBERT])
    first = [card["first"]["suggestion"] for card in live_mulligan(client)["cards"]]

    # Phildau 70 % and Amalia 30 % over 20 matches, against 49 % for the deck; Cochera is
    # in every hand; Albert was in one.
    assert first == ["keep", "return", "no_difference", "few_data"]


def test_the_cards_count_every_deck_of_mine_that_carries_them(client, deck_list_id):
    """A new version of a deck starts with no matches: the card's history with the
    earlier versions still says how hands with it went."""
    hand = [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)]
    mulligan_match(client, deck_list_id, "win", hand, turn_order="first")
    second_version = client.post("/api/decks", json={"name": "Imperial(2)", "link": SWORDCRAFT_LINK})
    assert second_version.status_code in (200, 201), second_version.json()

    deal(client, second_version.json()["current_list"]["id"], [PHILDAU, ZIRCONIA, AMALIA, COCHERA])
    shown = live_mulligan(client)

    assert shown["deck_name"] == "Imperial(2)"
    assert counts(shown["cards"][0]["first"]["in_hand"]) == (1, 1)


def test_with_few_matches_the_suggestion_only_leans(client, deck_list_id):
    for _ in range(5):
        mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (COCHERA, True), (LANCERA, True), (ZIRCONIA, True)])
    for _ in range(4):
        mulligan_match(client, deck_list_id, "loss", [(AMALIA, True), (COCHERA, True), (LANCERA, True), (ZIRCONIA, True)])
    mulligan_match(client, deck_list_id, "loss", [(AMALIA, True), (ALBERT, True), (LANCERA, True), (ZIRCONIA, True)])

    deal(client, deck_list_id, [PHILDAU, AMALIA, COCHERA, ALBERT])
    first = [card["first"]["suggestion"] for card in live_mulligan(client)["cards"]]

    # Against 50 % for the deck: Phildau 5 of 5, adjusted 67 %; Amalia 0 of 5, adjusted
    # 33 %; Cochera 5 of 9, adjusted 53 %; Albert 0 of 1, adjusted 45 %.
    assert first == ["lean_keep", "lean_return", "few_data", "few_data"]


def test_each_side_says_what_i_usually_do_with_the_card(client, deck_list_id):
    """Ticket 29: Phildau kept 4 of 4, Amalia returned every time, Cochera kept 2 of 4,
    Albert dealt once. With every match won, no card leans, so the warnings only say
    what I never tried."""
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, False), (COCHERA, True), (LANCERA, True)], [ZIRCONIA])
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, False), (COCHERA, True), (LANCERA, True)], [ZIRCONIA])
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, False), (COCHERA, False), (LANCERA, True)], [ZIRCONIA, LANCERA])
    mulligan_match(client, deck_list_id, "win", [(PHILDAU, True), (AMALIA, False), (COCHERA, False), (ALBERT, True)], [ZIRCONIA, LANCERA])

    deal(client, deck_list_id, [PHILDAU, AMALIA, COCHERA, ALBERT])
    first = [(card["first"]["habit"], card["first"]["warning"]) for card in live_mulligan(client)["cards"]]

    assert first == [("keeps", "never_tried"), ("returns", "never_tried"), ("mixed", None), ("few", None)]


def test_a_suggestion_against_my_habit_is_warned(client, deck_list_id):
    """Amalia is always returned, yet the hands she reached as a replacement were all won."""
    for _ in range(5):
        mulligan_match(client, deck_list_id, "loss", [(AMALIA, False), (LANCERA, True), (ZIRCONIA, True), (PHILDAU, True)], [COCHERA])
    for _ in range(5):
        mulligan_match(client, deck_list_id, "win", [(COCHERA, False), (LANCERA, True), (ZIRCONIA, True), (PHILDAU, True)], [AMALIA])

    deal(client, deck_list_id, [AMALIA, LANCERA, ZIRCONIA, PHILDAU])
    amalia = live_mulligan(client)["cards"][0]["first"]

    assert (amalia["suggestion"], amalia["habit"], amalia["warning"]) == ("lean_keep", "returns", "against_habit")


@pytest.mark.parametrize(
    ("dealt", "kept", "expected"),
    [(0, 0, "few"), (2, 2, "few"), (3, 3, "keeps"), (5, 4, "keeps"), (5, 1, "returns"), (3, 0, "returns"), (5, 3, "mixed")],
)
def test_the_habit_needs_three_hands_and_a_clear_rate(dealt, kept, expected):
    assert habit(dealt, kept) == expected


@pytest.mark.parametrize(
    ("usual", "suggested", "kept", "dealt", "expected"),
    [
        ("keeps", "return", 5, 5, "against_habit"),
        ("keeps", "lean_return", 4, 5, "against_habit"),
        ("returns", "keep", 0, 5, "against_habit"),
        ("keeps", "keep", 5, 5, "never_tried"),
        ("keeps", "few_data", 4, 5, None),
        ("returns", "no_difference", 1, 5, None),
        ("mixed", "return", 3, 5, None),
        ("few", "keep", 2, 2, None),
    ],
)
def test_the_warning_prefers_a_suggestion_against_the_habit(usual, suggested, kept, dealt, expected):
    assert warning(usual, suggested, kept, dealt) == expected


@pytest.mark.parametrize(
    ("n", "adjusted", "deck", "expected"),
    [
        (1, 0.70, 0.77, "few_data"),  # one loss with a deck at 77 %: -7 points, not a leaning (ticket 31)
        (2, 0.75, 0.70, "few_data"),  # won 2 of 2 with a deck at 70 %: +5 points, not a leaning
        (3, 0.66, 0.77, "lean_below"),  # lost 2 of 3: a leaning
        (3, 0.83, 0.77, "lean_above"),
        (3, 0.75, 0.77, "few_data"),  # under 5 points
    ],
)
def test_a_leaning_needs_three_matches(n, adjusted, deck, expected):
    assert leaning(n, adjusted, deck, notable=False, vs_deck="below" if adjusted < deck else "above") == expected
