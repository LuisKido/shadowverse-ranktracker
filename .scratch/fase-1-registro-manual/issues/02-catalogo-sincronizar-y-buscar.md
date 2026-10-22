# 02 — Catálogo: sincronizar y buscar

**What to build:** En la pantalla Catálogo aprieto "Actualizar catálogo" y la app descarga todas las Cartas del servicio LatAm en español, incluidas las Cartas generadas (Hadas, Marionetas, etc.), y las guarda localmente. Después puedo buscar Cartas por nombre y ver su coste, Clase, tipo y si es generada. Si el sitio falla, la app sigue funcionando con lo que ya tenía guardado.

**Blocked by:** 01 — Esqueleto ejecutable

**Status:** ready-for-agent

- [x] Cliente real de la Fuente LatAm (ADR 0002). Llama a `CardList/cardList` con el header `Lang: es` y el parámetro que incluye tokens, y pagina con `offset` de 30 en 30. **Ojo:** las Cartas de cada página están en `sort_card_id_list` y sus datos en `card_details`. `cards` solo contiene las Cartas que tienen relacionadas, así que no sirve para paginar.
- [x] El cliente se prueba con las respuestas grabadas servidas por un transporte HTTP falso. Ningún test llama al sitio real.
- [x] La sincronización hace upsert por `card_id`, nunca borra Cartas existentes y guarda al menos: `card_id`, `base_card_id`, nombre, coste, ataque, vida, Clase (0 = neutral), tipo, set, rareza, `is_token`, `is_include_rotation` y el hash de imagen.
- [x] Con los fixtures grabados, el catálogo queda con 241 Cartas, de las cuales 43 son Cartas generadas.
- [x] La búsqueda no distingue mayúsculas ni tildes ("angel" encuentra "Ángel") y se puede filtrar por Clase, neutral y Cartas generadas.
- [x] Si la Fuente LatAm falla durante la sincronización, la API devuelve un error claro y el catálogo anterior queda intacto.
- [ ] Pantalla Catálogo con el botón "Actualizar catálogo" (muestra cuántas Cartas hay y cuándo fue la última actualización) y un buscador con resultados que muestran nombre, coste, Clase y una marca de Carta generada. **Parcial (camino mínimo, 2026-10-22):** hecho el botón con conteo y fecha; el buscador en pantalla queda pendiente (la búsqueda ya existe en la API).
