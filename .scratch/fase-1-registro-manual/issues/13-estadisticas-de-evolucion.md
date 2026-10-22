# 13 — Estadísticas de Evolución

**What to build:** En el Dashboard veo mi winrate según el Turno en que hice mi primera Evolución y según el Turno de mi primera Superevolución, incluyendo las Partidas en que no evolucioné, para afinar mi tempo.

**Blocked by:** 08 — Evolución y Superevolución; 10 — Dashboard: winrate general y filtros

**Status:** ready-for-agent

- [ ] Winrate agrupado por el Turno de la primera Evolución propia y, por separado, por el Turno de la primera Superevolución propia, con un grupo "no evolucionó" / "no superevolucionó".
- [ ] Solo cuentan Partidas Completas. Cada grupo lleva n, intervalo de Wilson y marca de muestra chica, y se respetan los filtros del ticket 10 (el Orden de turno es clave, porque cambia desde qué Turno se puede evolucionar).
- [ ] Tests (Seam 1) con escenarios construidos por la API.
- [ ] Interfaz: una vista de Evolución en el Dashboard.
