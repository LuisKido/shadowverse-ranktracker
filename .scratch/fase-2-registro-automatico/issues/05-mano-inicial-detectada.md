# 05 — Mano inicial detectada

**What to build:** El detector lee en la pantalla de mulligan las 4 Cartas de la Mano inicial, cuáles quedaron Conservadas o Devueltas, y los Reemplazos que llegan. Lo registra en la Partida detectada con el endpoint de mulligan de la Fase 1, que alimenta las estadísticas de mulligan (ticket 12 de la Fase 1).

**Blocked by:** 03 — Registrar en la app la Partida detectada en vivo

**Status:** hecho; falta confirmarlo en una Partida en vivo

- [x] Lee los 4 nombres de la Mano inicial (las cabeceras de las Cartas en la pantalla de mulligan) con el mismo OCR y emparejamiento de catálogo que las Cartas jugadas.
- [x] Distingue lo Conservado de lo Devuelto ("MANTENER"/"CAMBIAR") y lee los Reemplazos.
- [x] Fixtures de fotogramas reales del mulligan de ambas grabaciones, etiquetados.
- [x] Si una Carta no se puede leer, no se registra el mulligan incompleto: queda para el Evento dudoso del ticket 06.
- [x] En la pantalla de Partida detectada, el botón "Registrar Mulligan" pasa a ser solo para **corregir** lo que el detector registró (o completarlo si no lo vio).

**Pedido de Luis (2026-12-08, pruebas en vivo):** el Mulligan tiene que registrarse automático, igual que los Turnos y las Cartas jugadas. Mientras este ticket no esté hecho, en la Partida detectada se registra a mano con "Registrar Mulligan" (el detector ya ve la pantalla de mulligan, pero no lee sus Cartas).


## Notas de implementación (2026-12-09)

- `vision/mulligan.py`: `MulliganReader` recorta la cabecera de cada una de las 4 columnas en la fila "MANTENER" (y 632–664) y en la fila "CAMBIAR" (y 160–190), la agranda ×2 y la lee con el OCR y el emparejamiento del catálogo (≈3 ms por recorte). `build_mulligan` arma la Mano inicial con lo leído mientras se elige (estado `MULLIGAN`, con "Aceptar" visible). Una Carta es Devuelta si la última vez que se vio estaba arriba. Los Reemplazos son lo que llega abajo a esas columnas después de "Aceptar".
- El detector lee el Mulligan desde la pantalla de mulligan hasta el primer Turno, como mucho 60 s después de verla. Lo engancha a la Partida (`DetectedMatch.mulligan`) y la consola lo muestra: `Mulligan: cambias A por X`.
- `AppRecorder` lo envía una vez por Partida (`PUT /api/matches/{id}/mulligan`), y solo si no lo registraste antes a mano. Si después lo corriges con "Registrar Mulligan", tu corrección queda.
- Si no se pudo leer entero, la consola dice "No pude leer el Mulligan: regístralo a mano en la app." Cuando exista el Evento dudoso (ticket 06), este aviso pasa a ser uno.
- Fixtures: `samples/fixtures/mulligan/` (v1 y v2, con una Carta a medio arrastrar y la llegada de los Reemplazos). Con la grabación corta, `scan` da "cambias Amalia, Paladina Aceroluz por Apolo, Emisario del Cielo, Maga Luminosa por Zirconia, Guardia Coronacero", que es lo correcto.
