# 08 — Validación del flujo completo con las grabaciones

**What to build:** Probar el registro automático de punta a punta (03 a 07) con las grabaciones, sin ensuciar las estadísticas reales.

**Blocked by:** 07 — Revisión de Eventos dudosos en la app

**Status:** ready-for-human

- [ ] **Base de prueba:** la grabación corta más 2 o 3 Partidas del video largo, elegidas por minuto de inicio, procesadas con `live --video`. Luis revisa en la app las Partidas y sus Eventos dudosos.
- [ ] **Base real:** solo la grabación corta, que Luis ya revisó.
- [ ] Anotar en la spec la precisión observada: Turnos, Cartas jugadas, Eventos dudosos por Partida y falsos positivos.
