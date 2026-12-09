"""What the cards of my decks do (ticket 15 of phase 2): abilities read from the effect
text, and card_effects.json, written by hand."""

import json

import pytest

from ranktracker.card_effects import CardEffects, Effect, InvalidCardEffects, Search, abilities, load_card_effects, problems
from ranktracker.latam import Card

GEAR = (
    "<b><color=Keyword>Fusión</color></b>: Amuletos de Artefacto\n"
    "Cuando usas <b><color=Keyword>Fusión</color></b> en esta carta, se transforma en un "
    "<b><i><color=Keyword>Artefacto Atacante</color></i></b>.\n<hr>No se puede jugar."
)
CANNON = (
    "<b><color=Keyword>Aparición</color></b>: Agrega un <b><i><color=Keyword>Engranaje de Ambición</color></i></b> "
    "a tu mano.\n<hr>Cada vez que usas <b><color=Keyword>Fusión</color></b>, inflige 2 de daño a un combatiente enemigo aleatorio."
)
MAY = (
    "<b><color=Keyword>Aparición</color></b>: <b><color=Keyword>Combo</color> (3)</b>: "
    "Selecciona un combatiente enemigo del campo para infligirle 3 de daño."
)


def test_an_ability_is_a_keyword_followed_by_a_colon():
    assert abilities(GEAR) == {"Fusión"}


def test_a_keyword_only_mentioned_is_not_an_ability_of_the_card():
    assert abilities(CANNON) == {"Aparición"}


def test_a_keyword_with_a_count_before_the_colon_is_an_ability():
    assert abilities(MAY) == {"Aparición", "Combo"}


def test_a_card_without_text_has_no_abilities():
    assert abilities("") == set()


# --- card_effects.json: what the cards of my decks do, written by hand -------------------

PARAMO = 10164210


def write(tmp_path, content) -> str:
    path = tmp_path / "card_effects.json"
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")
    return path


def card(card_id, name, base_card_id=None):
    return Card(
        card_id=card_id, base_card_id=base_card_id or card_id, name=name, cost=2, atk=0, life=0, class_id=6, type=2,
        card_set_id=10000, rarity=1, is_token=False, is_include_rotation=True, card_image_hash="",
    )


def test_each_card_lists_its_effects(tmp_path):
    path = write(tmp_path, {
        str(PARAMO): {
            "name": "Páramo de la Destrucción",
            "effects": [
                {"draws": 2, "conditional": True, "note": "Aparición: destruye otra carta aliada y roba 2"},
                {"searches": [{"name": "Suplicante de la Destrucción"}, {"cost": 2}], "generates": [90011310]},
            ],
        }
    })

    assert load_card_effects(path) == {
        PARAMO: CardEffects(
            base_card_id=PARAMO,
            name="Páramo de la Destrucción",
            effects=(
                Effect(draws=2, conditional=True, note="Aparición: destruye otra carta aliada y roba 2"),
                Effect(searches=(Search(name="Suplicante de la Destrucción"), Search(cost=2)), generates=(90011310,)),
            ),
        )
    }


def test_a_missing_file_means_no_card_has_data(tmp_path):
    assert load_card_effects(tmp_path / "nothing.json") == {}


@pytest.mark.parametrize(
    "content, message",
    [
        ({"Páramo": {"name": "Páramo", "effects": []}}, "Páramo: la clave debe ser el base_card_id"),
        ({str(PARAMO): {"effects": []}}, f"{PARAMO}: falta name"),
        ({str(PARAMO): {"name": "Páramo", "effects": [{"draw": 2}]}}, f"{PARAMO} (Páramo): campo desconocido draw"),
        ({str(PARAMO): {"name": "Páramo", "effects": [{"draws": -1}]}}, f"{PARAMO} (Páramo): draws debe ser un entero de 0 o más"),
        ({str(PARAMO): {"name": "Páramo", "effects": [{"searches": [{}]}]}}, f"{PARAMO} (Páramo): una búsqueda necesita name, cost o type"),
    ],
)
def test_a_badly_written_file_says_what_is_wrong(tmp_path, content, message):
    with pytest.raises(InvalidCardEffects, match=message.replace("(", r"\(").replace(")", r"\)")):
        load_card_effects(write(tmp_path, content))


def test_problems_against_the_catalog_name_cards_that_do_not_match():
    effects = {
        PARAMO: CardEffects(PARAMO, "Páramo de la Destrucción", (Effect(generates=(999,), searches=(Search(name="Nadie"),)),)),
        12345: CardEffects(12345, "Carta Fantasma", ()),
        777: CardEffects(777, "Otro Nombre", ()),
    }
    catalog = {PARAMO: card(PARAMO, "Páramo de la Destrucción"), 777: card(777, "Sylvia, Ejecutora del Jardín")}

    assert problems(effects, catalog) == [
        "777: el catálogo la llama Sylvia, Ejecutora del Jardín, no Otro Nombre",
        "12345 (Carta Fantasma): no está en el catálogo",
        f"{PARAMO} (Páramo de la Destrucción): genera 999, que no está en el catálogo",
        f"{PARAMO} (Páramo de la Destrucción): busca Nadie, que no está en el catálogo",
    ]


def test_an_effect_can_leave_one_copy_of_each_card_in_the_deck(tmp_path):
    """Losa de las Tribulaciones: "Destierra todos los duplicados de tu mazo"."""
    path = write(tmp_path, {"10303210": {"name": "Losa de las Tribulaciones", "effects": [{"banishes_duplicates": True}]}})

    assert load_card_effects(path)[10303210].effects == (Effect(banishes_duplicates=True),)
