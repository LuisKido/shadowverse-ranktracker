# 32 — El Rival desde la pantalla VS: nombre y PM, e historial contra él

**What to build:** `live` lee la pantalla VS que aparece al encontrar Partida. Guarda en la Partida el **nombre de jugador** y los **PM** del Rival, y también **tus PM**. En el tablero en vivo se ve contra quién juegas y cómo te fue antes contra él: "Kennn · 8279 PM · ya jugaste 3 veces: 2–1".

El rango y el grupo, que son íconos, van en el ticket 33.

**Blocked by:** —

**Status:** hecho; falta probarlo en una Partida real (reiniciar `live` para que cargue el lector)

## Pedido de Luis (2026-12-10)

> "Hay que agregar ticket para que guardemos a los oponentes su nombre y rango al momento de jugar contra ellos; aparece una pantalla al momento de encontrar la Partida."

## Lo que muestra la pantalla

Captura de referencia: `samples/fixtures/vs/vs_2026-12-10_34m36.77s.jpg` (1920×1080, fuera de Git). La pantalla dura unos 2 s, entre "Entrando a la batalla" (`vs_entrada_…`) y el tablero. Tú a la izquierda, el Rival a la derecha, de forma simétrica:

| Dato | Tú (ejemplo) | Rival (ejemplo) | Cómo se ve |
|---|---|---|---|
| Clase | Dimensional | Rúnico | Texto grande e ícono de Clase, y≈745 |
| Líder | Dreizehn | Daria | Texto chico bajo la Clase, y≈790 |
| Nombre de jugador | Kido | Kennn | Texto, y≈888 |
| Título | Conquistador del Infinito | Portadora de tormentas | Texto sobre una placa decorada |
| PM | 15911 | 8279 | Número, y≈985 |
| Grupo | (ícono) | (ícono) | Solo ícono (ticket 33) |
| Rango | (ícono) | (ícono) | Solo ícono (ticket 33) |

La pantalla de búsqueda ("Emparejando··· 00:17 Cancelar", arriba a la derecha) quedó en `buscando_…`: sirve para el ticket 22.

## Decisiones (triadas con Luis, 2026-12-10)

1. **El Rival se identifica por su nombre de jugador.** Mismo nombre, mismo Rival. Si dos jugadores comparten nombre, su historial se mezcla: es raro y aceptable en un tracker personal. La clave se normaliza igual que las etiquetas del Rival (sin distinguir mayúsculas ni espacios de los bordes).
2. **Se guarda:** el nombre y los PM del Rival, y tus PM, en la Partida. Los PM cambian de una Partida a otra, por eso van en la Partida y no en el Rival.
3. **No se guardan por ahora** la Clase, el líder ni el título de la pantalla VS. La Clase del Rival se sigue deduciendo de su primera Carta, como hoy.
4. **Solo en el tablero en vivo:** el nombre y los PM del Rival, y tu historial contra él (Partidas, victorias y derrotas). El Historial y Estadísticas quedan para después.
5. **Pantalla VS no vista** (por ejemplo, `live` arrancó tarde): los campos quedan vacíos y el tablero no muestra la línea del Rival.
6. **Lectura:** OCR, como el de las Cartas, en regiones fijas de la pantalla a 1920×1080. La pantalla VS se reconoce por su propia plantilla: las etiquetas "Rango Grupo PM" de tu lado (el arte del centro cambia con las Clases).

## Criterios de aceptación

- [x] `vision/versus.py` reconoce la pantalla VS (test con `vs_…` y con fotogramas que no lo son). La plantilla da 0,96–1,00 en la pantalla VS y 0,26 como mucho en los otros 483 fotogramas de las capturas.
- [x] `live` lee el nombre y los PM de los dos lados (test sobre la captura de referencia: Kido 15911, Kennn 8279). Lo que un fotograma no lee lo completan los siguientes de la misma pantalla.
- [x] La Partida guarda `opponent_name`, `opponent_points` y `my_points` (migración 0014 y API). `live` los envía al crear la Partida, solo si vio la pantalla VS hasta 60 s antes del Mulligan; si no, es de otra Partida.
- [x] `GET /api/live/board` da `rival`: el nombre y los PM del Rival, tus PM y tus victorias y derrotas contra él en Partidas cerradas, sin contar las Inválidas (Seam 1).
- [x] El tablero muestra la línea del Rival ("Ya jugaste 3 veces contra Kennn: 2–1" / "Primera vez contra Kennn"); tests de vitest.

## Comments

- 2026-12-10: triado con Luis. Se separó el rango y el grupo (íconos) al ticket 33.
