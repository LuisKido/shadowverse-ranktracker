"""The draft of card_effects.json, read from the effect text, to be reviewed by hand."""

from ranktracker.card_effects_draft import draft
from ranktracker.latam import Card

FOLLOWER, AMULET, SPELL = 1, 2, 4


def card(card_id, name, skill_text, type=FOLLOWER, related=(), is_token=False):
    return Card(
        card_id=card_id, base_card_id=card_id, name=name, cost=1, atk=0, life=0, class_id=3, type=type,
        card_set_id=10000, rarity=1, is_token=is_token, is_include_rotation=True, card_image_hash="",
        skill_text=skill_text, related_card_ids=tuple(related),
    )


COLLAR = card(90021340, "Collar Dorado", "Selecciona un combatiente aliado del campo.", SPELL, is_token=True)
DAGA = card(90021310, "Daga Dorada", "Selecciona un combatiente enemigo del campo.", SPELL, is_token=True)
MARIONETA = card(90071110, "Marioneta", "<b><color=Keyword>Embestida</color></b>", is_token=True)
CATALOG = {token.card_id: token for token in (COLLAR, DAGA, MARIONETA)}


def test_a_draw_on_play_counts_at_once():
    olivia = card(
        10104110, "Olivia, Ángel Oscuro Heroico",
        "<b><color=Keyword>Aparición</color></b>: Roba 2 cartas. Restaura 2 de defensa a tu líder. Recupera 2 PJ.\n<hr><sev>"
        "<b><color=Keyword>Superevolución</color></b>: Selecciona otro combatiente aliado sin evolucionar del campo y superevoluciónalo.</sev>",
    )

    assert draft(olivia, CATALOG) == {
        "name": "Olivia, Ángel Oscuro Heroico",
        "effects": [{"draws": 2, "note": "Aparición: Roba 2 cartas. Restaura 2 de defensa a tu líder. Recupera 2 PJ."}],
    }


def test_a_draw_after_a_target_or_on_last_words_is_conditional():
    paramo = card(
        10372210, "Páramo de la Destrucción",
        "<b><color=Keyword>Aparición</color></b>: Selecciona otra carta aliada del campo. Destruye la carta seleccionada y roba 2\xa0cartas.\n"
        "<hr><b><color=Keyword>Última Voluntad</color></b>: Roba 1 carta.",
        AMULET,
    )

    assert [(effect.get("draws"), effect.get("conditional")) for effect in draft(paramo, CATALOG)["effects"]] == [(2, True), (1, True)]


def test_generated_cards_are_found_among_the_related_cards():
    supplicant = card(
        10322110, "Suplicante de la Usurpación",
        "<b><color=Keyword>Aparición</color></b>: Agrega un <b><i><color=Keyword>Collar Dorado</color></i></b> a tu mano.\n"
        "<hr><b><color=Keyword>Última Voluntad</color></b>: Agrega una <b><i><color=Keyword>Daga Dorada</color></i></b> a tu mano.",
        related=(90021340, 90021310),
    )

    assert [(effect.get("generates"), effect.get("conditional")) for effect in draft(supplicant, CATALOG)["effects"]] == [
        ([90021340], None),
        ([90021310], True),
    ]


def test_drawing_followers_is_a_search_in_the_deck():
    amelia = card(10124120, "Amelia, Capitana Plateada", "<b><color=Keyword>Aparición</color></b>: Roba 2 combatientes Imperiales. Recupera 3 PJ.")

    [effect] = draft(amelia, CATALOG)["effects"]

    assert effect["searches"] == [{"type": "follower"}, {"type": "follower"}]


def test_a_mode_makes_the_draw_conditional():
    sylvia = card(
        10173120, "Sylvia, Ejecutora del Jardín",
        "<b><color=Keyword>Aparición</color></b>: Selecciona un <b><color=Keyword>Modo</color></b> para activar.\n"
        "<ridx=0>1. Roba 2 cartas.</ridx>\n<ridx=1>2. Restaura 4 de defensa a tu líder.</ridx>",
    )

    [effect] = draft(sylvia, CATALOG)["effects"]

    assert (effect["draws"], effect["conditional"]) == (2, True)


def test_a_spell_acts_when_played_and_a_sentence_with_if_is_conditional():
    corte = card(
        10323310, "Corte Retornante",
        "<b><color=Keyword>Fusión</color></b>: Cartas Botín\n<hr>Inflige 2 de daño a un combatiente enemigo aleatorio. Agrega una "
        "<b><i><color=Keyword>Daga Dorada</color></i></b> a tu mano. Si usaste <b><color=Keyword>Fusión</color><color=Keyword></color></b> "
        "en esta carta, roba 1 carta.",
        SPELL,
        related=(90021310,),
    )

    assert [(effect.get("generates"), effect.get("draws"), effect.get("conditional")) for effect in draft(corte, CATALOG)["effects"]] == [
        ([90021310], None, None),
        (None, 1, True),
    ]


def test_repeating_the_play_effect_on_evolution_is_a_conditional_copy():
    puppeteer = card(
        10172120, "Titiritero Enamorado",
        "<b><color=Keyword>Aparición</color></b>: Agrega una <b><i><color=Keyword>Marioneta</color></i></b> a tu mano.\n<hr><ev>"
        "<b><color=Keyword>Evolución</color></b>: Se repiten los efectos de la habilidad <b><color=Keyword>Aparición</color></b> de esta carta.</ev>",
        related=(90071110,),
    )

    assert [(effect.get("generates"), effect.get("conditional")) for effect in draft(puppeteer, CATALOG)["effects"]] == [
        ([90071110], None),
        ([90071110], True),
    ]


def test_an_effect_on_the_deck_that_is_not_understood_is_left_to_review():
    slab = card(
        10303210, "Losa de las Tribulaciones",
        "<b><color=Keyword>Aparición</color></b>: Destierra todos los duplicados de tu mazo.\n<hr>"
        "<b><color=Keyword>Activación</color> (1)</b>: Roba 1 carta.",
        AMULET,
    )

    assert draft(slab, CATALOG)["effects"] == [
        {"note": "REVISAR: Aparición: Destierra todos los duplicados de tu mazo."},
        {"draws": 1, "conditional": True, "note": "Activación (1): Roba 1 carta."},
    ]


def test_a_card_that_draws_nothing_has_no_effects():
    swift = card(10021110, "Espadachín Veloz", "<b><color=Keyword>Ímpetu</color></b>")

    assert draft(swift, CATALOG) == {"name": "Espadachín Veloz", "effects": []}


def test_each_mode_is_its_own_conditional_effect():
    lair = card(
        10322210, "Guarida de la Usurpación",
        "<b><color=Keyword>Activación</color></b>: Destruye esta carta. Selecciona un <b><color=Keyword>Modo</color></b> para activar.\n"
        "<ridx=0>1. Agrega una <b><i><color=Keyword>Daga Dorada</color></i></b> y un <b><i><color=Keyword>Collar Dorado</color></i></b> a tu mano.</ridx>\n"
        "<ridx=1>2. Agrega un <b><i><color=Keyword>Collar Dorado</color></i></b> a tu mano.</ridx>",
        AMULET,
        related=(90021310, 90021340),
    )

    assert [(effect.get("generates"), effect.get("conditional")) for effect in draft(lair, CATALOG)["effects"]] == [
        ([90021310, 90021340], True),
        ([90021340], True),
    ]
