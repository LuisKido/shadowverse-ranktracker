# 30 — Puntaje de tus Cartas por Turno en el tablero en vivo

**What to build:** En tu Turno, cada Carta de tu mano (y de las que quizás tienes) muestra un **puntaje**: cuántos puntos por encima o por debajo de lo normal ganas cuando la juegas **en este Turno**. Hoy dice Juégala/Guárdala y "ganaste X de Y", pero por fase (inicio, medio, final) y sin un número.

**Blocked by:** —

**Status:** hecho; falta probarlo en una Partida real

## Pedido de Luis (2026-12-10)

> "Durante la partida hay que asignar un puntaje a las cartas que en ciertos turnos he jugado y he ganado."

## Decisiones (2026-12-10, Luis)

1. **Puntaje = puntos frente a lo normal:** `round((winrate ajustado − winrate del Mazo) × 100)`, con el mismo ajustado de siempre (`(victorias + 10 × winrate del Mazo) / (Partidas + 10)`). Se muestra "+8" o "−5"; "0" cuando no hay diferencia, y nada cuando no hay datos.
2. **Turno exacto si hay datos; si no, la fase.** Se usa el Turno exacto cuando la jugaste en ese Turno en al menos 5 Partidas (`MIN_TURN_MATCHES`, el mismo umbral del plan). Si no, la fase, como hoy. El texto dice cuál: "en tu Turno 4" o "en el inicio".
3. **La sugerencia (Juégala/Guárdala) sale de lo mismo** que el puntaje: Turno exacto o fase.
4. **Solo en el tablero en vivo.** El Dashboard ya tiene el mapa de calor Carta × Turno.
5. `MyCardOnTurn.in_phase` pasa a `played_then` con `scope` (`turn` o `phase`) y `score`.

## Criterios de aceptación

- [x] `GET /api/live/board` da en cada Carta propia `played_then`, `scope` y `score`.
- [x] Tests de API: Turno exacto con 5 Partidas o más, la fase con menos, sin datos, y el signo del puntaje.
- [x] El tablero muestra el puntaje junto a la palabra, con su descripción en el tooltip; tests de vitest.
- [x] Verificado en el navegador.
