# 07 — Revisión de Eventos dudosos en la app

**What to build:** En el detalle de una Partida, Luis ve cada Evento dudoso con su imagen y lo resuelve como Correcto, Corregido o No pasó. La resolución cambia lo registrado y queda guardada con la imagen como caso de test etiquetado.

**Blocked by:** 06 — Eventos dudosos y "Faltó algo"; Fase 1, 09 — Historial y edición de Partidas

**Status:** ready-for-agent

- [ ] **Correcto:** confirma lo que el detector creyó ver y, si había una Carta candidata, la registra.
- [ ] **Corregido:** Luis elige la Carta, el jugador o el Turno correctos, y se registra el evento corregido.
- [ ] **No pasó:** descarta el evento; la imagen queda como ejemplo de falso positivo.
- [ ] Al resolver el último pendiente, la Partida pasa a Completa, salvo que falten datos irrecuperables.
- [ ] **Historial:** muestra cuántos Eventos dudosos pendientes tiene cada Partida y permite filtrar las que tienen Revisión pendiente.
- [ ] **Exportación para tests:** un comando lleva las imágenes resueltas y sus etiquetas a `samples/fixtures/`, para sumarlas a los tests del detector.
