# 04 — Detección en vivo mientras se juega

**What to build:** Un proceso aparte captura la ventana del juego (Windows Graphics Capture, `windows-capture`) y aplica el mismo detector de forma incremental: muestra en consola los Turnos y las Cartas jugadas a medida que ocurren, y el resumen de cada Partida al terminar. Registrar la Partida en la app queda para el ticket 03. No dibuja nada sobre el juego ni le envía entradas (ADR 0001 y `research.md` §7). No hace falta OBS.

**Blocked by:** —

**Status:** ready-for-human

- [x] La línea de tiempo y las jugadas se procesan de forma incremental (`MatchDetector`), sin esperar al final del video; `scan` usa el mismo detector.
- [x] Encuentra la ventana del juego por el nombre de su ejecutable (contiene "shadowverse"), o por título con `--ventana`. Si no la encuentra, lista las ventanas visibles.
- [x] Recorta la barra de título y los bordes si el juego está en ventana.
- [x] Modo simulado: `--video` reproduce una grabación como si fuera en vivo (`--velocidad`).
- [x] Con el juego abierto encuentra la ventana `ShadowverseWBLatinAmerica` (`ShadowverseWBLatinAmerica.exe`) y captura 1920×1080.
- [ ] Probar una Partida real de punta a punta. Primera prueba: Turnos, mulligan y Orden de turno bien; no detectó el Odin, Destino Crepuscular que Luis jugó en su T7 (Odin sí está en el catálogo). Falta capturar las imágenes de un caso así con G.
- [ ] El costo de CPU es aceptable mientras se juega: medirlo con 4 fotogramas por segundo y OCR (~100 ms por fotograma).
- [x] Guardar imágenes para revisar errores: la tecla G guarda los últimos 30 s en `samples/capturas/` (~6 ms y ~70 MB de memoria).

## Comments

- `windows-capture` 2.0.1 instala en Python 3.14. Verificado capturando otra ventana: 4 fotogramas por segundo; Windows solo entrega fotograma cuando la ventana cambia, así que con la pantalla quieta se repite el último.
- Simulado con la grabación corta a x50: los mismos 13 Turnos, 18 Cartas jugadas y la Victoria que da `scan`, impresos a medida que ocurren.
- Lo que ya se imprimió no se corrige: si un Turno se reinterpreta después (por ejemplo, por el retraso del botón), el resumen final es el que vale.
- 2026-12-08: después del grilling, este ticket se queda con la captura y la salida en consola. Registrar en la app pasa al 03, la Mano inicial al 05 y los Eventos dudosos al 06. La tecla G de este ticket es la base del "Faltó algo" del 06.

**Repetición del cliente (2026-12-08, con la tecla G):**
- En la repetición, el botón de mi Turno dice "TU TURNO" en vez de "Terminar turno": no se reconocía y no se leía ninguna Carta mía. Hay plantilla nueva (`turn_mine_replay.png`); con ella las 240 imágenes guardadas separan bien los Turnos y se leen mis jugadas.
- **Odin, Destino Crepuscular** no se detecta (dos Partidas en vivo y la repetición) porque su Aparición pide elegir un objetivo: el juego no lo muestra agrandado al centro, sino arriba a la izquierda, con el panel de detalle, mientras se elige. Esa zona se excluye a propósito, porque el mismo panel aparece al inspeccionar una Carta. Pendiente: distinguir "eligiendo objetivo" de "inspeccionando".
