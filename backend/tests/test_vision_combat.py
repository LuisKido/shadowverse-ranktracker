"""Seam: two settled readings of the field in a turn -> the attacks that explain how
they differ, only when one set of attacks does, and the followers destroyed (ticket 28
of phase 2)."""

from ranktracker.vision.combat import Attack, Board, Destroyed, Unit, deduce


def board(opponent=(), me=(), leaders=(20, 20)) -> Board:
    """Followers as (key, attack, defense)."""
    unit = lambda key, attack, defense: Unit(key, attack, defense)
    return Board(opponent=tuple(unit(*each) for each in opponent), me=tuple(unit(*each) for each in me), opponent_leader=leaders[0], my_leader=leaders[1])


def test_an_attack_on_a_follower_takes_each_ones_attack_off_the_other():
    before = board(opponent=[("devota", 3, 3)], me=[("lishenna", 2, 4)])
    after = board(opponent=[("devota", 3, 1)], me=[("lishenna", 2, 1)])

    combat = deduce(before, after, "me")

    assert combat.attacks == (Attack("lishenna", "devota"),)
    assert combat.destroyed == ()
    assert combat.clear


def test_an_attack_on_the_leader_lowers_its_defense_by_the_attackers_attack():
    before = board(me=[("odin", 7, 5), ("lancero", 2, 1)], leaders=(15, 20))
    after = board(me=[("odin", 7, 5), ("lancero", 2, 1)], leaders=(8, 20))

    combat = deduce(before, after, "me")

    assert combat.attacks == (Attack("odin", None),)


def test_followers_that_die_in_the_attack_are_destroyed_by_the_other():
    before = board(opponent=[("tropa", 2, 2)], me=[("titiritero", 2, 2)])
    after = board()

    combat = deduce(before, after, "me")

    assert combat.attacks == (Attack("titiritero", "tropa"),)
    assert set(combat.destroyed) == {Destroyed("tropa", "titiritero"), Destroyed("titiritero", "tropa")}


def test_the_opponent_attacks_in_their_turn():
    before = board(opponent=[("bergent", 6, 2)], me=[("congregante", 3, 3)], leaders=(20, 18))
    after = board(opponent=[("bergent", 6, 2)], me=[("congregante", 3, 3)], leaders=(20, 12))

    assert deduce(before, after, "opponent").attacks == (Attack("bergent", None),)


def test_several_attacks_between_two_readings_are_found_together():
    before = board(opponent=[("a", 1, 3), ("b", 2, 2)], me=[("x", 3, 5), ("y", 4, 4)], leaders=(20, 20))
    after = board(opponent=[("b", 2, 2)], me=[("x", 3, 4), ("y", 4, 4)], leaders=(16, 20))

    combat = deduce(before, after, "me")

    assert set(combat.attacks) == {Attack("x", "a"), Attack("y", None)}
    assert combat.destroyed == (Destroyed("a", "x"),)


def test_attacks_that_more_than_one_way_explains_are_not_deduced():
    """Two followers of mine with the same numbers: either could have attacked."""
    before = board(opponent=[("a", 1, 3)], me=[("x", 2, 2), ("y", 2, 2)])
    after = board(opponent=[("a", 1, 1)], me=[("x", 2, 1), ("y", 2, 2)])
    assert deduce(before, after, "me").attacks == (Attack("x", "a"),)  # only x took damage

    after_leader = board(opponent=[("a", 1, 3)], me=[("x", 2, 2), ("y", 2, 2)], leaders=(18, 20))
    combat = deduce(before, after_leader, "me")
    assert (combat.attacks, combat.clear) == ((), False)


def test_damage_no_attack_explains_is_not_taken_for_an_attack():
    """A spell deals 3 to their follower: nothing of mine has 3 attack."""
    before = board(opponent=[("a", 2, 5)], me=[("x", 2, 2)])
    after = board(opponent=[("a", 2, 2)], me=[("x", 2, 2)])

    combat = deduce(before, after, "me")

    assert (combat.attacks, combat.clear) == ((), False)


def test_a_follower_gone_without_an_attack_is_destroyed_without_a_cause():
    before = board(opponent=[("a", 2, 5)], me=[("x", 2, 2)])
    after = board(me=[("x", 2, 2)])

    combat = deduce(before, after, "me")

    assert combat.attacks == ()
    assert combat.destroyed == (Destroyed("a", None),)


def test_followers_that_grow_or_arrive_are_not_part_of_combat():
    before = board(me=[("x", 2, 2)])
    after = board(opponent=[("new", 3, 3)], me=[("x", 4, 4)])  # x evolved, they played one

    combat = deduce(before, after, "me")

    assert (combat.attacks, combat.destroyed, combat.clear) == ((), (), True)


def test_unreadable_numbers_make_the_comparison_unclear():
    before = board(opponent=[("a", 3, 3)], me=[("x", 2, None)])
    after = board(opponent=[("a", 3, 1)], me=[("x", 2, None)])

    combat = deduce(before, after, "me")

    assert (combat.attacks, combat.clear) == ((), False)


def test_nothing_changing_is_clear_and_has_no_attacks():
    same = board(opponent=[("a", 3, 3)], me=[("x", 2, 2)])

    assert deduce(same, same, "me") == deduce(same, same, "me")
    assert (deduce(same, same, "me").attacks, deduce(same, same, "me").clear) == ((), True)
