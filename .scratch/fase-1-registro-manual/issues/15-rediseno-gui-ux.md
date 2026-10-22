# 15 — Rediseño de GUI y UX (registro con un clic)

**What to build:** Al probar el registro en una Partida real (2026-10-22), funcionó pero resultó **incómodo**: escribir el nombre de cada Carta desvía demasiado la atención del juego. Este ticket rediseña la interfaz para el segundo monitor:
- tema oscuro tipo juego, con el color de cada Clase como acento;
- la pantalla de Partida pasa a una **grilla de Cartas donde un clic registra**.

El registro automático queda como paso clave aparte, en `.scratch/fase-2-registro-automatico/spec.md`.

Decisiones del usuario: GUI/UX antes que los tickets 06–08; grilla + buscador; tema oscuro tipo juego; CSS propio con tokens (variables CSS), sin librerías nuevas.

**Blocked by:** 05 — Registro mínimo de una Partida

**Status:** done

**Done:** 9630843

## Comportamiento (Seam 3: vitest + Testing Library contra el cliente de API falso)

- [x] En mi Turno, las Cartas de mi Lista aparecen como fichas agrupadas por coste, en filas ordenadas de menor a mayor. Las Cartas generadas van en su propia fila, al final.
- [x] Un clic en una ficha registra esa Carta y el buscador conserva el foco.
- [x] El buscador filtra la grilla (sin distinguir tildes) y la primera ficha visible queda activa: Enter la registra y las flechas mueven la ficha activa.
- [x] Cada ficha de mi Lista muestra cuántas copias jugué en la Partida sobre las que tiene la Lista (por ejemplo "1/3").
- [x] Botones visibles para "Siguiente turno" y "Deshacer", además de Ctrl+Enter y Ctrl+Z.
- [x] La Clase rival se elige con botones, uno por Clase, y el Resultado con dos botones: Victoria y Derrota.
- [x] El Orden de turno al iniciar se elige con dos botones: Primero y Segundo.

## Visual (se verifica con capturas, no con tests)

- [x] Tokens de diseño en `:root`: colores de superficie, texto, acento, estados y un color por Clase.
- [x] Marco común: cabecera con pestañas e indicador del estado del backend.
- [x] Pantalla de Partida en dos columnas en pantallas anchas (registro a la izquierda, historial y cierre a la derecha) y en una sola columna en pantallas angostas.
- [x] Indicador de Turno grande, distinto para mi Turno y el del Rival, con los atajos visibles.
- [x] Mazos y Catálogo con el mismo estilo. *(Verificado solo en código; no se capturaron estas dos pantallas.)*

## Comments

- 2026-10-22: Implementado con TDD en el Seam 3 (29 tests de frontend) y revisado con capturas de Chrome headless a 1600 px y 900 px de ancho. Extras surgidos de las capturas: el historial muestra todos los Turnos, incluidos los del Rival que quedaron vacíos, y las fichas con todas sus copias jugadas se ven atenuadas.
