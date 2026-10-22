# 16 — Deuda técnica de la review de Fase 1

**What to build:** Limpiar lo que encontró la `/spec-review` del 2026-10-22 y quedó fuera del commit inicial. Ninguno de estos puntos cambia el comportamiento ni los datos. Se dejaron para no frenar la Fase 2.

**Blocked by:** None — can start immediately.

**Status:** needs-triage

## Ya corregido antes del commit inicial (referencia)

- El Orden de turno ya no viene preseleccionado: hay que elegirlo antes de empezar.
- Cualquier Carta se puede registrar. La grilla ofrece primero la Lista propia o el pool del Rival, y al buscar muestra "Otras Cartas", donde están las generadas de cualquier Clase. Con eso las advertencias se pueden provocar.
- Los atajos no actúan mientras se escribe en un campo de texto distinto del buscador de Cartas. Así Ctrl+Z en Etiquetas edita el texto.
- "Evolución ·" y "Superevolución ·" reemplazan a "Evo" y "Súper", que `CONTEXT.md` pide evitar.
- El backend devuelve `turns`, y el frontend ya no repite la alternancia de Turnos.

## Pendiente

### Estándares (criterio)

- [ ] `battle_format: int` del sitio LatAm se guarda en `deck_lists` y se expone en la API, junto a `Match.format = "rotation"`. Hay que unificar el Formato en un solo concepto de dominio y que la traducción del entero del sitio viva en `latam.py` (ADR 0002).
- [ ] Hay dos `DeckList` distintos: `latam.DeckList` (lo decodificado) y `decks.DeckList`. Renombrar el de LatAm, por ejemplo a `DecodedDeckList`. En `Decks.preview`, `deck = self._source.decode_deck(...)` es una Lista, no un Mazo.
- [ ] `matches.Warning` tapa el builtin `Warning` de Python: renombrar a `RecordWarning`.
- [ ] `DeckListOfDeck` no dice qué representa.
- [ ] `Match.result`, `record_status` y `MatchEvent.kind` son `str`, aunque ya existen los `Literal` `Result`, `RecordStatus` y `EventKind`.
- [ ] `Matches.update(**changes)` filtra las claves en tiempo de ejecución: pasar a parámetros explícitos.
- [ ] `Matches` revisa `deck_list.cards` en dos lugares (`_warnings` y `set_mulligan`): crear `DeckList.contains(card_id)`.
- [ ] Los defaults `"ranked"`/`"rotation"` están repetidos en `NewMatchBody` y `NewMatchDefaults`.
- [ ] En `catalog.py`, `select(*(cards.c[field.name] for field in fields(Card)))` aparece dos veces.

### Frontend (criterio)

- [ ] `describeError` está copiado en `DecksPanel.tsx` y exportado desde el componente `MatchScreen.tsx`, que importan `MatchRecorder`, `MulliganStep` y `OpponentTags`. Moverlo a un módulo de utilidades.
- [ ] El helper `run(...)` se repite en `DecksPanel` y `MatchRecorder`.
- [ ] El selector de Clase rival y `setOpponentClass` están en `MatchRecorder` y en `ClosePanel`.
- [ ] `0` como número mágico para "neutral" en el frontend.
- [ ] `MulliganStep` repite la regla de consistencia del Mulligan y `CardPicker` repite la normalización de búsqueda. Decidir si queda como ayuda de la UI o si la UI consulta al backend.

### Tests

- [ ] Hay helpers y constantes de Cartas repetidos entre archivos de test (`play()`, `PHILDAU`, `MAY`, `DRAGONCRAFT`…). Moverlos a `tests/matches.py` o a un módulo de constantes.
- [ ] En `tests/fakes/latam.py`, la elección entre el fixture válido y el inválido según el hash aparece dos veces.

### Spec (pendiente o a decidir)

- [ ] Mulligan con teclado (ticket 06): marcar Conservada/Devuelta y guardar solo se alcanzan con Tab. Evaluar atajos.
- [ ] Las advertencias junto al evento se pierden al recargar la página, porque el backend no las guarda. Decidir si se persisten.
- [ ] Editar la Clase rival, la nota y las Etiquetas de una Partida cerrada ya funciona, pero no tiene tests. Cubrirlo cuando llegue el ticket 09.

## Comments
