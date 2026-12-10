# 23 — Miniatura del arte de las Cartas en el front

**What to build:** Una miniatura a color del arte de cada Carta junto a su nombre en el front, para reconocerla de un vistazo durante la Partida.

**Blocked by:** —

**Status:** hecho en la rama `card-art-thumbnails`; falta unirlo a `main`

## Pedido de Luis (2026-12-09)

> "Me gustaría que saliera una miniatura del arte en el front."

## Decisiones

- **Fuente:** la imagen de la Carta del sitio LatAm (ADR 0002), la misma que baja el detector: `/uploads/card_image/es419/card/{hash}.png`, 530×687.
  - El arte que guarda el detector en `backend/card_art/` no sirve: está en gris y a un cuarto de tamaño.
- **Miniatura:**
  - se recorta la parte de arriba del arte, sin coste, nombre ni insignias;
  - se reduce a ~120 px de ancho y se guarda como JPEG en `backend/card_thumbs/`, fuera de Git.
  - Se baja la primera vez que alguien la pide; después sale del disco.
- **API:** `GET /api/cards/{card_id}/art` devuelve `image/jpeg` con caché larga del navegador.
  - Carta desconocida → 404.
  - Sitio caído → 502, como el resto de la API.
- **Front:** un componente `CardArt` (`<img loading="lazy">`). Si la imagen falla, deja un hueco vacío del mismo tamaño, para que las listas no se desarmen. Va en:
  - el Mulligan en vivo;
  - Tu Mazo;
  - tu mano en el tablero;
  - el registro de Turnos.

## Criterios de aceptación

- [x] Tests de backend (`tests/test_card_art_api.py`):
  - devuelve un JPEG de la Carta;
  - la segunda vez no vuelve a pedirla al sitio;
  - Carta desconocida → 404;
  - sitio caído → 502.
- [x] Tests de vitest: `CardArt` y las cuatro vistas muestran la miniatura de cada Carta.
- [x] Verificado en el navegador con un backend de prueba (8001) y el front de la rama (5175), sobre una copia de la base.

## Hecho (2026-12-09)

- `backend/ranktracker/card_thumbs.py` (`CardThumbnails`) y la ruta `GET /api/cards/{card_id}/art` en `app.py`. `LatamSource` suma `fetch_card_image`.
- `frontend/src/CardArt.tsx`, usado en:
  - el Mulligan en vivo;
  - tu mano y las jugadas del Rival en el tablero;
  - Tu Mazo;
  - el registro de Turnos.
- `.live-list li` sumó una columna para la miniatura.
- La primera vez que se ve cada Carta, el backend baja su imagen del sitio (~1 s); después la lee de `backend/card_thumbs/`.

## Ajustes tras usarlo (2026-12-09)

- **Recorte corregido.** El primer recorte (y 60–440) tomaba el coste y la franja del nombre, y la miniatura se veía como una Carta aplastada.
  - Ahora toma solo el arte: y 155–455, x 95–455, proporción 6:5, mostrado a la misma proporción.
  - `THUMB_VERSION` = 2 en el nombre del archivo y `?v=2` en la URL, para que ni el disco ni el navegador muestren las viejas.
- **Mulligan en vivo compacto** (pedido de Luis: menos texto, más símbolos), según la maqueta que aprobó:
  - por orden de Turno, un símbolo (✓ quédatela, ↺ devuélvela, = da igual, ? faltan datos), con borde punteado si es tendencia;
  - "ganadas de jugadas · %" y una barra de cuántas Partidas faltan para llegar a 20;
  - las frases pasan al tooltip;
  - se quitó el resumen "Mulligan sugerido";
  - la cabecera de cada columna dice cuánto ganas yendo Primero o Segundo.
