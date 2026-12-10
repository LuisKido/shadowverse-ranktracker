# 29 — Tu costumbre en el Mulligan en vivo, con aviso

**What to build:** En el panel "Mulligan en vivo" (ticket 10), cada Carta muestra también **qué sueles hacer con ella**: cuántas veces te la quedaste de las que te llegaron en la Mano inicial. Además, un **aviso** cuando la sugerencia contradice tu costumbre, o cuando nunca probaste lo contrario.

**Blocked by:** —

**Status:** hecho; falta probarlo en una Partida real

## Pedido de Luis (2026-12-10)

> "Me gustaría tener estadísticas en el mulligan: qué cartas me quedo y cuáles siempre cambio. Lo ideal es que sea útil al momento del mulligan."

Con 62 Partidas con Mulligan, la costumbre ya está clara: Lancero Marioneta 13 de 13 conservada, Titiritero 16 de 16, Odin 0 de 15, Axia 1 de 17. La API ya la calcula (`kept`, `dealt`, `keep_rate`) y la tabla Mulligan del Dashboard la muestra, pero el panel en vivo no.

## Decisiones (2026-12-10, Luis)

1. **Costumbre por Carta y por Orden de turno** (las mismas dos columnas, Primero y Segundo), en palabras y con números:
   - `keeps`: "Sueles quedártela · 13 de 13" (tasa ≥ 80 %);
   - `returns`: "Sueles cambiarla · 0 de 15" (tasa ≤ 20 %);
   - `mixed`: "A veces sí, a veces no · 5 de 9";
   - `few`: menos de 3 veces en la Mano inicial: solo los números, o "Nunca te llegó".
2. **Aviso**, uno por Carta y lado, el primero que aplique:
   - `against_habit`: la sugerencia (firme o tendencia) va contra la costumbre. "Sueles cambiarla, pero con ella en la mano ganas más" / "Sueles quedártela, pero con ella en la mano ganas menos".
   - `never_tried`: costumbre `keeps` sin ninguna devuelta, o `returns` sin ninguna conservada. "Nunca la devolviste: no sabes cómo te va sin ella" / "Nunca te la quedaste: lo que sabes es de cuando te llegó al cambiar otra".
3. **El backend decide** la costumbre y el aviso (testeable, Seam 1), y el front solo los muestra.
4. Umbrales en `live_mulligan.py`: `HABIT_MIN_DEALT = 3`, `HABIT_KEEP = 0.8`, `HABIT_RETURN = 0.2`.

## Criterios de aceptación

- [x] `GET /api/live/mulligan` suma en cada lado `habit` (`keeps`, `returns`, `mixed`, `few`) y `warning` (`against_habit`, `never_tried` o `null`).
- [x] Tests de API para cada costumbre y cada aviso, y para la prioridad del aviso.
- [x] El panel muestra la costumbre bajo el veredicto y el aviso resaltado; tests de vitest.
- [x] Verificado en el navegador con una mano enviada al backend.
