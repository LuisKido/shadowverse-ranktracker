# 33 — Rango y grupo desde la pantalla VS

**What to build:** `live` lee los íconos de **Rango** y **Grupo** de los dos lados en la pantalla VS (ticket 32) y los guarda en la Partida: los del Rival y los tuyos. El tablero en vivo muestra el rango del Rival junto a su nombre.

**Blocked by:** 32 — El Rival desde la pantalla VS; además, hacen falta capturas de cada rango y grupo para etiquetar las plantillas.

**Status:** ready-for-human

## Por qué está separado del 32

El rango y el grupo no traen texto: son solo íconos, abajo de cada lado, junto a los PM (captura de referencia: `samples/fixtures/vs/vs_2026-12-10_34m36.77s.jpg`). Para leerlos hace falta una plantilla etiquetada por cada valor, como con los números de los líderes. Eso pide capturas de la pantalla VS contra Rivales de distintos rangos.

## Decisiones (triadas con Luis, 2026-12-10)

- **Se guardan el rango y el grupo del Rival y los tuyos** en la Partida: así se ve tu progreso de una Partida a otra.
- **Un ícono sin plantilla queda como desconocido** y `live` guarda su recorte en `samples/fixtures/vs/rangos/sin_etiquetar/` para etiquetarlo después. No se adivina el más parecido. Es la lección del ticket del líder a 3, donde un número sin muestras se quedaba con el valor viejo sin avisar.

## Lo que hace falta de Luis (ready-for-human)

1. La lista de rangos y grupos que existen, con su nombre en el juego.
2. Capturas con G en la pantalla VS. Se juntan solas si `live` guarda los recortes sin etiquetar; después se etiquetan moviéndolos a una carpeta por valor.

## Criterios de aceptación

- [ ] Plantillas etiquetadas de los rangos y grupos vistos.
- [ ] `live` lee el rango y el grupo de los dos lados, y guarda el recorte de los que no reconoce (tests con capturas reales).
- [ ] La Partida guarda `opponent_rank`, `opponent_group`, `my_rank` y `my_group`.
- [ ] El tablero muestra el rango del Rival junto a su nombre.
