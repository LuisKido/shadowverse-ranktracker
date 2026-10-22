# 12 — Estadísticas de Mulligan

**What to build:** En el Dashboard veo, para cada Carta, cuántas veces me llegó en la Mano inicial, con qué frecuencia la Conservo y cuál es mi winrate cuando la Conservo y cuando la Devuelvo, para mejorar mis Mulligans.

**Blocked by:** 06 — Mulligan; 10 — Dashboard: winrate general y filtros

**Status:** ready-for-agent

- [ ] Por Carta: apariciones en la Mano inicial, tasa de Conservada, y winrate de Conservada y de Devuelta (cada uno con n, intervalo de Wilson y marca de muestra chica).
- [ ] Solo cuentan Partidas Completas con Mulligan registrado. Se agrupa por `base_card_id` y se respetan los filtros del ticket 10, sobre todo el Orden de turno.
- [ ] Tests (Seam 1) con escenarios de Mulligan construidos por la API.
- [ ] Interfaz: una vista de Mulligan en el Dashboard.
