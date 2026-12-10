# 14 — Leer tu mano en pantalla

**What to build:** `live --campo` lee las Cartas de tu mano en la pantalla y se las pasa a la app. En el tablero en vivo, "Tu mano en tu Turno N" muestra tu mano real con las estadísticas de cada Carta (✓/‖, "ganaste X de Y" al jugarla en esa fase), en vez de deducirla. Tu Mazo y el Plan de PP se calculan con esa mano. Al empezar cada Turno tuyo, la mano queda guardada en la Partida.

**Blocked by:** —

**Status:** hecho en la rama `read-hand`; falta que Luis lo valide en una Partida

## Pedido de Luis (2026-12-10)

> "En el front no veo dónde está lo que tengo en la mano y sus stats."

Hoy el panel deduce la mano: lo conservado en el Mulligan más las Cartas añadidas por efectos, menos lo jugado. Lo robado sin saber qué va a "Quizás tienes y puedes pagar", con probabilidades. En el Turno 11 mostraba solo 3 Cartas.

## Lo que se ve en pantalla (capturas de la tecla G, 2026-12-09)

- **Tu mano va abajo a la derecha** (x ~1160-1820, y ~925-1080 en tu Turno). Las Cartas se enciman: de cada una se ve el círculo verde con su costo actual, el comienzo del nombre ("Odin, Destino Crepusc…") y una franja del arte.
- **En el Turno del Rival la mano se ve más grande** (x ~410-1640, y ~850-1080) y el nombre se lee mejor.
- **Abajo a la izquierda, el contador de tu mano**: "🂠 5 · 31 · 💀7" dice 5 Cartas en la mano, 31 en el Mazo y 7 Sombras.
- **Riesgos:**
  - con el mouse encima, una Carta se agranda;
  - al arrastrar una Carta, sale de la fila;
  - con la mano llena, las Cartas se enciman más;
  - los efectos y las animaciones tapan la mano.

## Decisiones (2026-12-10)

1. **Este ticket reemplaza al 14 anterior.** El anterior era de antes del reconocimiento por arte (ticket 27) y del panel compacto (ticket 24).
2. **Cuándo se lee.** Siempre que la mano esté quieta, en tu Turno y en el del Rival. El panel muestra la última lectura buena.
3. **Reemplaza a la deducción.**
   - Con una lectura, "Tu mano" reemplaza a "Sabes que tienes" y a "Quizás tienes y puedes pagar".
   - Si quedan Cartas sin leer, "Quizás tienes" vuelve, pero solo para esas.
   - Sin lectura (sin `--campo`, o antes de la primera), el panel sigue como hoy.
4. **Una Carta dudosa** muestra su mejor candidato con "?" y borde punteado, con sus estadísticas, y cuenta como tuya para Tu Mazo y el Plan. Si ni el mejor candidato se parece lo suficiente, queda como "Carta sin leer", con su costo si se leyó. Nunca se muestra el nombre de algo que no se parece.
5. **Orden:** por costo, con las copias agrupadas (×2). Las que no puedes pagar este Turno van atenuadas.
6. **Costo actual.** Se usa el número del círculo verde, que puede estar reducido: con él se decide qué pagas este Turno y qué entra en el Plan. Si no se lee, se usa el costo base. Para reconocer la Carta, el costo es una pista, no un filtro.
7. **Tu Mazo y el Plan de PP usan la mano leída.**
   - Tu Mazo es tu Lista menos lo jugado y menos lo que tienes en la mano.
   - Las desconocidas en tu mano son las Cartas sin leer.
   - El Plan cuenta las Cartas leídas como seguras.
8. **Lectura vieja.** Se muestra siempre la última. Con más de 10 s, el panel dice "Mano de hace N s", igual que el campo.
9. **Se guarda en la Partida una foto por Turno tuyo:** la mano completa al empezar tu Turno, ya con el robo. Cada Carta se guarda con su marca de "?".
   - Ajuste (Luis, 2026-12-10): la foto se reemplaza con cada lectura nueva de tu Turno hasta tu primera jugada de ese Turno, y nunca por una con menos Cartas. Así no queda sin la Carta robada si se lee antes de que termine la animación del robo.
10. **Dónde se ve lo guardado:** en el registro de Turnos ("Lo registrado"), una línea "Tu mano: …" en cada Turno tuyo, en vivo y al revisar la Partida. Corregirla queda para otro ticket.

## Cómo se lee

- **Las Cartas de la mano.** Se encuentran por su círculo de costo: un círculo verde por Carta, en la franja de la mano. Ahí se lee el número del costo.
- **Cuál es cada Carta.**
  - Se compara el arte que se ve con el de los candidatos: las Cartas de tu Lista y las que generan sus efectos (`related_card_ids`, como en el ticket 27).
  - El costo leído ordena a los candidatos, pero no descarta ninguno.
- **Cuántas son.** El contador de abajo a la izquierda da el total. Si se encontraron menos Cartas, la diferencia son Cartas sin leer.
- **Cuándo la mano está quieta.** Dos lecturas seguidas iguales; las que cambian de una a otra (mouse encima, animación) se descartan.
- **Publicación:** `PUT /api/live/hand`, como `field`. La app la guarda en memoria y, si es la primera de un Turno tuyo, también en la Partida.

## Criterios de aceptación

- [x] `live --campo` lee las Cartas de tu mano (costo, Carta, dudosa o no) y el contador, y las publica en `PUT /api/live/hand` cuando la mano está quieta y cambió.
- [x] El tablero en vivo devuelve la mano leída. Con ella, `hand` sale de la lectura, `playable` solo considera las Cartas sin leer, y Tu Mazo y el Plan la usan.
- [x] El panel muestra "Tu mano":
  - por costo, con ×N y atenuadas las que no pagas;
  - "?" con borde punteado para las dudosas;
  - "Carta sin leer" para las que no tienen candidato;
  - "Mano de hace N s" si la lectura es vieja.
- [x] Sin lectura, el panel sigue como hoy.
- [x] La mano al empezar cada Turno tuyo se guarda en la Partida (migración nueva) y se ve como "Tu mano: …" en "Lo registrado".
- [x] Tests de pytest y vitest.
- [ ] Luis la validó en una Partida, con capturas de la tecla G: mano llena, en el Turno del Rival, con el mouse encima, y vacía o de 1 Carta.

## Hecho (2026-12-10)

- **Lectura** (`vision/hand.py`, `HandReader`):
  - cada Carta se encuentra por el verde de su círculo de costo, en la franja de abajo (y ≥ 820);
  - el tamaño del círculo dice dónde está el arte y a qué escala, así sirve en tu Turno, en el del Rival y con el mouse encima;
  - el costo y el contador se leen con el modelo de dígitos de las insignias del campo;
  - el arte se busca primero entre las Cartas de tu Lista (de la Partida en la app), lo que generan y lo que jugaste; después, en tus Clases y las neutrales (`hand_tiers`);
  - claro: parecido ≥ 0,7 y 0,1 mejor que la siguiente; dudosa: la mejor con ≥ 0,6; si no, sin leer.
- **Con tus dos capturas** (`samples/fixtures/mano/`), las 11 Cartas, sus costos y el contador salen bien contra todas las Cartas de Abyss y neutrales. La correcta saca 0,75-0,95 y la siguiente, 0,64 como mucho.
- **Seguimiento** (`vision/hand_watch.py`, `HandWatcher`):
  - lee cada 0,5 s en segundo plano, solo en tu Turno o en el del Rival;
  - publica cuando dos lecturas seguidas coinciden y cambió algo, y de nuevo cada 5 s;
  - descarta una lectura con más Cartas que el contador (una Carta en camino).
- **App:** `PUT /api/live/hand`; el tablero usa la mano leída (`hand_read`, `hand_age_seconds`, `unread`); la tabla `match_hands` (migración 0013) guarda la foto por Turno, y `GET /api/matches/{id}` la devuelve en `hands`.
- **Front:** "Tu mano" en el panel y "Tu mano: …" en "Lo registrado".
- **Arte:** `python -m ranktracker.vision.art` ahora baja el arte de todas las Cartas, no solo de los Seguidores: hay que correrlo una vez para tener Hechizos y Amuletos.

### Límites conocidos

- Un costo de dos dígitos (10+) no se lee: se usa el costo base.
- Sin la app (`--sin-app`), la mano se busca entre lo jugado y, si no, entre todas las Cartas: más lento.
- La lectura llega ~1 s después del cambio: justo después de jugar una Carta, el panel la muestra un momento más.
