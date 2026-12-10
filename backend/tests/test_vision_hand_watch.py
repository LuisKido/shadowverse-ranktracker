"""Seam: the frames of a match -> my hand handed to the app once it holds still and
changed (ticket 14 of phase 2)."""

from ranktracker.vision.hand import Hand, HandCard
from ranktracker.vision.hand_watch import READ_EVERY, REPUBLISH_SECONDS, HandWatcher
from ranktracker.vision.screen import ScreenState as S

ODIN, DEVOTO = 10204110, 10371110
NAMES = {ODIN: "Odin, Destino Crepuscular", DEVOTO: "Devoto de la Destrucción"}


def card(cost, card_id, doubtful=False, x=1160):
    return HandCard(x=x, diameter=33, cost=cost, card_id=card_id, doubtful=doubtful)


TWO = Hand(count=2, cards=[card(7, ODIN), card(4, DEVOTO, x=1283)])
THREE = Hand(count=3, cards=[card(7, ODIN), card(4, DEVOTO, x=1283), card(4, None, x=1406)])


def watching(hands):
    """A watcher whose frames are the hands read from them; and what it published."""
    published, lines = [], []
    watcher = HandWatcher(lambda frame: frame, published.append, lines.append, NAMES.get)
    return watcher, published, lines


def test_a_hand_read_twice_in_a_row_the_same_is_handed_on():
    watcher, published, lines = watching([])

    watcher.observe(0.0, TWO, S.MY_TURN)
    assert published == []
    watcher.observe(READ_EVERY, TWO, S.MY_TURN)

    assert published == [
        {
            "count": 2,
            "my_turn": True,
            "cards": [{"card_id": ODIN, "cost": 7, "doubtful": False}, {"card_id": DEVOTO, "cost": 4, "doubtful": False}],
        }
    ]
    assert lines == ["[mano 00:00] 7 Odin, Destino Crepuscular · 4 Devoto de la Destrucción"]


def test_a_hand_that_changes_from_one_reading_to_the_next_waits_until_it_holds():
    watcher, published, _ = watching([])

    for index, hand in enumerate([TWO, THREE, TWO, THREE, THREE]):
        watcher.observe(index * READ_EVERY, hand, S.OPPONENT_TURN)

    assert [each["count"] for each in published] == [3]
    assert published[0]["my_turn"] is False
    assert published[0]["cards"][2] == {"card_id": None, "cost": 4, "doubtful": False}


def test_an_unchanged_hand_is_handed_on_again_only_now_and_then():
    watcher, published, lines = watching([])

    second = 0.0
    while second <= REPUBLISH_SECONDS + 2 * READ_EVERY:
        watcher.observe(second, TWO, S.MY_TURN)
        second += READ_EVERY

    assert len(published) == 2
    assert len(lines) == 1


def test_the_hand_is_read_only_in_a_turn_and_not_on_every_frame():
    reads = []
    watcher = HandWatcher(lambda frame: reads.append(frame) or TWO, lambda hand: None, lambda line: None, NAMES.get)

    watcher.observe(0.0, "mulligan", S.MULLIGAN)
    watcher.observe(1.0, "a", S.MY_TURN)
    watcher.observe(1.0 + READ_EVERY / 2, "b", S.MY_TURN)
    watcher.observe(1.0 + READ_EVERY, "c", S.MY_TURN)

    assert reads == ["a", "c"]


def test_a_reading_with_more_cards_than_the_counter_says_is_not_trusted():
    watcher, published, _ = watching([])
    flying = Hand(count=1, cards=[card(7, ODIN), card(4, DEVOTO, x=1283)])

    watcher.observe(0.0, flying, S.MY_TURN)
    watcher.observe(READ_EVERY, flying, S.MY_TURN)

    assert published == []
