# 11 — Estadísticas por Carta y Turno

**What to build:** En el Dashboard veo, para cada una de mis Cartas, el winrate según el Turno en que la jugué, y la comparación entre el winrate de las Partidas en que la jugué y el de las Partidas en que estaba en mi Lista y no la jugué. Así sé en qué Turno rinde cada Carta y cuánto pesa en mis Partidas.

**Blocked by:** 10 — Dashboard: winrate general y filtros

**Status:** hecho (con la ampliación del 2026-12-09)

- [x] Winrate por Carta × Turno jugado (solo Cartas jugadas propias). La unidad es la combinación Partida–Carta–Turno: 2 copias en el mismo Turno cuentan una vez.
- [x] Jugada vs. no jugada: para cada Carta, compara las Partidas en que se jugó al menos una vez con las Partidas en que estaba en la Lista y no se jugó.
- [x] Solo cuentan Partidas Completas. Las Incompletas y las Inválidas se excluyen. Una Partida detectada cuenta cuando su Revisión dejó la Partida Completa.
- [x] Filtro por origen: todas, solo registradas a mano o solo detectadas.
- [x] Las Cartas se agrupan por `base_card_id`, así que una reimpresión cuenta como la misma Carta.
- [x] Cada winrate lleva n, victorias, intervalo de Wilson y la marca de muestra chica, y respeta los filtros del ticket 10.
- [x] Tests (Seam 1) que cubren la unidad Partida–Carta–Turno, la exclusión de Incompletas, la agrupación por `base_card_id` y la comparación jugada vs. no jugada.
- [x] Interfaz: una vista por Carta (tabla o heatmap de Carta × Turno) con las muestras chicas atenuadas.

## Ampliación: el coach (2026-12-09, Luis)

Luis quiere que la app sea un coach: saber si jugar una Carta en un Turno se asocia con ganar. Con pocas Partidas, el winrate crudo de una casilla Carta × Turno engaña (3 de 3 no es "100 %"), así que se agregan:

- [x] **Comparación con el Mazo.** Por Carta, el winrate de las Partidas de los Mazos que la usan: las Listas que la llevan, o en las que se jugó (para las Cartas generadas). "Jugada" y cada Turno muestran ▲▼ frente a él. Se destacan con 5 puntos o más de diferencia y al menos 20 Partidas, la misma regla que el Mulligan (ticket 12).
- [x] **Winrate ajustado.** Con pocas Partidas se acerca al del Mazo y se separa a medida que se acumulan: `(victorias + 10 × winrate del Mazo) / (Partidas + 10)`. El color del mapa de calor usa el ajustado, centrado en el winrate del Mazo, no en el 50 %.
- [x] **En este Turno contra en otro Turno.** Para cada Turno, el winrate de las Partidas en que se jugó la Carta pero no en ese Turno. Responde "¿la juego ahora o espero?".
- [x] Tests (Seam 1) para las tres, y la interfaz las muestra con la flecha y el número siempre escritos.
- La app dice "se asocia con", no "hace ganar": que una Carta jugada en T3 acompañe las victorias puede deberse a que esa mano ya era buena.

## Comments

- 2026-12-08: es el objetivo de la Fase 2 en esta etapa: saber con qué Carta, jugada en qué Turno, gana más Luis. Se alimenta sobre todo de Partidas detectadas.
- 2026-12-09: hecho. `GET /api/stats/cards` (`Stats.cards` en `stats.py`) devuelve por Carta (agrupada por `base_card_id`): `played`, `not_played` y `by_turn`, cada uno con n, victorias, intervalo de Wilson y marca de muestra chica. Acepta los filtros del ticket 10 más `origin` (all, manual o detected), y `GET /api/stats/winrate` también acepta `origin`. Solo cuentan mis `card_play` (no evoluciones ni Cartas del Rival) en Partidas Completas. Una Carta generada (fuera de la Lista) tiene `not_played` vacío. En la pantalla Estadísticas, la sección "Por Carta" muestra Jugada, No jugada y un mapa de calor Carta × Turno, de T1 a T10 como mucho: azul por encima del 50 % y naranja por debajo (par validado con la skill dataviz), con el número siempre escrito y las muestras chicas atenuadas.
- 2026-12-09: ampliación hecha.
  - **API.** `GET /api/stats/cards` suma por Carta:
    - `deck`: el winrate de las Partidas con una Lista que la lleva o en la que se jugó;
    - `played_vs_deck`: `adjusted`, `vs_deck` y `notable`.
    - Cada Turno suma `other_turns` (jugada, pero no en ese Turno) y `versus`.
  - **Constantes** en `stats.py`: `PRIOR_MATCHES = 10`, y las mismas de "notable" que el Mulligan.
  - **Pantalla.** La tabla "Por Carta" suma la columna Mazo y muestra ▲▼ en Jugada; el color solo aparece si la diferencia es notable.
    - Las casillas por Turno se colorean alrededor del winrate del Mazo de esa Carta, según el winrate ajustado, así que con pocas Partidas quedan pálidas.
    - Su descripción dice el ajustado y cómo le fue jugándola en otro Turno.
    - El texto aclara que muestra asociación, no causa.
