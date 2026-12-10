# Plantillas de la UI

Recortes en escala de grises de fotogramas 1920×1080 de `samples/grabaciones/` (OBS, cliente LatAm en español). Coordenadas `[y0:y1, x0:x1]` del fotograma completo:

| Archivo | Fotograma de origen | Recorte |
| --- | --- | --- |
| `banner_my_turn.png` ("TU TURNO") | `2026-10-22 16-52-10.mp4`, 97,5 s | `[450:540, 600:1320]` |
| `banner_opponent_turn.png` ("URNO DEL RIV", parte de "TURNO DEL RIVAL") | `2026-10-22 16-52-10.mp4`, 41 s | `[450:532, 420:1440]` |
| `turn_mine.png` ("Terminar turno") | `2026-10-22 16-52-10.mp4`, 70 s | `[440:525, 1655:1835]` |
| `turn_mine_replay.png` ("TU TURNO", botón de la repetición) | `samples/capturas/2026-12-08 22-01-44/00m46.06s.jpg` (repetición del cliente) | `[440:530, 1665:1830]` |
| `turn_opponent.png` ("Turno del rival") | `2026-10-22 16-52-10.mp4`, 85 s | `[440:530, 1660:1825]` |
| `mulligan_accept.png` ("Aceptar") | `2026-10-22 16-52-10.mp4`, 15 s | `[515:567, 1645:1812]` |
| `result_victory.png` ("VICTORIA") | `2026-10-22 16-52-10.mp4`, 230 s | `[30:160, 590:1315]` |
| `result_defeat.png` ("RESULTADO") | `2026-10-22 20-02-56.mp4`, 2500 s | `[50:150, 630:1295]` |
| `versus_labels.png` ("Rango Grupo PM", tu lado de la pantalla VS) | `samples/fixtures/vs/vs_2026-12-10_34m36.77s.jpg` | `[925:953, 580:800]` |

Son solo texto de la interfaz; no hay arte de Cartas. Si cambia la UI o el idioma del cliente, hay que volver a recortarlas.

## Campo (`field.py`)

Recortes en color, cada uno con una máscara (`*_mask.png`, blanco donde cuenta: el relleno y el borde dorado, sin el número):

| Archivo | Fotograma de origen | Recorte |
| --- | --- | --- |
| `badge_attack.png` (insignia azul de ataque) | `samples/capturas/2026-12-09 12-18-52/08m20.17s.jpg` | `[633:717, 966:1035]` |
| `badge_defense.png` (escudo rojo de defensa; a ×1,15 es el escudo del líder) | el mismo | `[383:467, 1110:1175]` |

Modelos de números (vecinos más cercanos sobre el histograma de gradientes del mapa de distancia de color al relleno). Se reconstruyen con `python -m ranktracker.vision.field <insignias> <lideres>`, cada carpeta con una subcarpeta por número:

| Archivo | Muestras |
| --- | --- |
| `badge_digits.npz` | 1155 números de insignias (1–9 y un 10, de `samples/fixtures/campo/digitos/`). Los de dos cifras se leen como desconocidos. |
| `leader_numbers.npz` | 599 escudos de líder (de `samples/fixtures/campo/lider/`). Aún sin muestras de 4 ni 9: se leen como desconocidos hasta agregarlas. |

El arte de las Cartas no vive aquí: `python -m ranktracker.vision.art` lo descarga del sitio LatAm a `backend/card_art/` (fuera de Git).
