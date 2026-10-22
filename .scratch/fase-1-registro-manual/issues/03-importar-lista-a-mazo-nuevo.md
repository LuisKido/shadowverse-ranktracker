# 03 — Importar una Lista desde un link a un Mazo nuevo

**What to build:** Pego en la pantalla Mazos el link de mazo del Deck Portal LatAm y la app me muestra la Lista decodificada: las 40 Cartas con sus copias, costes y la Clase. La confirmo poniéndole nombre a un Mazo nuevo y queda guardada, lista para usar en una Partida.

**Blocked by:** 02 — Catálogo: sincronizar y buscar

**Status:** ready-for-agent

- [x] La extracción del hash desde el link (el parámetro `hash` de la URL) es una función pura, probada con links reales, incluido el link del mazo Swordcraft de la spec.
- [x] `decode_deck` de la Fuente LatAm llama a `DeckBuilder/deckHashDetail` y devuelve la Clase, el Formato y las copias por `card_id`. Un `result_code` distinto de 1 se convierte en un error de dominio "link inválido". Se prueba con los fixtures válido e inválido.
- [x] Importar tiene dos pasos en la API: el **preview** devuelve la Lista decodificada con los datos de cada Carta del catálogo, y la **confirmación** crea un Mazo nuevo (nombre y Clase) con esa Lista como su primera Lista, guardando el hash de origen y la fecha.
- [x] Con el fixture del mazo Swordcraft, el preview devuelve 40 Cartas de Clase 2, entre ellas Phildau, Guardia Leonino (10103110) ×2 y Amalia, Paladina Aceroluz (10123140) ×3.
- [x] Si la Lista trae una Carta que no está en el catálogo, se sincroniza el catálogo automáticamente antes de responder. Si aun así sigue faltando, error claro.
- [x] Un link inválido o que no corresponde a un mazo de 40 Cartas muestra un error claro en la interfaz.
- [ ] La pantalla Mazos lista los Mazos guardados con su Clase y deja ver la Lista actual de cada uno. **Parcial (camino mínimo, 2026-10-22):** lista Mazos con Clase y cantidad de Cartas; ver el detalle de la Lista actual queda pendiente.
