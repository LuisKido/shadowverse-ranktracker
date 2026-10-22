# 09 — Historial y edición de Partidas

**What to build:** En la pantalla Historial veo todas mis Partidas con fecha, Mazo, Clase rival, Orden de turno, Resultado y Estado de registro. Abro una y veo su Mulligan y todos sus Turnos. Puedo corregir errores: agregar o borrar eventos en cualquier Turno (también en Turnos anteriores de la Partida en curso), cambiar el Estado de registro (por ejemplo, marcarla Inválida), editar sus datos o borrarla.

**Blocked by:** 05 — Registro mínimo de una Partida (tracer bullet)

**Status:** ready-for-agent

- [ ] La API lista las Partidas con sus datos resumidos, ordenadas de la más reciente a la más antigua.
- [ ] El detalle de una Partida devuelve sus datos, el Mulligan (si existe) y los eventos agrupados por jugador y Turno.
- [ ] Se pueden agregar y borrar eventos en un Turno concreto, tanto de la Partida en curso como de una cerrada. Si el evento es nuevo, la hora de registro es la del momento de la edición.
- [ ] Se pueden editar los datos de una Partida cerrada: Resultado, Rendición, Clase rival, Etiquetas del Rival, Estado de registro y nota.
- [ ] Borrar una Partida elimina también su Mulligan y sus eventos.
- [ ] Interfaz: pantalla Historial con la lista y el detalle de cada Partida, con la edición de eventos y de datos y un borrado con confirmación. Desde el Registro de Partida se puede saltar a un Turno anterior de la Partida en curso para corregirlo.
