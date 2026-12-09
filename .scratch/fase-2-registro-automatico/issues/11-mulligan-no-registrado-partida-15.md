# 11 — Revisar: el Mulligan de la Partida #15 no quedó registrado

**What to build:** Averiguar por qué `live` no registró el Mulligan de la Partida #15 (2026-12-09, Imperial, Segundo, Victoria). Luis vio en la repetición que sí hizo Mulligan. Después, corregirlo y sumar un test con fotogramas reales.

**Blocked by:** —

**Status:** needs-triage

## Lo que se sabe (salida de `live`, 2026-12-09)

- El panel de Mulligan en vivo sí recibió las 4 Cartas repartidas: Octrice, Manifiesto del Vacío · Zirconia, Guardia Coronacero · Guarida de la Usurpación · Guarida de la Usurpación.
- La Partida empezó a las 19:25 del video y el primer Turno (Rival T1, vas Segundo) llegó a las 19:44. La consola no mostró la línea "Mulligan: conservas … · cambias …".
- Al crear la Partida #15, `live` dijo "No pude leer el Mulligan: regístralo a mano en la app". En la app, la Partida #15 tiene `mulligan: null`.
- En las dos Partidas anteriores de la misma sesión (#14, y la primera, sin número en la app) el Mulligan se leyó bien, incluidos los Reemplazos.

## Hipótesis a revisar

1. **Luis devolvió alguna Carta y su Reemplazo no se leyó.** `build_mulligan` devuelve None si un Reemplazo no aparece leído en la fila MANTENER entre el "Aceptar" y el primer Turno. Es lo más probable, porque las 4 Cartas repartidas sí se leyeron.
2. **Una Carta quedó mal leída.** Que haya dos Guaridas iguales pudo confundir el seguimiento por columna: por ejemplo, una Carta devuelta que no se vio en CAMBIAR antes de "Aceptar".
3. **La pantalla de Mulligan se vio poco tiempo** o con otra animación (por ejemplo, Reemplazos que entran más tarde que en las grabaciones de los fixtures).

## Luis (2026-12-09)

- Cree que fue la hipótesis 1: devolvió una Carta y no se leyó su Reemplazo.
- **Pista de tiempos:** yendo Segundo, el Turno del Rival empieza casi enseguida. En la #14 hubo apenas 1 s entre el Mulligan (13:29) y "Rival T1" (13:30). Si el Reemplazo entra justo cuando la pantalla ya cambió al Turno, el detector deja de leer la fila MANTENER antes de verlo.
- En la mano había dos Cartas iguales: las dos Guaridas de la Usurpación.
- **Simulado con `build_mulligan`:** las dos Cartas iguales solas no lo rompen. Arma bien el Mulligan devolviendo una Guarida o las dos, porque sigue cada columna por separado. Solo devuelve None si falta leer un Reemplazo. El problema está en la lectura de los fotogramas (tiempos u OCR), no en la lógica de armado.

## Cómo revisarlo

- Con la repetición de la Partida: anotar qué devolvió Luis y qué Reemplazos llegaron.
- Si vuelve a pasar en vivo, apretar **G** en la consola apenas empiece el primer Turno. `live` guarda los fotogramas de los últimos 30 s, que cubren el Mulligan entero, y sirven de fixture para el test.
- [x] **Hecho (2026-12-09):** `mulligan_problem` dice por qué no se armó el Mulligan: no vio la pantalla, no leyó la Carta n de la Mano inicial, o no alcanzó a leer el Reemplazo de una Carta (Carta n). La consola de `live` lo muestra en la línea de tiempo ("Mulligan sin leer: …", al empezar el primer Turno) y en el aviso de la app ("No pude leer el Mulligan: …. Regístralo a mano en la app.").
