# 12 — Estadísticas de Mulligan

**What to build:** En el Dashboard veo, para cada Carta, cuántas veces me llegó en la Mano inicial, con qué frecuencia la Conservo y cuál es mi winrate cuando la Conservo y cuando la Devuelvo, para mejorar mis Mulligans.

**Blocked by:** 06 — Mulligan; 10 — Dashboard: winrate general y filtros

**Status:** hecho (2026-12-09), salvo "El Mulligan en el momento", que queda para la Fase 2

- [x] Por Carta: apariciones en la Mano inicial, tasa de Conservada, y winrate de Conservada y de Devuelta (cada uno con n, intervalo de Wilson y marca de muestra chica).
- [x] Solo cuentan Partidas Completas con Mulligan registrado. Se agrupa por `base_card_id` y se respetan los filtros del ticket 10, sobre todo el Orden de turno.
- [x] Tests (Seam 1) con escenarios de Mulligan construidos por la API.
- [x] Interfaz: una vista de Mulligan en el Dashboard.

## Ideas de Tieralis (2026-12-09)

Tieralis (tieralis.com) es una app no oficial que hace un seguimiento parecido en el cliente de Steam. Luis pidió anotar lo que vale la pena tomar de ella:

- [x] **Winrate con la Carta en la mano después del Mulligan.** Se suma al de Conservada y Devuelta: cuenta las Partidas en que la Carta quedó en la mano, se haya conservado o llegado al cambiar otra. Es la medida que más usa Tieralis ("マリガン勝率"). Ya registramos la mano final del Mulligan, así que es solo cálculo.
- [x] **Comparación con el winrate del Mazo.** Cada winrate de Carta se muestra con ▲ o ▼ frente al winrate del Mazo en las mismas Partidas. Se resalta solo con una diferencia de 5 puntos o más y al menos 20 Partidas. Combina con el intervalo de Wilson y la marca de muestra chica que ya pide este ticket.
- [ ] **El Mulligan en el momento (Fase 2):** cuando `live` detecta la Mano inicial, muestra junto a cada Carta repartida tu winrate con ella y sin ella, en la consola o en la app. Tieralis lo dibuja sobre el juego, pero nosotros no usamos superposiciones (ADR 0001). Es el primer paso de la app como "coach".

## Hecho (2026-12-09)

- `GET /api/stats/mulligan` (`Stats.mulligan`) acepta los mismos filtros que las demás estadísticas. Devuelve las Partidas contadas (cerradas, Completas y con Mulligan) y, por Carta (agrupada por `base_card_id`):
  - veces en la Mano inicial (`dealt`), veces conservada y tasa de conservación;
  - winrate conservada y devuelta;
  - winrate en la mano y sin ella;
  - winrate del Mazo (las Partidas con una Lista que la lleva);
  - `vs_deck` (above/below/even) y `notable` (5 puntos o más y al menos 20 Partidas).
- La unidad es Partida–Carta: dos copias en la misma Mano inicial cuentan una vez, y basta conservar una para contar como Conservada.
- En el Dashboard, una tabla "Mulligan" bajo la de Cartas. Muestra la flecha ▲▼ y el número siempre; el color solo marca las diferencias notables, y las muestras chicas se atenúan.
- Tests: `backend/tests/test_mulligan_stats_api.py`, `frontend/src/MulliganStatsTable.test.tsx` y un caso en `StatsPanel.test.tsx`.
