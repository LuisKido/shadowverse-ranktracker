# 14 — Leer tu mano en pantalla

**What to build:** `live` lee las Cartas de tu mano en pantalla en cada Turno. El tablero en vivo pasa a mostrar tu mano real en vez de la inferida (ticket 13). Las probabilidades de robo se vuelven exactas, salvo efectos que busquen en el Mazo. Cada Carta de la mano lleva la insignia de "Tus Cartas en este Turno" (ticket 12) cuando corresponda, así que el coach puede comparar entre las alternativas que de verdad tienes.

**Blocked by:** 13 — Tablero en vivo: tu Mazo y probabilidades de robo

**Status:** needs-triage

## Lo que ya sabemos

- Tu mano se ve abajo, con los nombres (spec, "Etapa siguiente › Mano por Turno").
- El ticket 09 anotó dónde aparece el nombre de una Carta al entrar en tu mano, en vivo y en la repetición.
- Riesgos:
  - las Cartas se superponen cuando la mano está llena;
  - con el mouse encima, una Carta se agranda;
  - el OCR de nombres cortados.

  Hacen falta capturas de referencia con la mano llena y vacía (tecla G).
