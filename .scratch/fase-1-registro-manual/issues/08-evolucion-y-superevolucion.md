# 08 — Evolución y Superevolución

**What to build:** En cualquier Turno, mío o del Rival, registro una Evolución o una Superevolución indicando el Seguidor objetivo, con atajos de teclado que cambian el tipo de evento antes de elegir la Carta.

**Blocked by:** 07 — Turnos del Rival y Etiquetas del Rival

**Status:** done

**Done:** 9630843

- [x] Un evento de Turno puede ser Carta jugada, Evolución o Superevolución. En la Evolución y la Superevolución, la Carta es el Seguidor objetivo. Todos llevan la hora exacta de registro.
- [x] Ambos jugadores pueden registrar Evoluciones y Superevoluciones. El buscador usa el mismo pool que las Cartas jugadas de ese jugador.
- [x] **No** se validan reglas del juego: ni desde qué Turno se puede evolucionar ni el máximo de 2 por Partida, porque hay Cartas que las alteran. Un test lo deja explícito.
- [x] Deshacer funciona igual con estos eventos.
- [x] Interfaz (Seam 3): atajos para elegir el tipo de evento (Evolución, Superevolución, volver a Carta jugada), indicador del tipo activo, y los eventos registrados se distinguen visualmente en la lista del Turno.
