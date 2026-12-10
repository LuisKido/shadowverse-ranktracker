# 24 — Tu mano con lo que puedes pagar y la probabilidad de tenerlo

**What to build:** En el tablero en vivo (ticket 12), la parte "Tu mano en tu Turno N" pasa al estilo compacto del Mulligan en vivo, y las Cartas del Mazo que puedes pagar este Turno muestran la probabilidad de que ya tengas al menos una en la mano. Incluye el ticket 21: Tu Mazo pasa a la columna derecha.

**Blocked by:** —

**Status:** hecho (rama `hand-deck-odds`)

## Pedido de Luis (2026-12-09)

> "Aquí sería más útil ver las cartas que me quedan en el mazo y sus porcentajes para que salgan de posibles mejores jugadas."

Lo dijo mirando la sección "Puede que la hayas robado", que hoy lista el resto de la Lista que puedes pagar sin decir qué tan probable es tenerla.

## Decisiones (2026-12-09)

1. **Qué Cartas se muestran.**
   - Primero, las del Mazo que pagas este Turno, con la sugerencia jugarla o guardarla.
   - Las más caras van abajo, plegadas.
2. **Qué porcentaje va a la vista.**
   - La probabilidad de que al menos una copia esté entre las Cartas desconocidas de tu mano.
   - La probabilidad del próximo robo va al tooltip.
3. **Todo el panel de tu mano en estilo compacto**, el mismo lenguaje que el Mulligan en vivo:
   - un símbolo: ✓ juégala, ‖ guárdala, = da igual, ? faltan datos, con borde punteado si es tendencia;
   - "ganadas de jugadas · %";
   - la barra de Partidas hasta 20;
   - las frases van al tooltip.
4. **Tu Mazo en la columna derecha**, encima de "Lo registrado", compacto: miniatura, coste, nombre, copias y % de robo.
   - Las Cartas que ya no quedan desaparecen, como hoy.
   - En pantallas angostas la columna queda abajo, como hoy.

## Cálculo

- **Datos de entrada:**
  - **N**: las Cartas no vistas, es decir el Mazo más las desconocidas de tu mano;
  - **c**: las copias no vistas de una Carta;
  - **h**: las Cartas desconocidas de tu mano.
- **Probabilidad de tenerla en la mano:** 1 − C(N−c, h) / C(N, h), sin reemplazo. Con h = 0 da 0 %.
- **Probabilidad del próximo robo:** c / N, como hoy.

Es aproximado, igual que Tu Mazo: los robos normales no se detectan y los robos por efectos solo se notan cuando juegas lo robado.

## Criterios de aceptación

- [x] Cada Carta de Tu Mazo trae `hand_chance`, con la fórmula de arriba.
- [x] Las Cartas que puedes pagar (`playable`) traen `hand_chance` y `draw_chance`; las de tu mano conocida, `null`.
- [x] Tu mano compacta: símbolo, números cortos y barra, con las frases en el tooltip.
- [x] "Puedes pagar este Turno" muestra el % de tenerla en la mano.
- [x] "Más caras" está plegada, con el % de tenerla en la mano.
- [x] Tu Mazo se ve en la columna derecha; ya no queda abajo del tablero.
- [x] Tests de pytest y vitest, con la verificación en el navegador.
