"""Seam: the field as `live` shows it, from the field read on each frame (ticket 09 of
phase 2, trying part 1 live)."""

from ranktracker.vision.field import Field, FieldFollower
from ranktracker.vision.field_watch import REPUBLISH_SECONDS, FieldWatcher
from ranktracker.vision.screen import ScreenState

TURN = ScreenState.MY_TURN


def field(opponent=(), me=(), leaders=(20, 20)) -> Field:
    """Followers as (x, attack, defense)."""
    return Field(
        opponent=[FieldFollower(x, attack, defense) for x, attack, defense in opponent],
        me=[FieldFollower(x, attack, defense) for x, attack, defense in me],
        opponent_leader=leaders[0],
        my_leader=leaders[1],
    )


class Watch:
    def __init__(self, names=None):
        self.lines: list[str] = []
        self.identified: list[tuple[str, int]] = []
        names = names or {}

        def identify(frame, side, follower):
            self.identified.append((side, follower.x))
            return names.get((side, follower.attack, follower.defense))

        self.watcher = FieldWatcher(read=lambda frame: frame, write=self.lines.append, identify=identify, submit=lambda job: job())

    def show(self, seen: Field, times=3, state=TURN, second=60.0):
        for _ in range(times):
            self.watcher.observe(second, seen, state)


def test_the_field_is_shown_once_it_holds_still():
    watch = Watch()

    watch.show(field(opponent=[(900, 2, 2)]), times=2)
    assert watch.lines == []

    watch.show(field(opponent=[(900, 2, 2)]), times=1)
    assert watch.lines == ["[campo 01:00] Rival (líder 20): ? 2/2 | Tú (líder 20): —"]


def test_an_unchanged_field_is_not_shown_again_and_a_changed_one_is():
    watch = Watch()
    watch.show(field(me=[(900, 2, 2)]))
    watch.show(field(me=[(900, 2, 2)]))

    watch.show(field(me=[(900, 2, 1)], leaders=(18, 20)))

    assert watch.lines[1:] == ["[campo 01:00] Rival (líder 18): — | Tú (líder 20): ? 2/1"]


def test_a_reading_that_flickers_is_not_shown():
    watch = Watch()

    for seen in [field(me=[(900, 2, 2)]), field(me=[(900, 8, 2)])] * 3:
        watch.show(seen, times=1)

    assert watch.lines == []


def test_frames_outside_a_turn_are_ignored():
    watch = Watch()

    watch.show(field(me=[(900, 2, 2)]), state=ScreenState.UNKNOWN)

    assert watch.lines == []


def test_a_new_follower_is_named_once_and_keeps_its_name_when_the_row_shifts():
    watch = Watch(names={("me", 2, 2): "Caballero", ("me", 3, 3): "Mazo"})
    watch.show(field(me=[(900, 2, 2)]))

    watch.show(field(me=[(788, 2, 2), (1012, 3, 3)]))  # a second one: both slide aside
    watch.show(field(me=[(900, 2, 1)]))  # the second one dies: the first slides back, damaged

    assert watch.identified == [("me", 900), ("me", 1012)]
    assert watch.lines == [
        "[campo] Tú: Caballero",
        "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Caballero 2/2",
        "[campo] Tú: Mazo",
        "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Caballero 2/2 · Mazo 3/3",
        "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Caballero 2/1",
    ]


def test_a_hidden_leader_keeps_its_last_defense():
    watch = Watch()
    watch.show(field(leaders=(18, 20)))

    watch.show(field(leaders=(None, 20)))

    assert watch.lines == ["[campo 01:00] Rival (líder 18): — | Tú (líder 20): —"]


def test_each_field_shown_is_published_for_the_app():
    published = []
    watcher = FieldWatcher(
        read=lambda frame: frame,
        write=lambda line: None,
        identify=lambda frame, side, follower: "Caballero" if side == "me" else None,
        publish=published.append,
    )
    seen = field(opponent=[(900, 2, None)], me=[(900, 2, 2)], leaders=(18, None))

    for _ in range(6):
        watcher.observe(60.0, seen, TURN)

    assert published == [
        {
            "opponent_leader": 18,
            "my_leader": None,
            "opponent": [{"name": None, "attack": 2, "defense": None}],
            "me": [{"name": "Caballero", "attack": 2, "defense": 2}],
        }
    ]


def test_a_name_that_arrives_later_is_published_on_the_next_frame():
    published, jobs = [], []
    watcher = FieldWatcher(
        read=lambda frame: frame,
        write=lambda line: None,
        identify=lambda frame, side, follower: "Caballero",
        submit=jobs.append,
        publish=published.append,
    )
    seen = field(me=[(900, 2, 2)])
    for _ in range(3):
        watcher.observe(60.0, seen, TURN)
    assert [entry["me"][0]["name"] for entry in published] == [None]

    jobs.pop()()  # naming finishes in the background
    watcher.observe(61.0, seen, TURN)

    assert [entry["me"][0]["name"] for entry in published] == [None, "Caballero"]


def test_an_unchanged_field_is_published_again_every_few_seconds_so_the_app_knows_live_is_running():
    published = []
    watcher = FieldWatcher(read=lambda frame: frame, write=lambda line: None, publish=published.append)
    seen = field(me=[(900, 2, 2)])
    for _ in range(3):
        watcher.observe(60.0, seen, TURN)

    watcher.observe(60.0 + REPUBLISH_SECONDS - 0.5, seen, TURN)
    assert len(published) == 1
    watcher.observe(60.0 + REPUBLISH_SECONDS, seen, TURN)
    assert len(published) == 2
    watcher.observe(60.0 + 3 * REPUBLISH_SECONDS, seen, ScreenState.UNKNOWN)  # not a turn: nothing read
    assert len(published) == 2
