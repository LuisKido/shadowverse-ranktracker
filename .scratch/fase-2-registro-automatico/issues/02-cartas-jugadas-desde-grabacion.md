# 02 — Cartas jugadas por ambos jugadores desde una grabación

**What to build:** El comando `scan` lista, bajo cada Turno, las Cartas jugadas en ese Turno. Cuando se juega una Carta, el juego la muestra agrandada en el centro con su nombre en la cabecera (~0,5–1 s), tanto las propias como las del Rival. El jugador es el dueño del Turno en curso.

**Blocked by:** 01 — Segmentar Partidas y Turnos

**Status:** ready-for-human

> Implementado; falta que Luis revise la salida.

- [x] **Lector de nombres**: OCR de Windows (es-MX, viene con el sistema) sobre la región central del tablero (x 500–1300, y 60–840 en 1920×1080). Excluye la mano propia (abajo, muestra nombres), el panel de detalle (arriba a la izquierda), los cuadros de efectos (izquierda) y los robos propios (derecha). Descarta las líneas cortadas por el borde y el texto chico (Carta arrastrada desde la mano).
- [x] **Emparejamiento con el catálogo**: cada línea leída se compara de forma difusa con los nombres del catálogo local (lista cerrada). Solo cuenta si supera un umbral.
- [x] **Línea de tiempo de jugadas**: avistamientos de la misma Carta separados por menos de 1 s son una sola Carta jugada (tolera fotogramas ilegibles mientras la Carta gira). Si la misma Carta vuelve a verse más tarde, cuenta otra vez. Es lógica pura con tests sintéticos.
- [x] Se analizan 4 fotogramas por segundo dentro de las Partidas: la Carta gira en 3D al aparecer y hace falta al menos un fotograma con el nombre derecho.
- [ ] Luis revisa la salida en al menos una Partida.
- [x] **Cartas agregadas a la mano (confirmado en vivo):** "Prim, Picnic de la Princesa" agrega "Nonia, Sirvienta Sigilosa" a la mano y el detector la anotaba como jugada. En la repetición se ve que la Carta agregada aparece a la derecha y debajo del lugar donde se asienta una Carta jugada (nombre centrado en x ≈ 1190+, y ≈ 470+; una jugada queda en x ≈ 800-1060, y ≈ 150-340). El lector ya no cuenta nombres en esa zona. Hacia la mano del Rival la Carta vuela arriba a la izquierda (x ≈ 770), donde también entran algunas Cartas grandes (Destructor Ardiente, x ≈ 800), así que ahí la regla usa el catálogo: una **Carta generada** solo cuenta si se asienta donde una jugada (centro x ≈ 880-1120, nombre arriba, y ≤ 280). En vivo la animación es otra: la Nonia agregada sale centrada pero más abajo y más chica (y ≈ 321, 24 px), con brillo dorado; la regla de altura la cubre (captura `2026-12-08 22-23-00`).
- [x] **Cartas que eligen objetivo** (Odin, Destino Crepuscular): no se agrandan al centro; mientras se elige el objetivo, el nombre sale en un panel a la izquierda (32 px, y ≈ 513). Se lee esa línea cuando no hay nada al centro. Mirar una Carta muestra otro panel (arriba) y el registro de efectos usa letra más chica (24 px). En vivo, mientras se elige el objetivo, la pantalla se oscurece y el botón de Turno no se reconoce (estado desconocido): en ese estado se lee solo el panel de objetivo (captura `2026-12-08 22-25-22`, Odin a las 03:33). El tiempo no sirve para separarlas: dos jugadas reales pueden ir a 1 s.
- [ ] Fuera de alcance: efectos (cuadros de la izquierda), Evolución, Mulligan, Clase del Rival.

## Comments

**2026-12-08 — notas de implementación**

- Para que una Carta jugada al empezar el Turno no quede en el Turno anterior, se agregaron los banners "TU TURNO" / "TURNO DEL RIVAL" al clasificador (estados `*_turn_start`). Durante 4 s después de un banner se ignora el botón si lo contradice, porque el botón se actualiza 2–3 s más tarde.
- El OCR de Windows depende mucho de la escala: a 0,7× lee nombres que a 1× no ve. Se lee a 0,7× y, si no aparece ninguna Carta, a 1×. Tarda ~20–60 ms por fotograma.
- Errores encontrados y corregidos en `16-52-10.mp4`:
  - "Caballero" leído del panel de detalle: descartado por estar cortado por el borde.
  - La entrada animada en grande de Destructor Ardiente: descartada por estar cortada.
  - Majestad de Coronacero contada mientras se arrastraba: descartada por texto chico.
  - Las Cartas robadas al inicio de mi Turno pasan por la derecha: quedan fuera de la región.
- Resultado en `16-52-10.mp4`: 18 Cartas jugadas en 13 Turnos. Dudoso: "Anne y Grea, Dúo de Mysteria" aparece dos veces en el Turno 6 del Rival (3:12 y 3:19).
- Con Cartas, el análisis va ~4 veces más rápido que el video (52 s para 4 min). El video de 73 min tardaría ~16 min.
- El riesgo de las Cartas **agregadas a la mano** por efectos (p. ej. "Engranaje de Ambición" en `20-02-56.mp4`) sigue sin verificar.

- 2026-12-09 (Herederos del Presagio): el set trae familias de nombres casi iguales ("Congregante de la Destrucción", "Congregante del Desdén", "Suplicante del Reposo"…) y fichas que solo cambian por una letra griega (Artefacto Ominoso α/β/γ). `CardNameMatcher` ahora (1) rechaza una línea si las dos mejores Cartas quedan a menos de `AMBIGUITY_MARGIN` = 6 puntos, salvo que la lectura sea exacta: un nombre cortado como "Congregante de la Dest" ya no se registra como otra Carta; (2) trata α, β/ß, γ y Ω como a, b, y y o, que es como las lee el OCR. Comprobado: pasan los tests con imágenes reales y la grabación corta da las mismas 19 Cartas y el mismo Mulligan. Pendiente: confirmar en vivo que las Cartas "Manifiesto", con nombres de 37 a 39 letras (más largos que todo lo leído hasta ahora), se leen.
