"""Seam: the field as `live` shows it, from the field read on each frame (ticket 09 of
phase 2, trying part 1 live)."""

from ranktracker.vision.field import Field, FieldFollower
from ranktracker.vision.field_watch import (
    GONE_SECONDS,
    MAX_NAME_TRIES,
    NAME_RETRY_SECONDS,
    REPUBLISH_SECONDS,
    STABLE_READS,
    VANISH_STABLE_READS,
    FieldWatcher,
)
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
        self.jobs: list = []
        self.later = False
        names = names or {}

        def identify(frame, side, follower):
            self.identified.append((side, follower.x))
            return names.get((side, follower.attack, follower.defense))

        def submit(job):
            if self.later:
                self.jobs.append(job)
            else:
                job()

        self.watcher = FieldWatcher(read=lambda frame: frame, write=self.lines.append, identify=identify, submit=submit)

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
    watch.show(field(me=[(900, 2, 1)]), times=VANISH_STABLE_READS)  # the second one dies: the first slides back, damaged

    assert watch.identified == [("me", 900), ("me", 1012), ("me", 900)]  # damaged: looked at again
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


def test_a_follower_hidden_for_a_moment_by_an_animation_stays_on_the_field():
    watch = Watch(names={("me", 2, 2): "Caballero"})
    watch.show(field(me=[(900, 2, 2)]))

    watch.show(field(), times=VANISH_STABLE_READS - 1)  # a card shown big covers the board
    watch.show(field(me=[(900, 2, 2)]))

    assert watch.identified == [("me", 900)]
    assert watch.lines == ["[campo] Tú: Caballero", "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Caballero 2/2"]


def test_a_follower_that_leaves_is_taken_off_once_the_field_holds_without_it():
    watch = Watch()
    watch.show(field(me=[(900, 2, 2)]))

    watch.show(field(), times=VANISH_STABLE_READS)

    assert watch.lines[-1] == "[campo 01:00] Rival (líder 20): — | Tú (líder 20): —"


def test_a_new_follower_still_shows_as_soon_as_the_field_holds_still():
    watch = Watch()
    watch.show(field(me=[(900, 2, 2)]))

    watch.show(field(me=[(788, 2, 2), (1012, 3, 3)]), times=STABLE_READS)

    assert watch.lines[-1] == "[campo 01:00] Rival (líder 20): — | Tú (líder 20): ? 2/2 · ? 3/3"


def test_a_follower_back_soon_where_it_was_with_the_same_numbers_keeps_its_name_without_looking_again():
    watch = Watch(names={("me", 2, 2): "Caballero"})
    watch.show(field(me=[(900, 2, 2)]), second=60.0)
    watch.show(field(), times=VANISH_STABLE_READS, second=61.0)

    watch.show(field(me=[(905, 2, 2)]), second=60.0 + GONE_SECONDS - 0.5)

    assert watch.identified == [("me", 900)]
    assert watch.lines[-1] == "[campo 01:04] Rival (líder 20): — | Tú (líder 20): Caballero 2/2"


def test_a_follower_back_after_a_while_is_looked_for_again():
    watch = Watch(names={("me", 2, 2): "Caballero"})
    watch.show(field(me=[(900, 2, 2)]), second=60.0)
    watch.show(field(), times=VANISH_STABLE_READS, second=61.0)

    watch.show(field(me=[(900, 2, 2)]), second=61.0 + GONE_SECONDS + 0.5)

    assert watch.identified == [("me", 900), ("me", 900)]


def test_an_unnamed_follower_is_looked_for_again_every_few_seconds_up_to_a_limit():
    watch = Watch()
    seen = field(opponent=[(900, 5, 7)])
    watch.show(seen, second=60.0)

    for tick in range(1, 40):
        watch.show(seen, times=1, second=60.0 + tick * 0.5)

    assert len(watch.identified) == MAX_NAME_TRIES
    watch.identified.clear()
    watch.show(seen, times=1, second=60.0 + NAME_RETRY_SECONDS - 0.1)
    assert watch.identified == []


def test_a_retry_that_finds_the_name_shows_it():
    names = {("me", 0, 0): "nadie"}
    watch = Watch(names=names)
    seen = field(opponent=[(900, 5, 7)])
    watch.show(seen, second=60.0)

    names[("opponent", 5, 7)] = "Lishenna"  # the effect that covered it is over
    watch.show(seen, times=1, second=60.0 + NAME_RETRY_SECONDS)

    assert watch.lines[-1] == "[campo] Rival: Lishenna"


def test_no_name_is_looked_for_while_one_is_still_being_looked_for():
    watch = Watch()
    watch.later = True
    seen = field(opponent=[(900, 5, 7)])
    watch.show(seen, second=60.0)

    watch.show(seen, times=1, second=60.0 + 3 * NAME_RETRY_SECONDS)

    assert len(watch.jobs) == 1


def test_a_name_is_not_looked_for_once_its_follower_has_left():
    watch = Watch()
    watch.later = True
    watch.show(field(me=[(900, 2, 2)]))
    watch.show(field(), times=VANISH_STABLE_READS)

    watch.jobs.pop(0)()

    assert watch.identified == []


def test_another_follower_taking_the_place_of_one_that_died_gets_its_own_name():
    """Lancero (2/1) dies and Titiritero (2/2) is left where it was."""
    watch = Watch(names={("me", 2, 1): "Lancero", ("me", 2, 2): "Titiritero"})
    watch.show(field(me=[(900, 2, 1)]))

    watch.show(field(me=[(905, 2, 2)]))

    assert watch.lines[-2:] == [
        "[campo] Tú: Titiritero",
        "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Titiritero 2/2",
    ]


def test_a_follower_whose_numbers_change_keeps_its_name_while_it_is_looked_at_again():
    watch = Watch(names={("me", 2, 2): "Caballero"})
    watch.later = True
    watch.show(field(me=[(900, 2, 2)]))
    watch.jobs.pop(0)()

    watch.show(field(me=[(900, 2, 1)]))
    watch.jobs.pop(0)()  # it is not found under the damage

    assert watch.lines[-1] == "[campo 01:00] Rival (líder 20): — | Tú (líder 20): Caballero 2/1"


def test_a_follower_whose_numbers_change_is_looked_at_again_until_found():
    names = {("me", 2, 2): "Lishenna"}
    watch = Watch(names=names)
    watch.show(field(me=[(900, 2, 2)]), second=60.0)

    watch.show(field(me=[(900, 4, 4)]), second=61.0)  # it evolves under an effect: not found yet
    names[("me", 4, 4)] = "Lishenna (evolucionado)"
    watch.show(field(me=[(900, 4, 4)]), times=1, second=61.0 + NAME_RETRY_SECONDS)

    assert watch.lines[-1] == "[campo] Tú: Lishenna (evolucionado)"


# --- Attacks and destroyed followers (ticket 28) ---------------------------------------

from ranktracker.vision.field_watch import CombatEvent, Named  # noqa: E402

OPPONENT_TURN = ScreenState.OPPONENT_TURN


class Fight:
    """A watcher whose followers are named by their side and place, with card ids."""

    def __init__(self, names):
        self.lines: list[str] = []
        self.events: list[CombatEvent] = []
        self.names = names  # (side, x) -> Named

        def identify(frame, side, follower):
            return self.names.get((side, follower.x))

        self.watcher = FieldWatcher(
            read=lambda frame: frame, write=self.lines.append, identify=identify, combat=self.events.append
        )

    def show(self, seen, times=3, state=TURN, second=60.0):
        for _ in range(times):
            self.watcher.observe(second, seen, state)


LISHENNA, DEVOTA, ODIN = Named(1, "Lishenna"), Named(2, "Devota"), Named(3, "Odin")


def test_an_attack_between_two_named_followers_is_recorded():
    fight = Fight({("me", 900): LISHENNA, ("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 3)], me=[(900, 2, 4)]))

    fight.show(field(opponent=[(900, 3, 1)], me=[(900, 2, 1)]))

    assert fight.events == [CombatEvent("attack", 1, "Lishenna", other_card_id=2, other_name="Devota", player="me")]
    assert "[campo] Ataque: Lishenna → Devota" in fight.lines


def test_an_attack_on_my_leader_in_the_opponents_turn_is_recorded():
    fight = Fight({("opponent", 900): ODIN})
    fight.show(field(opponent=[(900, 7, 5)], leaders=(20, 18)), state=OPPONENT_TURN)

    fight.show(field(opponent=[(900, 7, 5)], leaders=(20, 11)), state=OPPONENT_TURN)

    assert fight.events == [CombatEvent("attack", 3, "Odin", at_leader=True, player="opponent")]
    assert "[campo] Ataque: Odin → líder" in fight.lines


def test_a_follower_killed_in_an_attack_is_recorded_once_it_does_not_come_back():
    fight = Fight({("me", 900): LISHENNA, ("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 2)], me=[(900, 2, 4)]), second=60.0)

    fight.show(field(me=[(900, 2, 1)]), times=VANISH_STABLE_READS, second=61.0)
    assert [event.kind for event in fight.events] == ["attack"]

    fight.show(field(me=[(900, 2, 1)]), times=1, second=61.0 + GONE_SECONDS + 0.1)
    assert fight.events[1:] == [CombatEvent("opponent_destroyed", 2, "Devota", other_card_id=1, other_name="Lishenna", player="me")]
    assert "[campo] Destruido: Devota (por Lishenna)" in fight.lines


def test_the_end_of_the_turn_records_the_followers_destroyed_right_away():
    fight = Fight({("me", 900): LISHENNA, ("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 2)], me=[(900, 2, 4)]), second=60.0)
    fight.show(field(me=[(900, 2, 1)]), times=VANISH_STABLE_READS, second=61.0)

    fight.show(field(me=[(900, 2, 1)]), times=1, state=OPPONENT_TURN, second=62.0)

    assert [event.kind for event in fight.events] == ["attack", "opponent_destroyed"]


def test_an_attack_waits_for_its_followers_names():
    names = {("opponent", 900): DEVOTA}
    fight = Fight(names)
    fight.show(field(opponent=[(900, 3, 3)], me=[(900, 2, 4)]), second=60.0)
    fight.show(field(opponent=[(900, 3, 1)], me=[(900, 2, 1)]), second=61.0)
    assert fight.events == []

    names[("me", 900)] = LISHENNA  # found on a retry
    fight.show(field(opponent=[(900, 3, 1)], me=[(900, 2, 1)]), times=1, second=61.0 + NAME_RETRY_SECONDS)

    assert fight.events == [CombatEvent("attack", 1, "Lishenna", other_card_id=2, other_name="Devota", player="me")]


def test_an_attack_whose_follower_is_never_named_is_only_written():
    fight = Fight({("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 3)], me=[(900, 2, 4)]))
    fight.show(field(opponent=[(900, 3, 1)], me=[(900, 2, 1)]))

    fight.show(field(opponent=[(900, 3, 1)], me=[(900, 2, 1)]), times=1, state=OPPONENT_TURN)

    assert fight.events == []
    assert "[campo] Sin nombre, no lo registro: Ataque: ? → Devota" in fight.lines


def test_a_board_covered_by_an_animation_is_not_taken_for_every_follower_dying():
    fight = Fight({("me", 900): LISHENNA, ("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 3)], me=[(900, 2, 4)]), second=60.0)

    fight.show(field(), times=VANISH_STABLE_READS, second=61.0)  # a super evolution covers the board
    fight.show(field(opponent=[(900, 3, 1)], me=[(905, 2, 1)]), second=64.0)  # it attacked meanwhile
    fight.show(field(opponent=[(900, 3, 1)], me=[(905, 2, 1)]), times=1, state=OPPONENT_TURN, second=65.0)

    assert fight.events == [CombatEvent("attack", 1, "Lishenna", other_card_id=2, other_name="Devota", player="me")]


def test_changes_no_single_set_of_attacks_explains_are_only_written():
    fight = Fight({("opponent", 900): DEVOTA, ("me", 788): LISHENNA, ("me", 1012): ODIN})
    fight.show(field(opponent=[(900, 1, 3)], me=[(788, 2, 2), (1012, 2, 2)], leaders=(20, 20)))

    fight.show(field(opponent=[(900, 1, 3)], me=[(788, 2, 2), (1012, 2, 2)], leaders=(18, 20)))

    assert fight.events == []
    assert "[campo] Cambios que no explica un único Ataque: no registro Ataques" in fight.lines


# --- From Luis's match #62 (2026-12-09) ------------------------------------------------

RULENYE, SHAM = Named(4, "Rulenye"), Named(5, "Sham-Nacha")


def test_an_attack_at_the_end_of_my_turn_settles_after_the_turn_changed_and_is_still_mine():
    """I attack and end the turn: the field shows the result once it is the opponent's."""
    fight = Fight({("me", 900): ODIN})
    fight.show(field(me=[(900, 7, 5)], leaders=(15, 20)), second=60.0)

    fight.show(field(me=[(900, 7, 5)], leaders=(8, 20)), state=OPPONENT_TURN, second=62.0)

    assert fight.events == [CombatEvent("attack", 3, "Odin", at_leader=True, player="me")]


def test_a_follower_moved_aside_by_an_amulet_is_still_the_same_one():
    fight = Fight({("me", 966): LISHENNA, ("me", 626): LISHENNA})
    fight.show(field(me=[(966, 5, 2)]), second=60.0)

    fight.show(field(me=[(626, 5, 2)]), second=61.0)  # an amulet took a place to its right
    fight.show(field(me=[(626, 5, 2)]), times=1, second=61.0 + GONE_SECONDS + 0.1)
    fight.show(field(me=[(626, 5, 2)]), times=1, state=OPPONENT_TURN, second=70.0)

    assert fight.events == []


def test_followers_that_stay_gone_from_an_empty_board_were_destroyed():
    fight = Fight({("opponent", 900): SHAM})
    fight.show(field(opponent=[(900, 2, 2)]), second=60.0)

    fight.show(field(), times=VANISH_STABLE_READS, second=61.0)  # a spell destroyed it
    fight.show(field(), times=1, second=61.0 + GONE_SECONDS + 0.1)
    fight.show(field(), times=1, second=61.0 + 2 * GONE_SECONDS + 0.2)

    assert fight.events == [CombatEvent("opponent_destroyed", 5, "Sham-Nacha", player="me")]


def test_a_reading_with_numbers_it_could_not_read_does_not_spoil_the_comparison():
    fight = Fight({("me", 900): LISHENNA, ("opponent", 900): DEVOTA})
    fight.show(field(opponent=[(900, 3, 3)], me=[(900, 5, 5)]), second=60.0)

    fight.show(field(opponent=[(900, 3, None)], me=[(900, 5, 5)]), second=61.0)  # covered by the attack
    fight.show(field(me=[(900, 5, 2)]), times=VANISH_STABLE_READS, second=62.0)

    assert [event.kind for event in fight.events] == ["attack"]
    assert not any("no explica" in line for line in fight.lines)


def test_one_of_two_alike_followers_attacking_is_that_card_attacking():
    fight = Fight({("opponent", 788): RULENYE, ("opponent", 1012): RULENYE})
    fight.show(field(opponent=[(788, 5, 5), (1012, 5, 5)], leaders=(8, 20)), state=OPPONENT_TURN, second=60.0)

    fight.show(field(opponent=[(788, 5, 5), (1012, 5, 5)], leaders=(8, 15)), state=OPPONENT_TURN, second=61.0)

    assert fight.events == [CombatEvent("attack", 4, "Rulenye", at_leader=True, player="opponent")]


def test_a_new_turn_on_an_unchanged_board_is_the_new_players_from_then_on():
    fight = Fight({("opponent", 900): RULENYE})
    fight.show(field(opponent=[(900, 5, 5)]), second=60.0)
    fight.show(field(opponent=[(900, 5, 5)]), state=OPPONENT_TURN, second=62.0)

    fight.show(field(opponent=[(900, 5, 5)], leaders=(20, 15)), state=OPPONENT_TURN, second=64.0)

    assert fight.events == [CombatEvent("attack", 4, "Rulenye", at_leader=True, player="opponent")]
