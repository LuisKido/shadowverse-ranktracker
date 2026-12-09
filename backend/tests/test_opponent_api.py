from datetime import UTC, datetime

import pytest

from tests.matches import start_match

DRAGONCRAFT = 4
OTOHIME_FAN = 10143210  # Abanico de Otohime: Dragoncraft
FIRE_WHELP = 90041110  # Cría de Dragón de Fuego: Dragoncraft generated card
BRAWLER = 10001110  # Peleador Indomable: neutral
GOBLIN = 90001110  # neutral generated card
MAY = 10012110  # May, Elfa Viajera: Forestcraft
FAIRY = 90011110  # Hada: Forestcraft generated card


def play(client, match, card_id):
    return client.post(f"/api/matches/{match['id']}/events", json={"card_id": card_id})


@pytest.fixture
def opponents_turn(client, deck_list_id):
    """A match where the opponent goes first, so the current turn is theirs."""
    return start_match(client, deck_list_id, turn_order="second")


def test_the_opponent_s_card_plays_are_recorded_in_their_turn_with_the_exact_time(client, opponents_turn):
    before = datetime.now(UTC)

    response = play(client, opponents_turn, OTOHIME_FAN)

    assert response.status_code == 201
    [event] = response.json()["match"]["events"]
    assert (event["player"], event["turn_number"], event["card_id"]) == ("opponent", 1, OTOHIME_FAN)
    assert before <= datetime.fromisoformat(event["recorded_at"]) <= datetime.now(UTC)


@pytest.mark.parametrize(
    "card_id",
    [OTOHIME_FAN, FIRE_WHELP, BRAWLER, GOBLIN, FAIRY],
    ids=["their-class", "their-generated", "neutral", "neutral-generated", "other-class-generated"],
)
def test_cards_from_the_opponent_s_pool_need_no_warning(client, opponents_turn, card_id):
    client.patch(f"/api/matches/{opponents_turn['id']}", json={"opponent_class_id": DRAGONCRAFT})
    for _ in range(2):  # their turn 2: 2 PP, enough for any of these cards
        client.post(f"/api/matches/{opponents_turn['id']}/turns/next")

    response = play(client, opponents_turn, card_id)

    assert response.json()["warnings"] == []


def test_a_card_outside_the_opponent_s_class_is_recorded_with_a_warning(client, opponents_turn):
    client.patch(f"/api/matches/{opponents_turn['id']}", json={"opponent_class_id": DRAGONCRAFT})

    response = play(client, opponents_turn, MAY)

    assert response.status_code == 201
    assert [warning["code"] for warning in response.json()["warnings"]] == ["card_not_in_opponent_pool"]


def test_without_the_opponent_class_any_card_is_accepted_silently(client, opponents_turn):
    response = play(client, opponents_turn, MAY)

    assert response.json()["warnings"] == []


def add_tag(client, match, tag):
    return client.post(f"/api/matches/{match['id']}/opponent-tags", json={"tag": tag})


def test_opponent_tags_are_trimmed_and_inner_spaces_collapsed(client, opponents_turn):
    response = add_tag(client, opponents_turn, "  Dragon   rampa ")

    assert response.status_code == 200
    assert response.json()["opponent_tags"] == ["Dragon rampa"]


def test_the_same_tag_in_other_case_is_not_added_twice(client, opponents_turn):
    add_tag(client, opponents_turn, "Dragon rampa")

    response = add_tag(client, opponents_turn, "dragon RAMPA")

    assert response.json()["opponent_tags"] == ["Dragon rampa"]


def test_a_blank_tag_is_rejected(client, opponents_turn):
    response = add_tag(client, opponents_turn, "   ")

    assert response.status_code == 422


def test_an_opponent_tag_can_be_removed_whatever_its_case(client, opponents_turn):
    add_tag(client, opponents_turn, "Dragon rampa")
    add_tag(client, opponents_turn, "Aggro")

    response = client.delete(f"/api/matches/{opponents_turn['id']}/opponent-tags", params={"tag": "dragon rampa"})

    assert response.status_code == 200
    assert response.json()["opponent_tags"] == ["Aggro"]


def test_tags_used_before_are_suggested_once_each(client, deck_list_id):
    first = start_match(client, deck_list_id)
    add_tag(client, first, "Dragon rampa")
    add_tag(client, first, "Aggro")
    client.post(f"/api/matches/{first['id']}/close", json={"result": "win", "opponent_class_id": DRAGONCRAFT})
    second = start_match(client, deck_list_id)
    add_tag(client, second, "dragon rampa")

    response = client.get("/api/opponent-tags")

    assert response.json() == ["Aggro", "Dragon rampa"]
