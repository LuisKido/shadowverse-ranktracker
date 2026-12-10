# 25 — Fases de la Partida y plan de PP

**What to build:** El tablero en vivo deja de contar por Turno exacto y pasa a contar por fase de la Partida. Además, sugiere en qué gastar los PP este Turno.

**Blocked by:** 24 (misma rama `hand-deck-odds`)

**Status:** hecho (rama `hand-deck-odds`)

## Pedido de Luis (2026-12-09)

> "Estos stats no sirven de nada, necesito saber qué cartas podría jugar el oponente la mayoría de las veces y qué podría jugar yo mejor."

Lo dijo en el Turno 17. Las estadísticas por Turno exacto ahí son "1 de 13" o "Sin datos claros": de 48 Partidas completas, casi ninguna llega a ese Turno, y cada Carta se reparte entre muchos Turnos.

## Decisiones (2026-12-09)

1. **Fases.** Se cuentan con el Turno propio de cada jugador:
   - temprano: Turnos 1–3;
   - medio: Turnos 4–6;
   - tarde: Turno 7 en adelante.
2. **El Rival en su Turno N.** Cuenta las Cartas que jugó en la fase de ese Turno y que puede pagar con sus PP de ese Turno; se ven las 5 más frecuentes.
   - La frecuencia es la cantidad de Partidas en que jugó la Carta en esa fase, dividida por las Partidas contra la Clase (y la etiqueta) en que el Rival llegó a esa fase.
   - Se sabe que llegó a una fase por el último Turno de la Partida.
   - Queda marcada la Carta que ya jugó en esta Partida.
3. **Tus Cartas.** Las estadísticas de cada Carta son por fase, no por Turno exacto: las Partidas en que la jugaste en esa fase, contra lo que ganas normalmente con Mazos que la llevan.
4. **Plan de PP.** Combinaciones de Cartas que puedes jugar este Turno.
   - Usan las Cartas que sabes que tienes. Una combinación puede sumar, además, una sola Carta que quizá tengas, con su probabilidad de tenerla (ticket 24).
   - Respetan los PP y los lugares libres de tu campo: 5 en total, y los Seguidores y Amuletos ocupan uno cada uno.
   - Se ordenan por PP usados. Si empatan, va primero la que tiene más ventaja por fase: la suma de (ajustado − normal) de sus Cartas.
   - Se ven hasta 3: la mejor solo con Cartas que sabes que tienes, y hasta 2 que usan más PP con una Carta que quizá tengas.

## Límites

- Solo usa el coste base: no cuenta Potenciar, reducciones ni las Cartas que cuestan 0 por efectos.
- No simula el campo, solo cuenta sus lugares libres. No evalúa evolucionar ni atacar.
- La mano conocida es incompleta mientras no se detecten los robos normales. Por eso el plan suma una Carta probable.

## Criterios de aceptación

- [x] `stats.cards` y `stats.opponent_cards` traen `by_phase`; las Clases del Rival traen cuántas Partidas llegaron a cada fase.
- [x] El Rival: fase, PP, Partidas que llegaron a la fase y Cartas pagables ordenadas por frecuencia.
- [x] Tus Cartas comparan por fase.
- [x] El plan de PP sigue las reglas de arriba, con tests de PP, lugares del campo y la Carta probable.
- [x] El front muestra la fase, el plan y los textos por fase; tests de vitest y verificación en el navegador.
