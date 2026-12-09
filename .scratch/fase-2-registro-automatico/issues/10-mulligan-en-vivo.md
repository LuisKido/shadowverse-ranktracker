# 10 — Mulligan en vivo: las estadísticas mientras eliges

**What to build:** Mientras Luis elige su Mulligan, la pantalla Partida de la app muestra las 4 Cartas repartidas. Por cada una se ven sus estadísticas de Mulligan (ticket 12 de la Fase 1), para Primero y para Segundo, con una sugerencia: Conservar, Devolver, Pocos datos o Sin diferencia. Es el primer paso de la app como coach. La app se mira en otra ventana o monitor: no se dibuja nada sobre el juego (ADR 0001).

**Blocked by:** 05 — Mano inicial detectada; ticket 12 de la Fase 1 (Estadísticas de Mulligan)

**Status:** hecho (confirmado en vivo por Luis el 2026-12-09)

## Decisiones (2026-12-09, Luis)

- **Primero y Segundo, en dos columnas.** En el Mulligan todavía no se sabe el Orden de turno: el detector lo deduce del primer Turno.
- **Sin filtro por Clase rival.** Tampoco se conoce en el Mulligan.
- **Las estadísticas son las del Mazo de la Lista en juego:** todas sus Listas, porque las Cartas se agrupan por `base_card_id`.
- **Winrate ajustado también en el Mulligan:** `(victorias + 10 × winrate del Mazo) / (Partidas + 10)`, como en la tabla de Cartas.
- **Sugerencia:** se sugiere Conservar o Devolver solo con una diferencia notable (5 puntos o más y al menos 20 Partidas con la Carta en la mano). Con menos de 20 Partidas dice "Pocos datos" y, si no, "Sin diferencia". Los números se ven siempre.
- **El Mulligan en curso vive en la memoria del backend, no en la base.** Se borra cuando el detector crea la Partida en el primer Turno, y caduca solo a los 2 minutos. El Mulligan que se guarda es el final, como hasta ahora.

## Tareas

- [x] Backend: `PUT /api/live/mulligan` (Lista y las 4 Cartas repartidas) y `GET /api/live/mulligan` (las Cartas con sus estadísticas para Primero y Segundo, o `null`). Crear una Partida lo borra.
- [x] Backend: winrate ajustado en las estadísticas de Mulligan.
- [x] Live: el detector entrega las Cartas repartidas mientras se elige (las 4 leídas, o nada), y `live` las envía a la app una vez por mano.
- [x] Front: en la pantalla Partida, sin Partida abierta, un panel "Mulligan en vivo" con las 4 Cartas, sus números y la sugerencia, que se actualiza solo.
- [x] Tests: API (Seam 1), detector y grabador de `live`, componente del panel.

## Hecho (2026-12-09)

- **Backend.**
  - `ranktracker/live_mulligan.py` guarda la mano en memoria y la caduca a los 120 s. También decide la sugerencia: `keep`, `return`, `no_difference` o `few_data`.
  - `PUT /api/live/mulligan` rechaza manos que no tienen 4 Cartas o que traen Cartas fuera de la Lista.
  - `GET /api/live/mulligan` filtra por Mazo y por Orden de turno, y no por Clase rival.
  - `POST /api/matches` borra el Mulligan en curso.
  - Las estadísticas de Mulligan suman `adjusted`.
- **Live.**
  - `build_dealt` lee la columna de cada Carta, tanto en MANTENER como en CAMBIAR.
  - `MatchDetector.dealt()` entrega la mano solo mientras dura el Mulligan.
  - `AppRecorder.deal()` envía cada mano una vez y avisa una sola vez si la app la rechaza.
  - `follow(deal=...)` conecta todo; `live` lo usa cuando registra en la app.
- **Front.**
  - Mientras no hay Partida abierta, la pantalla Partida pregunta por el Mulligan en curso en cada sondeo (cada 2 s). Si hay uno, muestra el panel "Mulligan en vivo" sobre "Nueva Partida".
  - Por Carta, cada columna (Primero y Segundo) muestra la sugerencia, ▲▼ con el winrate en la mano, "x de n" y el winrate del Mazo. La descripción agrega el ajustado y los winrates conservada y devuelta.
- **Probado** en la app con una mano enviada a mano al backend. Falta verlo con `live` en una Partida real.

## Ajuste tras la primera prueba (2026-12-09)

Luis no entendía qué hacer con un "100 %" ("¿me la quedo o busco otras?"). Cambios:

- **Veredicto por Carta:** "Quédatela", "Devuélvela", "Da igual" o "Sin datos claros". Debajo va qué tan seguro es: "Diferencia notable", "Pocas Partidas: es una tendencia" o "Pocas Partidas: decide tú". Los números van en palabras: "Con ella ganaste x de n (y %) · Normalmente z %".
- **"Mulligan sugerido"** arriba de la tabla, uno para "Si vas Primero" y otro para "Si vas Segundo": Quédate con / Devuelve / Da igual / Sin datos claros: decide tú.
- **Tendencia con pocas Partidas** (`lean_keep`, `lean_return`): con menos de 20 Partidas, si el winrate ajustado (prior de 10 hacia el del Mazo) igual se separa 5 puntos del del Mazo.
- **Todos tus Mazos:** cada Carta cuenta las Partidas de cualquier Mazo tuyo que la lleve, no solo las del Mazo en juego. Una versión nueva de un Mazo (Imperial(2)) empieza sin Partidas propias. El "Normalmente" es tu winrate en las Partidas con Mazos que llevan la Carta.
