# 07 — Turnos del Rival y Etiquetas del Rival

**What to build:** En los Turnos del Rival, cuando alcanzo, registro las Cartas que juega: el buscador ofrece las Cartas de su Clase, las neutrales y las Cartas generadas. Le pongo Etiquetas libres al Rival para marcar su arquetipo (por ejemplo "Dragon rampa"). Si registro una Carta que no tiene sentido (mía fuera de mi Lista, o del Rival fuera de su pool), la app me avisa sin bloquearme.

**Blocked by:** 05 — Registro mínimo de una Partida (tracer bullet)

**Status:** done

**Done:** 9630843

- [x] En los Turnos del Rival se registran Cartas jugadas del Rival, con la hora exacta de registro. Registrarlas es opcional y un Turno del Rival sin eventos es válido.
- [x] Advertencias en la respuesta exitosa, sin error: una Carta propia que no está en la Lista y no es generada; una Carta del Rival que no es de su Clase, neutral ni generada (si la Clase rival ya está indicada).
- [x] Se pueden agregar y quitar Etiquetas del Rival en la Partida, con la misma normalización que las Etiquetas de Mazo. La interfaz sugiere las Etiquetas del Rival usadas antes.
- [x] Interfaz (Seam 3): en el Turno del Rival el buscador muestra su Clase, las neutrales y las Cartas generadas. Si la Clase rival no está indicada, la pide primero o muestra todo el catálogo. Las advertencias se ven junto al evento registrado.
