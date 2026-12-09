# 22 — "Buscando Partida / Esperando el Mulligan" y Mazo deducido del Mulligan

**What to build:** Antes de que exista la Partida, que el front muestre en qué está `live`. Que además elija sola la Lista con la que se registra la Partida, sin depender de la que quedó elegida en la app.

**Blocked by:** —

**Status:** needs-triage

## Pedido de Luis (2026-12-09)

> "Que cuando esté buscando partida detecte el mazo automático y que aparezca buscando partida o esperando detectar el mulligan."

## Hoy

- Sin Partida en curso, el front muestra "Todavía no hay una Partida detectada" (`MatchScreen.tsx`, `waiting-for-match`), corra o no `live`.
- `live` registra la Partida con la Lista de `/api/matches/defaults`, o con la de `--mazo`, sin mirar las Cartas.
- `live` no reconoce la pantalla de "Buscando Partida": no hay plantilla en `screen.py`.

## Propuesta

1. **Estado de `live` en la app:** `live` informa cada pocos segundos su estado (`PUT /api/live/status`: corriendo, pantalla actual, hora), y el front lo muestra:
   - `live` no responde → "La detección no está corriendo".
   - corriendo, sin Partida → "Esperando el Mulligan…".
   - Mulligan visto → "Mulligan detectado", con las 4 Cartas (ya existe el panel de Mulligan en vivo).
   - "Buscando Partida": requiere una plantilla nueva. Luis manda una captura con G mientras busca cola.
2. **Mazo deducido del Mulligan:** con las 4 Cartas repartidas, elegir la Lista de Luis que las contiene a todas. Si hay varias, la usada más recientemente; si no hay ninguna, la de `/api/matches/defaults`. El front muestra qué Lista eligió y deja cambiarla.

## A decidir

- Si hay empate entre Listas, ¿preguntar en el front o elegir la más reciente sin preguntar?
- ¿Se usa solo en ranked o en todos los modos?
- **`--campo` por defecto en `live`:** el tablero y la Fusión dependen del campo, y es fácil olvidarlo.

## Criterios de aceptación

- [ ] Tests de backend: elegir la Lista según el Mulligan (una coincide, varias, ninguna).
- [ ] Tests de vitest de los estados de espera.
- [ ] Verificado con un `live` real buscando cola.
