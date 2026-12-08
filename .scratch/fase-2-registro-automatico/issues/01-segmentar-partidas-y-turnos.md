# 01 — Segmentar Partidas y Turnos desde una grabación (tracer bullet)

**What to build:** Un comando que recibe una grabación de OBS y lista las Partidas que contiene. Para cada Partida da su inicio y fin en el video, el Orden de turno, el Resultado y la secuencia de Turnos (jugador, número por jugador, segundo de inicio). Es la base de la detección en juego: toda Carta jugada que se detecte después necesita su Turno.

**Blocked by:** —

**Status:** ready-for-human

> Implementado; falta que Luis revise la salida del comando contra los videos.

- [x] El detector se divide en dos piezas con su propia costura de test:
  - **Clasificador de fotograma**: un fotograma → estado de pantalla (Mulligan, Turno propio, Turno del Rival, Victoria, Resultado no victorioso, otro). Se prueba contra fotogramas reales de `samples/` (fixtures locales, ignorados por Git; los tests se saltan si faltan).
  - **Línea de tiempo**: secuencia de (segundo, estado) → Partidas con Turnos y Resultado. Es lógica pura y se prueba con secuencias sintéticas versionadas.
- [x] El Turno de cada jugador se deduce del botón de la derecha ("Terminar turno" azul / "Turno del rival" rojo). El Orden de turno sale de quién tiene el primer Turno, solo si se vio el Mulligan ("Aceptar"); si la grabación empezó a mitad de una Partida, queda incompleta y sin Orden de turno.
- [x] El ruido breve (animaciones que tapan el botón) no crea Turnos falsos: se clasifica como "otro" y no corta el Turno.
- [x] Una Partida termina en la pantalla de Victoria o de "RESULTADO". Los menús entre Partidas no generan Partidas; más de 45 s sin Turnos también cierra la Partida.
- [ ] Luis revisa que la salida del comando coincida con los videos. Ya coincide con el contact sheet de `2026-10-22 16-52-10.mp4`: Primero, Victoria y 13 Turnos.
- [ ] Fuera de alcance: Clase del Rival, Mulligan, Cartas jugadas, Evolución, escribir en la base de datos.

## Comments

**2026-12-08 — notas de implementación**

- El botón se actualiza 2–3 s después del banner "TU TURNO" / "TURNO DEL RIVAL", así que el inicio de cada Turno sale con ese retraso. Un Turno que se termina en menos de ~1 s podría verse en una sola muestra, o en ninguna. Mejora posible: detectar también el banner.
- En una derrota el juego no dice "DERROTA": muestra "FIN DE LA BATALLA" y después el encabezado "RESULTADO". "RESULTADO" se interpreta como Derrota (las Victorias dicen "VICTORIA", también cuando el Rival abandona). Luis lo confirmó en las tres Partidas que terminan en "RESULTADO" (41:34, 51:03 y 58:29 de `20-02-56.mp4`); en ninguna se rindió, así que todavía no sabemos cómo se ve una Rendición propia.
- Todas las Partidas de las muestras son Ranked y Rotation.
- La Rendición del Rival se ve ("Tu rival abandonó la partida." sobre la "VICTORIA"), pero este corte no la registra.
- `2026-10-22 20-02-56.mp4` contiene 8 Partidas; la primera empezó antes de la grabación.
