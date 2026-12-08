# Spec: Fase 2 — Registro automático de Partidas

Status: needs-triage

> Borrador inicial. Falta definir el alcance (grilling) e investigar la viabilidad técnica antes de pasarlo a `ready-for-agent`. Vocabulario: ver `CONTEXT.md`. Restricción dura: ADR 0001 (solo captura de pantalla, nunca memoria ni red).

## Por qué es un paso clave

El 2026-10-22 se probó el registro manual de la Fase 1 en una Partida real. Funciona, pero **registrar a mano mientras se juega es incómodo**: obliga a desviar la atención del juego en cada Carta jugada. Por eso el registro automático pasa a ser **un paso clave del proyecto**. Sin él, cuesta sostener el volumen de Partidas que necesitan las estadísticas.

## Lo que ya prepara la Fase 1

- Cada evento guarda la hora exacta de registro en UTC, para alinear lo registrado con una grabación (OBS o Win+G) y medir la precisión de la detección.
- El modelo de Partida y eventos (jugador, Turno por jugador, Carta y tipo de evento) es el mismo que llenaría la detección automática (ADR 0003: mismo backend en Python y misma base).
- El catálogo local trae `card_image_hash` de cada Carta, que puede servir como referencia visual.

## Preguntas abiertas

- ¿Qué se detecta primero? Por ejemplo: Carta jugada por mí, Carta jugada por el Rival, cambio de Turno, Orden de turno, Mulligan, Evolución, Resultado.
- ¿Detección en vivo durante la Partida o procesamiento de la grabación después?
- ¿Con qué técnica se reconoce cada Carta (template matching, OCR del nombre, embeddings de imagen) y de dónde salen las imágenes de referencia? El sitio LatAm devolvió 403 al pedir las imágenes directamente.
- ¿Qué pasa con la resolución, el idioma y el modo ventana o pantalla completa del cliente?
- ¿Cómo corrige el jugador una detección equivocada? Probablemente reutilizando la interfaz de registro de la Fase 1.
- ¿Qué precisión mínima hace que valga la pena frente al registro manual?

## Observaciones de las grabaciones (2026-12-08)

Muestras en `samples/grabaciones/` (ignoradas por Git), OBS, MP4 H.264 1920×1080 a 60 fps, sin reescalar:

- `2026-10-22 16-52-10.mp4` (4 min): **una** Partida. Imperial vs Rúnico, Primero, Victoria.
- `2026-10-22 20-02-56.mp4` (73 min): **unas 8 Partidas seguidas** con menús entre medio. Hay Victorias y pantallas "RESULTADO" (probablemente Derrotas) y al menos una yendo Segundo. Ninguna está registrada en la Fase 1: no hay verdad de referencia y habrá que etiquetarla a mano.

Lo que se ve en pantalla (resuelve varias incógnitas de `research.md`):

| Momento | Señal visual |
| --- | --- |
| Pantalla VS | Emblemas grandes "1.º" / "2.º", nombre de Clase en texto ("Imperial", "Rúnico", "Dimensional") con su ícono, nick y PM de ambos. |
| Mulligan | 4 Cartas con nombre, "MANTENER"/"CAMBIAR", "Juegas 1.º/2.º", "Tu rival está seleccionando...". |
| Inicio de Turno | Banner central "TU TURNO" / "TURNO DEL RIVAL" con "Evolución/Superevolución disponible en N turno(s)". También "EVOLUCIÓN DISPONIBLE" y "SUPEREVOLUCIÓN DISPONIBLE". |
| Turno en curso | Botón persistente a la derecha: azul "Terminar turno" (Turno propio) o rojo "Turno del rival". Es la señal más estable para saber de quién es el Turno. |
| Carta jugada por el Rival | Aparece **agrandada** con el nombre en la cabecera (p. ej. "Premonición" arriba a la derecha, "Arcoíris Radiante" al centro, "Destructor Ardiente" grande a la izquierda) durante ~1 s. |
| Efectos activados | Cuadros a la izquierda con **nombre de la Carta + texto del efecto** ("Shikigami Demoníaco — Aplica Carga Mágica a tu mano"), para ambos jugadores. |
| Contadores | Mano / mazo / cementerio: propios abajo a la izquierda, del Rival arriba a la derecha. PJ "x/y" sobre el botón de Turno. |
| Resultado | Victoria: "VICTORIA" en grande y después como encabezado (con "Racha de N victorias"). Derrota: "FIN DE LA BATALLA" y después el encabezado "RESULTADO" (confirmado por Luis en 3 Derrotas). Si el Rival se rinde: "Tu rival abandonó la partida." sobre la "VICTORIA". Falta ver cómo se muestra una Rendición propia. |

Otros datos de las muestras (Luis, 2026-12-08): todas las Partidas son Ranked y Rotation. Hay pocas Cartas con estilo o arte distinto, y el nombre sigue siendo el mismo. Por eso, para reconocer Cartas conviene leer el nombre antes que comparar el arte.

## Comments
