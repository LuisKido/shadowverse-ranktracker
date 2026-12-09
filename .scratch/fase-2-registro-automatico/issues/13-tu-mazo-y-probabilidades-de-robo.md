# 13 — Tablero en vivo: tu Mazo y probabilidades de robo (mano inferida)

**What to build:** En el tablero en vivo (ticket 12), un panel "Tu Mazo" muestra:

- las Cartas que quedan en tu Mazo, agrupadas por coste, con las copias que quedan y la probabilidad de robarlas en el próximo robo, destacando el coste de tu próximo Turno;
- tu **mano inferida**: las Cartas que sabes que tienes (Mulligan y añadidas, menos las jugadas) y cuántas desconocidas.

Todo sale de lo registrado, sin leer la mano en pantalla; eso queda para el ticket 14. Ver spec, "Decisiones › Tablero en vivo" (P1 c, P2 b).

**Blocked by:** 12 — Tablero en vivo: líderes, campo y posible jugada del Rival

**Status:** hecho; falta probarlo en una Partida real

## Cómo se calcula (por defecto, a revisar)

- **Cartas vistas:** las que se sabe que salieron del Mazo.
  - Las de la mano tras el Mulligan, es decir, las Conservadas más los Reemplazos. Las Devueltas vuelven al Mazo.
  - Cada Carta de la Lista que jugaste y que no estaba en esa mano: la robaste.
  - Las añadidas a tu mano por efectos no salen del Mazo, salvo que sean Cartas de tu Lista. Eso queda a confirmar, porque algunos efectos buscan en el Mazo.
- **Robos:** uno al empezar cada Turno tuyo. Hay que confirmar con una grabación si quien va Primero roba en su Turno 1. Los robos por efectos **no se ven**: el panel lo advierte y muestra los números como aproximados.
- **Desconocidas en la mano:** los robos menos las Cartas robadas que ya jugaste.
- **Probabilidad del próximo robo:** las Cartas no vistas están repartidas al azar entre el Mazo y las desconocidas de tu mano. Entonces P(robar X) = copias de X no vistas / (Cartas en el Mazo + desconocidas en la mano). No se calcula "al menos una en los próximos n robos" (podría sumarse después).
- **Honestidad del número:** si las cuentas no cierran (por ejemplo, jugaste más copias de las que hay en la Lista, o el Mazo daría negativo), el panel muestra "desconocido" en vez de un número que parezca cierto, como pide la spec.

## Tareas

- [x] Backend: el estado del Mazo de la Partida en curso (Cartas vistas, Mazo restante, desconocidas, probabilidades). Probablemente `GET /api/matches/current/deck`, calculado con lo registrado. Tests (Seam 1) para el Mulligan, las Cartas jugadas, las añadidas y las Cartas generadas que no cuentan.
- [x] Confirmar con una grabación cuántos robos hay por Turno, yendo Primero y yendo Segundo.
- [x] Front: panel "Tu Mazo" (por coste, destacando el del próximo Turno) y "Tu mano" (conocidas y desconocidas) en el tablero en vivo. Tests.
- [ ] Probar en una Partida real.

## Hecho (2026-12-09)

- **Reglas confirmadas por Luis:**
  - quien va Primero no roba en su Turno 1; quien va Segundo sí, y después se roba 1 por Turno propio;
  - una Carta de tu Lista que un efecto pone en tu mano sale del Mazo (la busca); las generadas, no.
- **Backend:** `mine.deck` en `GET /api/live/board`, en vez de un endpoint aparte, porque el tablero ya se consulta cada 2 s. `DeckState` tiene:
  - `total`, `draws`, `effect_draws`, `in_deck`, `unknown_in_hand` y `over_copies`;
  - `cards` con `copies_left` y `draw_chance`.
- **Cambio frente al diseño:** con una Partida real, "mostrar desconocido si no cuadra" dejaba el panel siempre en "?". Pasaba por dos cosas:
  - Páramo de la Destrucción aparecía jugada 4 veces con 3 copias, y Sylvia 3 con 2, lecturas falsas como la Fusión de Sinciro;
  - se jugaron más Cartas robadas que robos, por robos por efectos.

  Ahora:
  - las jugadas por encima de las copias de la Lista no cuentan y el panel las nombra;
  - los robos que faltan se infieren como "robos por efectos";
  - la probabilidad usa solo copias no vistas / total no visto, que no depende de cuántos robos hubo.
- **Front:** panel "Tu Mazo" con las Cartas que quedan agrupadas por coste, con copias y probabilidad del próximo robo, y el coste de tu Turno destacado. "Tu mano" agrega "Y n Cartas que robaste y no sabes cuáles".
- Se probó con una copia de la Partida en curso de Luis (Dimensional, Turno 11): 25 Cartas en el Mazo, 10 robos + 1 por efectos, aviso de Páramo y Sylvia.
