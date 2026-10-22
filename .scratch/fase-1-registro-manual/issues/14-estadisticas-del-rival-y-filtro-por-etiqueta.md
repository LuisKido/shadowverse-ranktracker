# 14 — Estadísticas del Rival y filtro por Etiqueta del Rival

**What to build:** En el Dashboard veo qué Cartas del Rival aparecen más según su Clase, para anticipar lo que voy a enfrentar. Además, todas las estadísticas se pueden filtrar por Etiqueta del Rival (por ejemplo, solo contra "Dragon rampa").

**Blocked by:** 07 — Turnos del Rival y Etiquetas del Rival; 10 — Dashboard: winrate general y filtros

**Status:** ready-for-agent

- [ ] Cartas del Rival más vistas por Clase rival, contadas como número de Partidas en que aparecieron (no como número de veces jugadas), con el total de Partidas contra esa Clase como referencia.
- [ ] Cuentan las Partidas Completas e Incompletas (registrar lo del Rival es opcional) y se excluyen las Inválidas.
- [ ] El filtro por Etiqueta del Rival se agrega a los filtros comunes y lo respetan todas las métricas existentes.
- [ ] Tests (Seam 1) para el conteo por Partida y para el filtro por Etiqueta del Rival.
- [ ] Interfaz: una vista "Rival" en el Dashboard y el selector de Etiqueta del Rival en los filtros.
