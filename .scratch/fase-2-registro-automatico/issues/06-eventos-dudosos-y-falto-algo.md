# 06 — Eventos dudosos y "Faltó algo"

**What to build:** El detector registra lo que no puede asegurar como Evento dudoso, con su imagen cuando la hay. Luis puede marcar en la app, o con la tecla G en la consola, que algo se escapó. Ver `spec.md`, "Decisiones › Revisión".

**Blocked by:** 03 — Registrar en la app la Partida detectada en vivo

**Status:** ready-for-agent

- [ ] **Modelo:** Evento dudoso con tipo, Partida, jugador y Turno (si aplica), lo que el detector creyó ver (texto leído, Carta candidata), rutas de imagen y una resolución pendiente. Migración nueva y endpoints para crearlos y listarlos.
- [ ] **Los 5 tipos de la spec:** Carta jugada sin nombre reconocido, Carta de la Mano inicial ilegible, Clase del Rival ilegible o en conflicto (con imagen); Turnos que no cuadran, y mulligan o Resultado no vistos (sin imagen). También cuentan los rechazos de la API del ticket 03, como una Carta propia que no está en la Lista.
- [ ] **Imágenes:** se guardan fuera de Git (por ejemplo `samples/revision/<partida>/`) y el backend las sirve a la app.
- [ ] **"Faltó algo":** desde la app sobre la Partida en curso, y con la tecla G de `live`. Crea un Evento dudoso con las imágenes de los últimos 30 segundos.
- [ ] **Estado de registro:** la Partida detectada queda Incompleta mientras tenga Eventos dudosos sin resolver.
- [ ] **Registro de efectos como confirmación (tipo 6):** leer las entradas de abajo a la izquierda (nombre de la Carta en ~25 px sobre una barra azul o roja, y su texto debajo; la entrada más reciente queda abajo, a y ≈ 685 en 1920×1080). Una entrada cuenta una vez aunque se vea muchos segundos. El color de la barra dice el jugador. Si la Carta no está entre las jugadas detectadas de ese jugador en ese Turno, se crea un Evento dudoso con la imagen. Antes de implementarlo, hacen falta capturas (tecla G) de una Última Voluntad y de un efecto al evolucionar, para ver cómo se distinguen de una jugada.
  - Capturas de referencia: `samples/capturas/2026-12-08 22-25-22` (Odin, 03:38: "Odin, Destino Crepuscular" a (62, 686), 25 px) y `2026-12-08 22-02-59` (Amelia y Valse del Rival, 02:09).
- [ ] **Hoy se descarta en silencio:** las cabeceras leídas sin coincidencia en el catálogo. El lector de Cartas tiene que devolverlas como "vista pero no reconocida".

**Ya existe (adelantado del ticket 07, a pedido de Luis tras la primera Partida en vivo):** la Partida detectada tiene su propia pantalla, sin "Siguiente turno" ni "Deshacer". Desde ahí se puede agregar una Carta que faltó en cualquier Turno ya alcanzado (`POST /events` con `turn`) y quitar con ✕ un evento que no pasó (`DELETE /events/{id}`). Falta el botón "Faltó algo" que guarda imágenes: necesita que la app le avise a `live`.

## Nota (2026-12-09): la Fusión de Sinciro se lee como jugada

El juego muestra a Sinciro, Heredero de la Usurpación en grande cuando se usa su Fusión, y el lector de Cartas lo toma por una jugada (ver ticket 12, "Ajustes tras la primera prueba"). Hoy solo se descartan las imposibles por coste (`play_points.py`). Para el resto hace falta una captura con G de una Fusión, para ver qué la distingue de una jugada, o cruzar con el campo (una jugada de Seguidor deja uno nuevo con sus stats).
