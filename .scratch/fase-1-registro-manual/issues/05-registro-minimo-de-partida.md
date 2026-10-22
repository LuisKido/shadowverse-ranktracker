# 05 — Registro mínimo de una Partida (tracer bullet)

**What to build:** En la pantalla Registro de Partida inicio una Partida eligiendo la Lista (la última usada viene preseleccionada) y el Orden de turno. Mientras juego, registro con el teclado mis Cartas jugadas en cada Turno: el buscador está siempre enfocado, prioriza mi Lista y muestra las Cartas generadas aparte. La app me indica de quién es el Turno y su número, paso al siguiente con un atajo y puedo deshacer el último evento. Al terminar, cierro la Partida con Resultado, Rendición, Clase rival y Estado de registro. Si recargo la página a mitad de una Partida, la retomo donde estaba.

**Blocked by:** 03 — Importar una Lista desde un link a un Mazo nuevo

**Status:** done

**Done:** 9630843

- [x] Se crea una Partida con Lista, Orden de turno, Modo (por defecto Ranked) y Formato (por defecto Rotation). Solo puede haber una Partida en curso.
- [x] El Turno actual (jugador y número por jugador) se deriva del Orden de turno y de los avances explícitos de Turno. Yo Primero: mi T1, su T1, mi T2…; yo Segundo: su T1, mi T1, su T2… Un Turno puede quedar sin eventos.
- [x] En mis Turnos se registran Cartas jugadas propias, cada una con la hora exacta de registro. La misma Carta puede registrarse varias veces en un Turno.
- [x] Registrar una Carta que no existe en el catálogo es un error. Deshacer borra el último evento registrado.
- [x] Se puede indicar la Clase rival en cualquier momento. Cerrar exige Resultado (Victoria o Derrota) y Clase rival, y acepta Rendición (sí/no), Estado de registro (Completo, Incompleto o Inválido) y una nota. Una Partida cerrada no acepta eventos nuevos desde el flujo de registro.
- [x] La Partida en curso está guardada en el backend: la API permite obtenerla, y la interfaz la retoma al recargar.
- [x] Interfaz (Seam 3): buscador siempre enfocado; flechas + Enter registran la Carta; en mi Turno el orden es mi Lista primero y luego una sección de Cartas generadas; atajo de teclado para "siguiente turno"; atajo para deshacer; indicador visible de jugador y número de Turno; lista de lo registrado en el Turno actual y en los anteriores.
- [x] En los Turnos del Rival la interfaz solo permite avanzar (registrar sus Cartas llega en el ticket 07).
