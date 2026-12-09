# 19 — Jugada del Rival no leída: Marwynn en la Partida #34

**What to build:** Averiguar por qué `live` no registró que el Rival jugó Marwynn, Manifiesto de la Desesperación, desde la mano en su T4 de la Partida #34. Después, corregirlo.

**Blocked by:** —

**Status:** needs-triage

## Lo que se sabe

- Rival T4 empezó a las 02:22. El campo mostró "? 4/4" a las 02:30 y "? 6/6" a las 02:35, con el nombre "Marwynn (evolucionado)". No hubo ninguna línea de jugada en ese Turno.
- Luis confirmó en la repetición que lo jugó desde la mano.
- Marwynn es Seguidor de coste 4, 4/4. Se agregó a mano a la #34.

## Hipótesis

1. La Carta en grande no se leyó: OCR fallido o fotogramas sin estado `OPPONENT_TURN`, porque las Cartas solo se leen con el botón de Turno visible.
2. El Rival lo evolucionó enseguida y la animación tapó la Carta jugada.

Hace falta una captura con G en un caso parecido. Como respaldo, podría servir el campo: un Seguidor nuevo del Rival con nombre y sin jugada registrada en ese Turno podría sugerir la jugada que falta, como evento dudoso (ticket 06).
