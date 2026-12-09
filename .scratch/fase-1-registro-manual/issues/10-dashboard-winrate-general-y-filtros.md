# 10 — Dashboard: winrate general y filtros

**What to build:** En la pantalla Dashboard veo mi winrate general por Clase rival y por Orden de turno, cada uno con su tamaño de muestra, su intervalo de confianza y una marca cuando la muestra es chica. Puedo filtrar por Orden de turno, Clase rival y Mazo o Lista. Las Partidas Inválidas no cuentan, y las Incompletas sí cuentan aquí.

**Blocked by:** 05 — Registro mínimo de una Partida (tracer bullet)

**Status:** ready-for-agent

- [ ] Endpoint de estadísticas de winrate general, agrupado por Clase rival y por Orden de turno. Cada grupo devuelve n, victorias, winrate y el intervalo de Wilson al 95 %.
- [ ] Muestra chica si n < 10, con el umbral como parámetro.
- [ ] Reglas de Estado de registro: las Partidas Inválidas se excluyen y las Incompletas y Completas se incluyen. Solo cuentan Partidas cerradas.
- [ ] Filtros comunes, reutilizables por las métricas siguientes: Orden de turno, Clase rival, Mazo o Lista, y Modo/Formato (por defecto Ranked/Rotation).
- [ ] Tests (Seam 1) que construyen escenarios de Partidas a través de la API y verifican las exclusiones por Estado de registro, los filtros, el intervalo de Wilson en casos conocidos y la marca de muestra chica.
- [ ] Interfaz: pantalla Dashboard con los filtros arriba y la tabla o gráfico de winrate con n, intervalo y marca de muestra chica. Antes de escribir los gráficos, cargar la skill `dataviz`.

## Comments

- 2026-12-09: hecho en buena parte (pedido de Luis: "estadísticas en vivo" = un Dashboard que se actualiza solo). `GET /api/stats/winrate` (módulo `stats.py`) devuelve el winrate general, por Clase rival y por Orden de turno, con n, victorias, intervalo de Wilson al 95 % y marca de muestra chica (`small_sample`, por defecto 10). Cuenta solo Partidas cerradas con Resultado y no Inválidas. Filtros: Orden de turno, Clase rival, Mazo o Lista, Modo y Formato (por defecto Ranked/Rotation). Pantalla Estadísticas: filtros arriba, el winrate general destacado y dos tablas con una barra por intervalo (punto = winrate, banda = IC 95 %, marca en 50 %); las muestras chicas se ven atenuadas. Se refresca sola cada 5 s. **Falta**: elegir Modo y Formato desde la interfaz (hoy fijos en Ranked/Rotation) y filtrar por Lista desde la interfaz.
