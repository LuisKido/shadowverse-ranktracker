import pytest

from tests.matches import start_match

# Cards in the Swordcraft list.
PHILDAU = 10103110
AMALIA = 10123140
COCHERA = 10022110
LANCERA = 10122130
ALBERT = 10124110
ZIRCONIA = 10123130
MAY = 10012110  # Forestcraft: not in the list


def put_mulligan(client, match, opening_hand, replacements):
    body = {
        "opening_hand": [{"card_id": card_id, "kept": kept} for card_id, kept in opening_hand],
        "replacements": replacements,
    }
    return client.put(f"/api/matches/{match['id']}/mulligan", json=body)


def test_a_new_match_has_no_mulligan(client, deck_list_id):
    assert start_match(client, deck_list_id)["mulligan"] is None


def test_the_mulligan_records_kept_and_returned_cards_and_their_replacements(client, deck_list_id):
    match = start_match(client, deck_list_id)

    response = put_mulligan(
        client,
        match,
        [(PHILDAU, True), (AMALIA, False), (COCHERA, True), (AMALIA, False)],
        [LANCERA, ALBERT],
    )

    assert response.status_code == 200
    mulligan = response.json()["mulligan"]
    assert [(card["card_id"], card["kept"]) for card in mulligan["opening_hand"]] == [
        (PHILDAU, True),
        (AMALIA, False),
        (COCHERA, True),
        (AMALIA, False),
    ]
    assert mulligan["opening_hand"][0]["card_name"] == "Phildau, Guardia Leonino"
    assert [card["card_id"] for card in mulligan["replacements"]] == [LANCERA, ALBERT]
    assert client.get("/api/matches/current").json()["mulligan"] == mulligan


def test_recording_the_mulligan_again_replaces_it(client, deck_list_id):
    match = start_match(client, deck_list_id)
    put_mulligan(client, match, [(PHILDAU, False), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [ZIRCONIA])

    response = put_mulligan(client, match, [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [])

    assert all(card["kept"] for card in response.json()["mulligan"]["opening_hand"])
    assert response.json()["mulligan"]["replacements"] == []


@pytest.mark.parametrize(
    ("opening_hand", "replacements"),
    [
        ([(PHILDAU, True), (AMALIA, True), (COCHERA, True)], []),
        ([(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True), (ZIRCONIA, True)], []),
        ([(PHILDAU, False), (AMALIA, False), (COCHERA, True), (LANCERA, True)], [ZIRCONIA]),
        ([(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [ZIRCONIA]),
    ],
    ids=["three-cards", "five-cards", "fewer-replacements", "replacement-without-returned-card"],
)
def test_an_inconsistent_mulligan_is_rejected(client, deck_list_id, opening_hand, replacements):
    match = start_match(client, deck_list_id)

    response = put_mulligan(client, match, opening_hand, replacements)

    assert response.status_code == 422
    assert response.json()["code"] == "inconsistent_mulligan"
    assert client.get("/api/matches/current").json()["mulligan"] is None


@pytest.mark.parametrize(
    ("opening_hand", "replacements"),
    [
        ([(MAY, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)], []),
        ([(PHILDAU, False), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [MAY]),
    ],
    ids=["in-opening-hand", "as-replacement"],
)
def test_mulligan_cards_must_be_in_my_list(client, deck_list_id, opening_hand, replacements):
    match = start_match(client, deck_list_id)

    response = put_mulligan(client, match, opening_hand, replacements)

    assert response.status_code == 422
    assert response.json()["code"] == "card_not_in_deck_list"


def test_the_mulligan_of_a_closed_match_can_be_corrected(client, deck_list_id):
    """The detector may have missed it, or recorded it with the wrong deck."""
    match = start_match(client, deck_list_id)
    client.post(f"/api/matches/{match['id']}/close", json={"result": "win", "opponent_class_id": 4})

    response = put_mulligan(client, match, [(PHILDAU, True), (AMALIA, True), (COCHERA, True), (LANCERA, True)], [])

    assert response.status_code == 200
    assert len(response.json()["mulligan"]["opening_hand"]) == 4
