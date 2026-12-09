# 09 — Historial y edición de Partidas

**What to build:** En la pantalla Historial veo todas mis Partidas con fecha, Mazo, Clase rival, Orden de turno, Resultado y Estado de registro. Abro una y veo su Mulligan y todos sus Turnos. Puedo corregir errores: agregar o borrar eventos en cualquier Turno (también en Turnos anteriores de la Partida en curso), cambiar el Estado de registro (por ejemplo, marcarla Inválida), editar sus datos o borrarla.

**Blocked by:** 05 — Registro mínimo de una Partida (tracer bullet)

**Status:** ready-for-agent

- [ ] La API lista las Partidas con sus datos resumidos, ordenadas de la más reciente a la más antigua.
- [ ] El detalle de una Partida devuelve sus datos, el Mulligan (si existe) y los eventos agrupados por jugador y Turno.
- [ ] Se pueden agregar y borrar eventos en un Turno concreto, tanto de la Partida en curso como de una cerrada. Si el evento es nuevo, la hora de registro es la del momento de la edición.
- [ ] Se pueden editar los datos de una Partida cerrada: Resultado, Rendición, Clase rival, Etiquetas del Rival, Estado de registro y nota.
- [ ] Borrar una Partida elimina también su Mulligan y sus eventos.
- [ ] El historial distingue las Partidas detectadas (Fase 2) de las registradas a mano, y las dos se editan igual.
- [ ] Interfaz: pantalla Historial con la lista y el detalle de cada Partida, con la edición de eventos y de datos y un borrado con confirmación. Desde el Registro de Partida se puede saltar a un Turno anterior de la Partida en curso para corregirlo.

## Comments

- 2026-12-08: con la Fase 2, este ticket pasa a ser el camino para corregir las Partidas detectadas (orden 03 de la Fase 2 → 09 → 10 → 11). La Revisión de Eventos dudosos se construye encima, en el ticket 07 de la Fase 2.

- 2026-12-09: primera parte hecha (pedido de Luis: "ver y borrar"). API: `GET /api/matches` (resumen, de la más reciente a la más antigua), `GET /api/matches/{id}` y `DELETE /api/matches/{id}` (borra eventos, Mulligan y Etiquetas; también la Partida en curso). Pantalla Historial: tabla con fecha, Mazo, Clase rival, Orden, Resultado, Estado y origen (detectada o manual), que se refresca sola cada 5 s; el detalle muestra el Mulligan y los Turnos, y permite borrar con confirmación. **Falta**: editar Partidas cerradas (eventos en cualquier Turno, Resultado, Clase, Estado, nota) y saltar a un Turno anterior desde el Registro.
