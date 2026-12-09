"""Seam: frames fed one by one (from a video or a live capture) -> matches, turns,
card plays, and the events a live session reports as they happen.

The frame classifier and the card reader are faked: each "frame" is a label."""

from ranktracker.vision.card_reader import CardSighting
from ranktracker.vision.cards import MatchedCard
from ranktracker.vision.detector import MatchDetector, new_events
from ranktracker.vision.screen import ScreenState

S = ScreenState
APOLLO = MatchedCard(card_id=10102110, name="Apolo, Emisario del Cielo", score=100.0)
PREMONITION = MatchedCard(card_id=10031310, name="Premonición", score=100.0)


class FakeClassifier:
    def classify(self, frame):
        return frame[0]


class FakeCardReader:
    def __init__(self) -> None:
        self.frames_read = []
        self.panels_read = []

    def see(self, frame):
        """A frame's second element: the card played, or a CardSighting."""
        self.frames_read.append(frame)
        return frame[1] if isinstance(frame[1], CardSighting) else CardSighting(play=frame[1])

    def read_target_panel(self, frame):
        self.panels_read.append(frame)
        return frame[1]


class FakeMulliganReader:
    """A frame's third element, if any, is what the mulligan rows show: (keep, change)."""

    def __init__(self) -> None:
        self.frames_read = []

    def read(self, frame):
        self.frames_read.append(frame)
        return frame[2] if len(frame) > 2 else ((None,) * 4, (None,) * 4)


def feed(detector: MatchDetector, frames, start: float = 0.0, step: float = 1.0) -> None:
    for i, frame in enumerate(frames):
        detector.feed(start + i * step, frame)


def detector(reader=None, idle_gap: float = 45.0) -> MatchDetector:
    return MatchDetector(FakeClassifier(), reader or FakeCardReader(), idle_gap=idle_gap)


def test_fed_frames_become_a_match_with_its_turns_and_plays():
    d = detector()
    feed(d, [
        (S.MULLIGAN, None),
        (S.MY_TURN, None), (S.MY_TURN, APOLLO), (S.MY_TURN, APOLLO),
        (S.OPPONENT_TURN, PREMONITION),
        (S.VICTORY, None),
    ])

    (match,) = d.matches()

    assert (match.turn_order, match.result) == ("first", "win")
    assert [(p.player, p.turn_number, p.name) for p in match.plays] == [
        ("me", 1, APOLLO.name),
        ("opponent", 1, PREMONITION.name),
    ]


def test_cards_are_read_only_while_the_turn_button_is_visible():
    """Menus, the mulligan and result screens show card names too."""
    reader = FakeCardReader()
    d = detector(reader)
    frames = [(S.MULLIGAN, APOLLO), (S.UNKNOWN, None), (S.MY_TURN, None), (S.MY_TURN_START, APOLLO), (S.VICTORY, APOLLO)]

    feed(d, frames)

    assert reader.frames_read == [(S.MY_TURN, None)]


def test_a_card_choosing_its_target_is_read_while_the_screen_is_dimmed():
    """While a Fanfare waits for its target (Odin) the screen dims and the turn button
    is not recognized; only the target panel is read then."""
    reader = FakeCardReader()
    d = detector(reader)
    odin = MatchedCard(card_id=10004110, name="Odin, Destino Crepuscular", score=100.0)

    feed(d, [(S.MULLIGAN, None), (S.MY_TURN, None), (S.UNKNOWN, odin), (S.UNKNOWN, odin), (S.MY_TURN, None)])

    (match,) = d.matches()
    assert [(p.player, p.turn_number, p.name) for p in match.plays] == [("me", 1, odin.name)]
    assert reader.panels_read == [(S.UNKNOWN, odin), (S.UNKNOWN, odin)]


MAJESTY = MatchedCard(card_id=1, name="Majestad de Coronacero", score=100.0)
AMALIA = MatchedCard(card_id=2, name="Amalia, Paladina Aceroluz", score=100.0)
PHILDAU = MatchedCard(card_id=3, name="Phildau, Guardia Leonino", score=100.0)
MAGA = MatchedCard(card_id=4, name="Maga Luminosa", score=100.0)
ZIRCONIA = MatchedCard(card_id=6, name="Zirconia, Guardia Coronacero", score=100.0)
NONE4 = (None, None, None, None)
MULLIGAN_FRAMES = [
    (S.MULLIGAN, None, ((MAJESTY, AMALIA, PHILDAU, MAGA), NONE4)),
    (S.MULLIGAN, None, ((MAJESTY, AMALIA, PHILDAU, None), (None, None, None, MAGA))),
    (S.UNKNOWN, None, ((MAJESTY, AMALIA, PHILDAU, None), NONE4)),
    (S.UNKNOWN, None, ((MAJESTY, AMALIA, PHILDAU, ZIRCONIA), NONE4)),
]


def test_the_mulligan_is_read_until_the_first_turn_and_belongs_to_the_match():
    mulligan_reader = FakeMulliganReader()
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=mulligan_reader)

    feed(d, MULLIGAN_FRAMES + [(S.MY_TURN, None, ((MAGA,) * 4, NONE4)), (S.UNKNOWN, None)])

    assert len(mulligan_reader.frames_read) == 4  # not during the turns
    (match,) = d.matches()
    assert [(entry.name, kept) for entry, kept in match.mulligan.opening_hand] == [
        (MAJESTY.name, True), (AMALIA.name, True), (PHILDAU.name, True), (MAGA.name, False)
    ]
    assert [entry.name for entry in match.mulligan.replacements] == [ZIRCONIA.name]


def test_the_mulligan_is_known_only_once_the_first_turn_starts():
    """Until then a replacement may still be on its way."""
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader())

    feed(d, MULLIGAN_FRAMES)

    assert [match.mulligan for match in d.matches()] in ([], [None])


def test_a_match_says_why_its_mulligan_could_not_be_read():
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader())

    feed(d, MULLIGAN_FRAMES[:3] + [(S.MY_TURN, None, ((MAGA,) * 4, NONE4)), (S.UNKNOWN, None)])

    (match,) = d.matches()
    assert match.mulligan is None
    assert match.mulligan_problem == f"no alcancé a leer el Reemplazo de {MAGA.name} (Carta 4)"
    assert f"00:03 Mulligan sin leer: no alcancé a leer el Reemplazo de {MAGA.name} (Carta 4)" in new_events([match], set())


def test_the_cards_dealt_are_known_while_the_mulligan_is_being_chosen():
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader())
    assert d.dealt() is None

    feed(d, MULLIGAN_FRAMES[:2])
    assert [entry.name for entry in d.dealt()] == [MAJESTY.name, AMALIA.name, PHILDAU.name, MAGA.name]

    feed(d, MULLIGAN_FRAMES[2:] + [(S.MY_TURN, None)], start=2.0)
    assert d.dealt() is None


def test_the_cards_dealt_belong_to_the_mulligan_going_on_now():
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader())
    feed(d, MULLIGAN_FRAMES + [(S.MY_TURN, None), (S.DEFEAT, None)])
    other = (ZIRCONIA, PHILDAU, AMALIA, MAJESTY)

    feed(d, [(S.MULLIGAN, None, (other, NONE4))], start=10.0)

    assert [entry.name for entry in d.dealt()] == [entry.name for entry in other]


def test_new_events_reports_the_mulligan_before_the_first_turn():
    d = MatchDetector(FakeClassifier(), FakeCardReader(), mulligan_reader=FakeMulliganReader())
    feed(d, MULLIGAN_FRAMES + [(S.MY_TURN, None)])

    assert new_events(d.matches(), set()) == [
        "00:00 Partida nueva",
        f"00:03 Mulligan: conservas {MAJESTY.name}, {AMALIA.name}, {PHILDAU.name} · cambias {MAGA.name} por {ZIRCONIA.name}",
        "00:04 Yo T1 (vas Primero)",
    ]


def test_without_a_card_reader_only_turns_are_detected():
    d = MatchDetector(FakeClassifier(), None)
    feed(d, [(S.MULLIGAN, None), (S.MY_TURN, APOLLO), (S.VICTORY, None)])

    (match,) = d.matches()

    assert match.plays == []
    assert len(match.turns) == 1


def test_a_finished_match_is_handed_over_once_and_forgotten():
    d = detector()
    feed(d, [(S.MULLIGAN, None), (S.MY_TURN, APOLLO), (S.VICTORY, None)])
    feed(d, [(S.MULLIGAN, None), (S.OPPONENT_TURN, None)], start=100.0)

    (finished,) = d.pop_finished()

    assert finished.result == "win"
    assert d.pop_finished() == []
    (current,) = d.matches()
    assert (current.start, current.turn_order, current.result) == (100.0, "second", None)


def test_a_match_without_result_is_finished_once_idle_for_long():
    d = detector(idle_gap=45.0)
    feed(d, [(S.MULLIGAN, None), (S.MY_TURN, None)])
    assert d.pop_finished() == []

    d.feed(60.0, (S.UNKNOWN, None))

    (finished,) = d.pop_finished()
    assert finished.result is None


def test_new_events_reports_each_turn_play_and_result_once():
    d = detector()
    feed(d, [(S.MULLIGAN, None), (S.MY_TURN, None), (S.MY_TURN, APOLLO)])
    seen: set = set()

    first = new_events(d.matches(), seen)
    feed(d, [(S.MY_TURN, None), (S.OPPONENT_TURN, None), (S.VICTORY, None)], start=3.0)
    second = new_events(d.matches(), seen)

    assert first == ["00:00 Partida nueva", "00:01 Yo T1 (vas Primero)", f"00:02   {APOLLO.name}"]
    assert second == ["00:04 Rival T1", "00:05 Victoria"]
    assert new_events(d.matches(), seen) == []


NONIA = MatchedCard(card_id=90023110, name="Nonia, Sirvienta Sigilosa", score=100.0)


def test_a_card_added_to_my_hand_is_reported_apart_from_the_plays():
    d = detector()
    seen: set = set()
    feed(d, [
        (S.MULLIGAN, None),
        (S.MY_TURN, None), (S.MY_TURN, CardSighting(added=NONIA)), (S.MY_TURN, APOLLO),
        (S.VICTORY, None),
    ])

    (match,) = d.matches()

    assert [(play.kind, play.name) for play in match.plays] == [("card_added", NONIA.name), ("card_play", APOLLO.name)]
    assert "00:02   + Nonia, Sirvienta Sigilosa a tu mano" in new_events([match], seen)
