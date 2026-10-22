# Shadowverse RankTracker

Registro personal de partidas de Shadowverse: Worlds Beyond (cliente Latinoamérica) para medir qué cartas, jugadas en qué turno, se asocian a ganar. Cada término lleva entre paréntesis su nombre canónico en inglés para el código.

## Partida

**Partida** (_Match_):
Un enfrentamiento completo entre el jugador y un Rival, desde el mulligan hasta el Resultado.
_Avoid_: juego, game, duelo

**Rival** (_Opponent_):
El otro jugador de la Partida.
_Avoid_: oponente, enemigo

**Resultado** (_Result_):
Victoria o Derrota del jugador en una Partida. No existe el empate.
_Avoid_: outcome, score, empate

**Rendición** (_Concession_):
El fin de una Partida porque uno de los dos jugadores se rinde antes de que la defensa de algún líder llegue a 0. Quien se rinde pierde.
_Avoid_: abandono, forfeit

**Estado de registro** (_Record status_):
Qué tan confiable es lo registrado de una Partida, marcado por el jugador:
- **Completo**: cuenta para todas las estadísticas.
- **Incompleto**: faltan Turnos sin registrar; solo cuenta para el winrate general.
- **Inválido**: hay errores; no cuenta para nada.

_Avoid_: borrador, anulada

**Orden de turno** (_Turn order_):
Si el jugador fue **Primero** o **Segundo** en la Partida. Determina desde qué Turno puede evolucionar y superevolucionar.
_Avoid_: posición, iniciativa, moneda

**Turno** (_Turn_):
El turno de un solo jugador, numerado por jugador: el Turno 5 es el quinto turno propio de ese jugador, no el quinto turno global de la Partida.
_Avoid_: ronda

**Modo** (_Mode_):
El tipo de cola o evento en que se juega la Partida: Ranked, Grand Prix, Privada, etc.
_Avoid_: tipo de partida

**Formato** (_Format_):
El conjunto de cartas permitido: Rotation, Unlimited, etc.
_Avoid_: modo

## Cartas

**Carta** (_Card_):
Una carta del juego, identificada por su ID oficial y mostrada con su nombre en español latinoamericano.
_Avoid_: card (en la UI)

**Clase** (_Class_):
La clase de un mazo o de un Rival: Forestcraft, Swordcraft, Runecraft, Dragoncraft, Abysscraft, Havencraft o Portalcraft.
_Avoid_: craft, facción

**Carta jugada** (_Card play_):
Una Carta que un jugador (el propio o el Rival) juega desde su mano en un Turno concreto de una Partida.
_Avoid_: jugada, acción

**Carta generada** (_Token_):
Una Carta que no está en ninguna Lista y aparece durante la Partida por el efecto de otra, por ejemplo las Hadas o las Marionetas. Jugarla desde la mano también es una Carta jugada.
_Avoid_: token (en la UI), carta creada

**Seguidor** (_Follower_):
Una Carta que queda en el campo y puede atacar; es lo único que se puede evolucionar.
_Avoid_: unidad, criatura, minion

**Evolución** (_Evolve_):
Gastar un punto de evolución para evolucionar un Seguidor propio en un Turno. Cada jugador tiene 2 por Partida.
_Avoid_: evo

**Superevolución** (_Super evolve_):
Gastar un punto de superevolución para superevolucionar un Seguidor propio en un Turno. Cada jugador tiene 2 por Partida.
_Avoid_: super evo, SEP

## Mulligan

**Mano inicial** (_Opening hand_):
Las 4 Cartas que recibe el jugador al empezar la Partida, antes del Mulligan.
_Avoid_: mano de salida

**Mulligan** (_Mulligan_):
La única oportunidad, antes del Turno 1, de devolver cualquier cantidad de Cartas de la Mano inicial a cambio de otras. Cada Carta de la Mano inicial queda **Conservada** o **Devuelta**, y cada Devuelta trae un **Reemplazo**.
_Avoid_: redraw, cambio de mano

## Mazos

**Mazo** (_Deck_):
Una idea de mazo con nombre y Clase propias del jugador (por ejemplo "Swordcraft Imperial"), que agrupa todas sus Listas a lo largo del tiempo.
_Avoid_: deck, build

**Lista** (_Deck list_):
Las 40 Cartas exactas, con sus copias, de un Mazo en un momento dado. Cambiar aunque sea una carta crea una Lista nueva; cada Partida queda ligada a la Lista usada.
_Avoid_: versión, decklist, build

**Etiqueta** (_Tag_):
Un rótulo libre del jugador. Se pone en sus Mazos (por ejemplo "aggro") y en el Rival de una Partida para marcar su arquetipo (por ejemplo "Dragon rampa"). El juego no tiene arquetipos oficiales.
_Avoid_: arquetipo (como entidad), categoría
