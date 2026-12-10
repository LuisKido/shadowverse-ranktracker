# 31 — Una tendencia necesita al menos 3 Partidas

**What to build:** Que el Mulligan en vivo y el tablero no sugieran Quédatela/Devuélvela ni Juégala/Guárdala a partir de 1 o 2 Partidas.

**Blocked by:** —

**Status:** hecho

## El problema (visto el 2026-12-10)

La tendencia (`lean_*`, ticket 10) se marca cuando el winrate ajustado, `(victorias + 10 × winrate del Mazo) / (Partidas + 10)`, se separa 5 puntos o más del winrate del Mazo. El winrate de Luis es alto (~75 %), así que una sola Partida basta para separarlo:

- 1 derrota: `(0 + 10 × 0,77) / 11` = 70 %, −7 puntos → "Guárdala". Le pasó a La Tenaz en el tablero.
- 2 victorias con un Mazo al 70 %: `(2 + 7) / 12` = 75 %, +5 puntos → "Quédatela". Le pasó a Odin en el Mulligan.

Con un winrate del Mazo de 55 % o más, cualquier derrota con 1 Partida es una tendencia.

## Decisión (2026-12-10, Luis)

- **Mínimo de 3 Partidas** (`LEAN_MIN_MATCHES = 3` en `live_mulligan.py`) para que haya tendencia. Con menos, la sugerencia es `few_data` ("Faltan datos"). Con 3, una sola derrota entre 3 ya no alcanza salvo con un Mazo por encima del 88 %, y 2 derrotas de 3 sí.
- **El puntaje del tablero** (ticket 30) tampoco se muestra con menos de 3 Partidas: un "−7" junto a "Faltan datos" se contradice.
- Vale igual para el Mulligan en vivo y para el tablero, porque los dos usan `leaning`.

## Criterios de aceptación

- [x] `leaning` devuelve `few_data` con menos de 3 Partidas, aunque el ajustado se separe 5 puntos.
- [x] Con 3 Partidas o más, la tendencia funciona como antes.
- [x] El tablero da `score: null` con menos de 3 Partidas.
- [x] Tests de backend.
