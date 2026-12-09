# 12 — Tablero en vivo: líderes, campo y posible jugada del Rival

**What to build:** Durante una Partida detectada, la pantalla Partida muestra un tablero de coach en lugar de la pantalla de corrección:

- la **vida de los dos líderes** y los **Seguidores** de cada lado, tal como los lee `live --campo`;
- **lo que el Rival suele jugar en su próximo Turno**, según tu historial contra su Clase;
- las **Cartas tuyas que se asocian con ganar en este Turno**, solo cuando la diferencia es notable.

La corrección ("Faltó una Carta", "Lo registrado") queda en un panel plegable "Corregir". Ver spec, "Decisiones › Tablero en vivo".

**Blocked by:** 10 — Mulligan en vivo (mismo camino de `live` → app en memoria); ticket 14 de la Fase 1 (Cartas del Rival por Turno)

**Status:** hecho; falta probarlo en una Partida real

## Decisiones (2026-12-09)

- **De Luis:** P3 (a), P4 (a), P5 (a), P6 (a) en la spec.
- **Por defecto, a revisar en la primera prueba:**
  - **Campo en vivo:** `live` lo manda con `PUT /api/live/field` cuando cambia (las mismas lecturas estables que imprime en la consola). La app lo guarda en memoria, junto a la Partida en curso, y lo borra al cerrarla.
  - **Lecturas dudosas:** un valor que no se pudo leer (por ejemplo, los líderes con 3, 4 o 9, o los números de dos cifras) se muestra como "?", nunca como un número inventado. Si el campo deja de llegar, se muestra el último con "hace n s".
  - **Clase del Rival:** la de la Partida. El grabador ya la deduce de la primera Carta de Clase que juega el Rival, y la que elijas en la app manda. Mientras no se conozca, el panel del Rival dice "Esperando la primera Carta del Rival".
  - **Posible jugada del Rival:**
    - Considera su **próximo Turno**: el actual si está jugando, o el siguiente.
    - Muestra hasta 5 Cartas que jugó en ese Turno en tus Partidas contra la Clase, filtradas por la Etiqueta del Rival si la Partida tiene una.
    - Por Carta muestra en qué porcentaje de esas Partidas la jugó en ese Turno, "x de n", y ▲▼ solo si es notable.
    - Marca las que ya jugó en esta Partida.
    - Con menos de 10 Partidas contra la Clase dice "Pocos datos" y muestra igual lo que hay.
  - **Tus Cartas en este Turno:** las Cartas de tu Lista con diferencia notable al jugarlas en tu Turno actual (o el próximo), según "Por Carta" (ticket 11 de la Fase 1). Solo las notables: con pocos datos el panel puede quedar vacío, y lo dice.

## Tareas

- [x] Backend: `PUT /api/live/field` y `GET /api/live/field` (en memoria; se borra al cerrar la Partida). Tests (Seam 1).
- [x] Backend: lo que el Rival jugó en el Turno n contra una Clase (y Etiqueta). Puede salir de `GET /api/stats/opponent-cards` con `opponent_class_id` y `opponent_tag`, o de un endpoint propio si hace falta "porcentaje de Partidas en ese Turno". Tests.
- [x] Live: `FieldWatcher` entrega cada campo estable a un callback, y `live` lo envía a la app cuando registra en ella. Tests del grabador.
- [x] Front: tablero en vivo para Partidas detectadas (líderes, campo, Rival, tus Cartas) y el panel plegable "Corregir". Tests de componente y de `MatchScreen`.
- [ ] Probar en una Partida real; Luis valida las lecturas.

## Hecho (2026-12-09)

- **Backend.**
  - `ranktracker/live_board.py`: `LiveField` guarda el campo en memoria, y `build_board` arma el tablero.
  - `PUT /api/live/field` y `GET /api/live/board`. El tablero es `null` sin Partida en curso.
  - El campo se borra al cerrar la Partida, **no al crearla**: `live` puede mandar el campo del primer Turno un instante antes de crear la Partida.
  - "Posible jugada" sale de `Stats.opponent_cards`, con la Clase y la primera Etiqueta del Rival de la Partida, en su Turno actual o el próximo. "Tus Cartas" sale de `Stats.cards` del Mazo de la Partida, solo las notables en tu Turno actual o el próximo.
- **Live.**
  - `FieldWatcher(publish=...)` entrega cada campo nuevo. Un nombre que llega después por el arte se publica en el siguiente fotograma, desde el hilo principal.
  - `AppRecorder.field()` envía cada cambio una vez.
  - Solo con `--campo`.
- **Front.**
  - `LiveBoardPanel`: líderes, campo con "?" donde no se leyó, "El Rival en su Turno n" (porcentaje, "x de n", ▼▲ notable, "Ya la jugó", "Pocos datos" con menos de 10 Partidas) y "Tú en tu Turno n".
  - "Faltó una Carta" quedó detrás del botón "Corregir".
  - Se probó en la app con un backend de prueba sobre una copia de la base.

## Ajustes tras la primera prueba (2026-12-09)

- **Campos por lado.** Tu Espadachín parecía del Rival: la fila de tu campo no tenía nombre visible y quedaba justo debajo de "Campo del Rival: vacío". Ahora cada lado es una columna con su líder arriba y sus Seguidores debajo ("Sin Seguidores" si no hay).
- **"Campo de hace n s" salía en falso.** `live` mandaba el campo solo cuando cambiaba, así que un campo quieto parecía viejo. Ahora `FieldWatcher` lo vuelve a publicar cada 5 s durante un Turno (`REPUBLISH_SECONDS`), y el grabador manda cada campo que recibe. El aviso solo aparece si de verdad dejó de llegar (más de 10 s).
- **"Tu mano en tu Turno n" (reemplaza "Tus Cartas notables").** Luis pidió ver los stats de las Cartas de su mano para el Turno.
  - **"Sabes que tienes":** la mano tras el Mulligan (conservadas + reemplazos), más las Cartas que te llegaron por efectos (`card_added`), menos las que jugaste. Los robos normales todavía no se detectan (ticket 14); el panel lo dice. Sin Mulligan registrado, solo se ven las que llegaron por efectos, y también lo dice.
  - **"Puede que la hayas robado":** el resto de tu Lista con coste ≤ PP (tu Turno, hasta 10) y copias sin jugar, ordenado por winrate ajustado.
  - **Veredicto por Carta:** "Juégala", "Mejor guárdala", "Da igual" o "Sin datos claros", según tu winrate al jugarla en ese Turno contra el de tus Partidas con Mazos que la llevan. Es la misma regla que el Mulligan (`leaning`): firme con diferencia notable, y "tendencia" con menos de 20 Partidas si el ajustado igual se separa 5 puntos.
  - Igual que el Mulligan en vivo, cuenta **todos tus Mazos** con esa Carta.
- **Sinciro "jugada" en tu Turno 4 (imposible: cuesta 6).** El juego muestra a Sinciro en grande cuando se usa su Fusión (Luis), y el detector lo leía como jugada: había 40 jugadas tuyas de Sinciro en 14 Partidas, hasta 3 por Turno, y también del Rival en espejos.
  - **Regla de PP** (`ranktracker/play_points.py`): una jugada que cuesta más que los PP de ese Turno (el Turno, hasta 10, +1 si ese jugador va Segundo) es dudosa. No cuenta en "Por Carta", ni en las Cartas del Rival, ni en el tablero; tampoco saca la Carta de tu mano conocida. En "Lo registrado" sale con ⚠ y borde punteado, con el porqué, para quitarla con ✕.
  - **Limpieza:** se borraron las 12 jugadas de Sinciro imposibles por coste. El respaldo está en `samples/respaldos/ranktracker-antes-de-borrar-sinciro-imposibles-20261209.db`.
  - **Pendiente:** quedan 48 jugadas de Sinciro pagables (35 tuyas en 12 Partidas, 19 de ellas en Turnos con 2 o más). Muchas serán Fusiones. Para distinguirlas hace falta ver la pantalla de una Fusión (tecla G) o cruzar con el campo: una jugada real de Sinciro deja un Seguidor 5/6.
- **PP extra al ir Segundo:** "Puede que la hayas robado" cuenta el PP extra, y el título dice "n PP + 1 extra". Por confirmar con Luis: si el PP extra tiene límite de Turnos o de usos.
