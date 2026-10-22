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

## Comments
