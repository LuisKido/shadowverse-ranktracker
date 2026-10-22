# 11 — Estadísticas por Carta y Turno

**What to build:** En el Dashboard veo, para cada una de mis Cartas, el winrate según el Turno en que la jugué, y la comparación entre el winrate de las Partidas en que la jugué y el de las Partidas en que estaba en mi Lista y no la jugué. Así sé en qué Turno rinde cada Carta y cuánto pesa en mis Partidas.

**Blocked by:** 10 — Dashboard: winrate general y filtros

**Status:** ready-for-agent

- [ ] Winrate por Carta × Turno jugado (solo Cartas jugadas propias). La unidad es la combinación Partida–Carta–Turno: 2 copias en el mismo Turno cuentan una vez.
- [ ] Jugada vs. no jugada: para cada Carta, compara las Partidas en que se jugó al menos una vez con las Partidas en que estaba en la Lista y no se jugó.
- [ ] Solo cuentan Partidas Completas. Las Incompletas y las Inválidas se excluyen.
- [ ] Las Cartas se agrupan por `base_card_id`, así que una reimpresión cuenta como la misma Carta.
- [ ] Cada winrate lleva n, victorias, intervalo de Wilson y la marca de muestra chica, y respeta los filtros del ticket 10.
- [ ] Tests (Seam 1) que cubren la unidad Partida–Carta–Turno, la exclusión de Incompletas, la agrupación por `base_card_id` y la comparación jugada vs. no jugada.
- [ ] Interfaz: una vista por Carta (tabla o heatmap de Carta × Turno) con las muestras chicas atenuadas.
