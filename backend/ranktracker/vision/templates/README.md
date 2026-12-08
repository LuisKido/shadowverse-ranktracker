# Plantillas de la UI

Recortes en escala de grises de fotogramas 1920×1080 de `samples/grabaciones/` (OBS, cliente LatAm en español). Coordenadas `[y0:y1, x0:x1]` del fotograma completo:

| Archivo | Fotograma de origen | Recorte |
| --- | --- | --- |
| `turn_mine.png` ("Terminar turno") | `2026-10-22 16-52-10.mp4`, 70 s | `[440:525, 1655:1835]` |
| `turn_opponent.png` ("Turno del rival") | `2026-10-22 16-52-10.mp4`, 85 s | `[440:530, 1660:1825]` |
| `mulligan_accept.png` ("Aceptar") | `2026-10-22 16-52-10.mp4`, 15 s | `[515:567, 1645:1812]` |
| `result_victory.png` ("VICTORIA") | `2026-10-22 16-52-10.mp4`, 230 s | `[30:160, 590:1315]` |
| `result_defeat.png` ("RESULTADO") | `2026-10-22 20-02-56.mp4`, 2500 s | `[50:150, 630:1295]` |

Son solo texto de la interfaz; no hay arte de Cartas. Si cambia la UI o el idioma del cliente, hay que volver a recortarlas.
