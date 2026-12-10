# 26 — El plan según lo que sueles jugar, y textos que digan qué hacer

**What to build:** El Plan de PP (ticket 25) deja de armarse solo por coste: propone las combinaciones que de verdad jugaste en ese Turno con ese Mazo. Además, los números del tablero y del Mulligan en vivo dicen qué hacer y qué significan.

**Blocked by:** —

**Status:** hecho (rama `realistic-plans`)

## Pedido de Luis (2026-12-09)

> "El plan no es muy realista a la partida, solo ofrece cartas por el coste; también tiene que ser realista según mis estadísticas."

> "Los porcentajes tienen que ser más descriptivos: si dice 100 %, ¿debería quedármela o cambiarla? Que sea más claro."

Caso visto: en su Turno 4 yendo Segundo con Dimensional, el plan propuso Solo de la Armonía + Devoto de la Destrucción. En su historial, ese Turno jugó Lishenna en 9 de 16 Partidas y ganó 6. Lishenna estaba en su mano.

## Decisiones (2026-12-09)

1. **El plan sale de lo que sueles jugar.**
   - Toma las combinaciones de Cartas que jugaste en tu Turno N. Usa las Partidas completas del mismo Mazo (cualquier versión de la Lista), con el mismo orden de Turno, modo y formato, que llegaron a ese Turno.
   - Una combinación es el conjunto de Cartas que no son fichas, con sus copias.
   - Se muestra con su frecuencia y resultado: "9 de 16 Partidas · ganaste 6".
   - Si menos de 5 Partidas llegaron a ese Turno, usa todos tus Turnos de la misma fase, y el texto lo dice.
   - Si no hay historial, vuelve al plan por coste del ticket 25.
2. **Una combinación que necesita Cartas que no sabes que tienes** se muestra igual: la Carta con borde punteado y "si la tienes · 24 %".
   - La probabilidad es el producto de la probabilidad de tener cada copia que falta: es aproximada, porque las supone independientes.
   - No se muestra si alguna Carta ya no puede estar en tu mano.
   - Las que puedes jugar con lo que sabes que tienes van primero.
3. **"Sin jugar Cartas"** es una combinación más cuando fue lo que hiciste.
4. **Textos que dicen qué hacer.** Junto a cada símbolo va la palabra (Juégala, Guárdala, Da igual, Faltan datos; en el Mulligan: Quédatela, Devuélvela), y los números dicen qué son: "ganaste 12 de 12".
   - La probabilidad de tenerla en la mano dice "24 % de tenerla".

Se ven hasta 3 combinaciones: primero las que puedes jugar, después las más frecuentes y después las que más ganaste.

## Criterios de aceptación

- [x] `stats` entrega, por Partida, las Cartas que jugué en cada Turno, con el resultado y los Turnos que tuve.
- [x] Plan por Turno exacto, con la fase como respaldo y el coste como último recurso, con tests de cada fuente.
- [x] Las combinaciones que necesitan Cartas desconocidas traen su probabilidad; las imposibles no aparecen.
- [x] "Sin jugar Cartas" aparece cuando corresponde.
- [x] El tablero y el Mulligan en vivo muestran la palabra junto al símbolo y "ganaste X de Y"; tests de vitest y verificación en el navegador.
