# 21 — Tu Mazo fijo a la derecha, con las Cartas que quedan

**What to build:** En la pantalla de la Partida detectada, el panel "Tu Mazo" (ticket 13) como columna fija a la derecha, siempre visible durante la Partida. Hoy queda abajo de todo, después de las columnas del tablero (`LiveBoard.tsx`, `.live-board`).

**Blocked by:** —

**Status:** hecho en el ticket 24

## Pedido de Luis (2026-12-09)

> "Estaría bueno en el front mostrar el mazo a la derecha y ver qué cartas quedan en el mazo."

## A decidir

- ¿Las Cartas que ya no quedan desaparecen o se ven tachadas o atenuadas, con 0?
- ¿La columna sigue visible al bajar con scroll (sticky)?
- En pantallas angostas, ¿vuelve a quedar abajo?

## Criterios de aceptación

- [x] Con una Partida en curso, Tu Mazo se ve a la derecha del tablero y del registro de Turnos.
- [x] Muestra cada Carta que queda, con sus copias y su probabilidad de robo, como hoy.
- [x] Tests de vitest del layout (roles y orden), con la verificación en el navegador.
