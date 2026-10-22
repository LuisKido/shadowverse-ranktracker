# 06 — Mulligan

**What to build:** Al iniciar una Partida, antes del Turno 1, registro mi Mulligan: elijo las 4 Cartas de mi Mano inicial buscando solo en mi Lista, marco cuáles Conservé y cuáles Devolví, y cargo el Reemplazo de cada Devuelta. Si los números no cuadran, la app no me deja guardar.

**Blocked by:** 05 — Registro mínimo de una Partida (tracer bullet)

**Status:** done

**Done:** 9630843

- [x] Una Partida puede tener un Mulligan con exactamente 4 Cartas de Mano inicial, cada una Conservada o Devuelta, y tantos Reemplazos como Cartas Devueltas.
- [x] Un Mulligan inconsistente (más o menos de 4 Cartas, o Reemplazos que no coinciden con las Devueltas) se rechaza con un error de dominio claro.
- [x] Las Cartas de la Mano inicial y los Reemplazos deben estar en la Lista de la Partida. Si no, se rechazan.
- [x] El Mulligan se puede registrar o reemplazar mientras la Partida está en curso, y es opcional: una Partida sin Mulligan se puede cerrar.
- [x] Interfaz: un paso de Mulligan al iniciar la Partida, operable con teclado, que se puede saltar y retomar antes de cerrar.
