# 28 — Ataques y Seguidores destruidos, deducidos del campo

**What to build:** El detector registra quién atacó a quién ("Lishenna ataca a Devota del Lazo", "Odin ataca al líder") y qué Seguidores fueron destruidos, con el atacante que los destruyó. Lo deduce de los cambios de ataque y defensa en el campo (ticket 09, partes 2 y 3; spec, "Combate y Estado del campo").

**Blocked by:** — (usa el campo estable del ticket 27)

**Status:** hecho en la rama `attacks`; falta probarlo en una Partida real

## Pedido de Luis (2026-12-09)

> "También hay que mejorar los eventos, como tal Carta ataca a otra."

## Decisiones (2026-12-09)

1. **Ataques y destruidos juntos.** Salen de la misma comparación entre dos lecturas asentadas del campo.
2. **Solo si es único.** Un Ataque se registra solo si hay una única combinación que explique los cambios. Si hay varias, o algo que el combate no explica, va a la consola.
3. **Esperar su nombre.** Un evento se registra cuando todos sus Seguidores tienen nombre (o el objetivo es el líder). Si alguno no lo consigue antes de terminar el Turno, el evento solo va a la consola.
4. **Dónde se ven:** en "Lo registrado" de la Partida en curso, por Turno, con ✕ para quitarlos como el resto.

## Cómo se deduce

Entre dos lecturas asentadas del mismo Turno, solo ataca el jugador del Turno (`ScreenState.MY_TURN` u `OPPONENT_TURN`).

- **Ataque a un Seguidor:** el atacante A (del jugador del Turno) y el objetivo B (del otro lado):
  - B pierde exactamente el ataque de A, o desaparece si A tenía ataque suficiente;
  - A pierde exactamente el ataque de B, o desaparece si B tenía ataque suficiente, o no cambia si B tiene 0 de ataque.
- **Ataque al líder:** la defensa del líder rival baja exactamente el ataque de A, y A no cambia.
- **Varios Ataques entre dos lecturas:** cada Seguidor ataca a lo sumo una vez por comparación. Se buscan todas las asignaciones que explican todos los cambios; se registra solo si hay una.
- **No es combate:** un Seguidor que sube ataque o defensa (evolución, efecto) queda fuera. Cualquier baja que ninguna combinación explica (hechizos, efectos) hace la comparación dudosa: solo consola.
- **Destruido:** un Seguidor que desaparece del campo (con la regla de ~1,5 s del ticket 27). Si un Ataque explica su muerte, se registra con su atacante; si no, sin causa.

## Cómo se guarda

- Tipos nuevos de evento:
  - `attack`: la Carta es el atacante, en el Turno de su jugador;
  - `destroyed` / `opponent_destroyed`: un Seguidor tuyo / del Rival fue destruido (como `card_added` / `opponent_card_added`).
- Columnas nuevas en `match_events` (migración 0012):
  - `other_card_id`: el objetivo del Ataque, o el atacante que destruyó al Seguidor;
  - `at_leader`: el Ataque fue al líder.
- No cuentan en ninguna estadística de Cartas jugadas.

## Criterios de aceptación

- [x] La API guarda y devuelve Ataques (a un Seguidor o al líder) y Seguidores destruidos, y se pueden quitar.
- [x] La deducción encuentra un Ataque a un Seguidor, uno al líder, uno con muerte de uno o ambos, y varios en la misma comparación.
- [x] Una comparación con más de una explicación, o con daño que no es de combate, no registra Ataques.
- [x] Un Seguidor que desaparece se registra como destruido, con su atacante si lo hubo.
- [x] Un evento con un Seguidor sin nombre espera a que lo tenga; si termina el Turno sin nombre, solo va a la consola.
- [x] `live` escribe los Ataques y destruidos en la consola y los registra en la app.
- [x] "Lo registrado" los muestra: "Lishenna → Devota del Lazo", "Odin → líder", "Destruido · Devota del Lazo (por Lishenna)".

## Hecho (2026-12-09)

- **Deducción** (`vision/combat.py`): prueba todas las asignaciones de los Seguidores del jugador del Turno a un objetivo (un Seguidor del otro lado, el líder o ninguno). Un Seguidor también puede morir por un efecto, así que entre las que explican todos los cambios gana la que deja menos muertes sin Ataque. Solo se registra si queda una.
- **Campo** (`vision/field_watch.py`):
  - compara cada lectura asentada con la anterior del mismo Turno;
  - un tablero que queda vacío de golpe es una animación que lo tapa: se compara con lo que vuelve;
  - un Seguidor que vuelve dañado al lugar donde estaba sigue siendo el mismo;
  - los eventos esperan los nombres; un destruido, además, espera 5 s a que no vuelva, o el fin del Turno.
- **API**: tipos `attack`, `destroyed` y `opponent_destroyed`, con `other_card_id` y `at_leader` (migración 0012, probada sobre una copia de la base: 2276 eventos intactos).
- **App**: "Ataque · Lishenna → Devota del Lazo", "Ataque · Odin → líder", "Destruido del Rival · Devota del Lazo (por Lishenna)".

### Límites conocidos

- Un Seguidor con Embestida o Ímpetu que entra y ataca entre dos lecturas no se ve como atacante: la comparación queda dudosa.
- Dos Seguidores con los mismos números que pudieron atacar al líder: dudoso, no se registra.
- Efectos que dañan a la vez que un Ataque: dudoso.
- Daño de Bane (veneno) u otros que matan sin restar defensa exacta: se explica como muerte sin Ataque.

## Arreglos tras la Partida #62 (2026-12-09)

Luis: "no se están registrando los ataques que hago yo". En la Partida #62 pasaba esto:

- **El resultado de un Ataque se ve cuando ya empezó el otro Turno.** Atacas, terminas el Turno y los números recién se asientan en el Turno del Rival. Antes, al cambiar de Turno se descartaba la comparación, y así se perdieron los Ataques de Lishenna y de Odin. Ahora la primera comparación de un Turno sigue siendo del Turno anterior, y el tablero se vuelve a leer al cambiar de Turno.
- **Los eventos se registraban en el Turno en curso de la app.** Por eso el Ataque de Sham-Nacha aparecía en "Tu Turno 3". Ahora cada evento dice de quién era el Turno, y la app lo guarda en ese Turno.
- **Un amuleto corre a los Seguidores de lugar.** Eudie pasó de x=966 a x=626 y quedó "destruida". Ahora los Seguidores se emparejan respetando su orden en el campo: uno con los mismos números sigue siendo el mismo, aunque se haya movido lejos.
- **Lecturas con números ilegibles** (tapados por una animación) ya no se comparan. Se espera la próxima lectura legible, y desaparecen los avisos de "Cambios que no explica…" que esto causaba.
- **Dos Seguidores iguales** (dos Rulenye 5/5): si cualquiera de los dos pudo atacar, es la misma Carta atacando, y se registra.
- **Un tablero que queda vacío** durante 5 s ya no es una animación: sus Seguidores fueron destruidos (Sham-Nacha, por Soprano Devastadora).

Con las capturas de la Partida, ahora salen Eudie → Devota (sin la falsa muerte de Eudie) y los dos Ataques de Rulenye → líder.

Pendiente: un Seguidor tuyo 7/5 con otra cara no tiene nombre (no es Odin). Mientras no lo tenga, sus combates solo van a la consola.
