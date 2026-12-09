# 14 — Estadísticas del Rival y filtro por Etiqueta del Rival

**What to build:** En el Dashboard veo qué Cartas del Rival aparecen más según su Clase, para anticipar lo que voy a enfrentar. Además, todas las estadísticas se pueden filtrar por Etiqueta del Rival (por ejemplo, solo contra "Dragon rampa").

**Blocked by:** 07 — Turnos del Rival y Etiquetas del Rival; 10 — Dashboard: winrate general y filtros

**Status:** hecho (con la ampliación del coach, 2026-12-09); queda pendiente la referencia del meta

- [x] Cartas del Rival más vistas por Clase rival, contadas como número de Partidas en que aparecieron (no como número de veces jugadas), con el total de Partidas contra esa Clase como referencia.
- [x] Cuentan las Partidas Completas e Incompletas (registrar lo del Rival es opcional) y se excluyen las Inválidas.
- [x] El filtro por Etiqueta del Rival se agrega a los filtros comunes y lo respetan todas las métricas existentes.
- [x] Tests (Seam 1) para el conteo por Partida y para el filtro por Etiqueta del Rival.
- [x] Interfaz: una vista "Rival" en el Dashboard y el selector de Etiqueta del Rival en los filtros.

## Ideas de Tieralis (2026-12-09)

- [x] **Matchups por Etiqueta del Rival** (el arquetipo, por ejemplo "Dragon rampa"), no solo por Clase: mi winrate contra cada una, ordenadas por número de Partidas.
- [x] **"Provisional" con poca muestra:** Tieralis solo publica una combinación con al menos 5 Partidas, y la marca "provisional" (暫定) si tiene menos de 20. Con un solo jugador, aquí el criterio es solo el número de Partidas, junto al intervalo de Wilson.
- **Referencia del meta (pendiente de decidir):** su página pública de Tier publica, cada hora, el winrate y los matchups por arquetipo y el Mulligan por Carta, con los mismos `card_id` que nuestro catálogo. Es el meta del servidor japonés, no el de LatAm, y es un sitio de terceros: antes de consumirlo automáticamente hay que revisar sus condiciones y decidir si vale la pena.

## Ampliación: el coach con las Cartas del Rival (2026-12-09, Luis)

Luis quiere saber, igual que con sus Cartas, cómo le va cuando el Rival juega cierta Carta y en qué Turno la juega. Así se anticipa lo que viene y se ve qué Cartas del Rival le cuestan Partidas.

- [x] **Por Clase rival, cada Carta del Rival:**
  - en cuántas Partidas apareció y qué porcentaje de las Partidas contra esa Clase es;
  - mi winrate en esas Partidas, comparado con mi winrate contra esa Clase: ▲▼, notable con la regla de 5 puntos y 20 Partidas, y ajustado con el prior de 10 Partidas;
  - el desglose por Turno del Rival (su Turno 3 es 3), con mi winrate cuando la jugó en ese Turno.
- [x] **Qué cuenta:** solo Cartas jugadas por el Rival (`card_play`), incluidas las generadas. Una Carta jugada varias veces en una Partida cuenta una vez, y una vez por Turno en el desglose.
- [x] **Matchups por Etiqueta del Rival** (la idea de Tieralis de arriba): mi winrate contra cada Etiqueta, en el winrate general, ordenadas por número de Partidas. Las Partidas sin Etiqueta no aparecen ahí.
- [x] **Filtro por Etiqueta del Rival:** se compara sin distinguir mayúsculas, como las Etiquetas, y lo respetan todas las estadísticas.

## Hecho (2026-12-09)

- **API.**
  - `GET /api/stats/opponent-cards` agrupa por Clase rival, empezando por la más enfrentada. Por Carta devuelve `seen` (mi winrate cuando la jugó), `seen_rate`, `versus` (contra mi winrate frente a la Clase) y `by_turn` por Turno del Rival.
  - `GET /api/stats/winrate` suma `by_opponent_tag`.
  - Todas las estadísticas aceptan `opponent_tag`. Los filtros comunes viven ahora en una sola dependencia, `stats_filters`, en `app.py`.
- **"Provisional":** se resuelve con la marca "Muestra chica" (menos de 10 Partidas) y la regla de "notable" (20 Partidas). No hay umbral aparte.
- **Pantalla.** Estadísticas suma:
  - el filtro "Etiqueta del Rival", con las Etiquetas ya usadas;
  - la tabla "Por Etiqueta del Rival", que aparece solo si hay Partidas con Etiqueta;
  - la sección "Cartas del Rival", con una tabla por Clase: Apareció, Tu winrate (▲▼) y T1…T10 coloreados alrededor de mi winrate contra esa Clase.
- **Pendiente:** la referencia del meta de Tieralis sigue sin decidir.
