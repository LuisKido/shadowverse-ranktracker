# 18 — Jugadas leídas dos veces, a 2–4 s

**What to build:** Que una Carta jugada una vez no quede registrada dos veces. Hoy, dos lecturas de la misma Carta en grande cuentan como una sola jugada solo si están a menos de `SAME_PLAY_WINDOW` (1 s, en `vision/plays.py`).

**Blocked by:** —

**Status:** needs-triage

## Casos (Luis confirmó en la repetición que jugó una sola copia)

| Partida | Carta | Lecturas |
|---|---|---|
| #34, tu T7 | Páramo de la Destrucción (amuleto) | 04:14 y 04:18 |
| #34, tu T9 | Soprano Devastadora (hechizo) | 06:01 y 06:05 |
| #34, tu T10 | Suplicante de la Destrucción (seguidor) | 06:38 y 06:40 |
| anterior, tu T5 | Sylvia, Ejecutora del Jardín | 1:54:44 y 1:54:46 |

- Con el Páramo de más, Tu Mazo marcó "jugada más veces que sus copias". La lista tiene 3 copias y se leyeron 4.
- Los tres duplicados de la #34 se borraron a mano.

## Hipótesis

1. **El juego vuelve a mostrar la Carta en grande cuando se activa su efecto.** Por ejemplo, el Páramo al jugar otra Carta, o la Soprano al resolver. Es la más probable: son 2–4 s, lo que dura la animación del efecto.
2. Luis pasa el mouse sobre la Carta jugada y el juego la agranda (inspección).

Para confirmarlo hace falta una captura con G justo después de jugar un Páramo.

## Opciones

- **a)** Subir `SAME_PLAY_WINDOW` a ~5 s para la misma Carta. Es simple, pero dos copias jugadas en menos de 5 s quedarían como una sola jugada. ¿Pasa en la práctica?
- **b)** Distinguir por la imagen: la Carta del efecto se ve en otra posición o tamaño que la jugada (depende de la captura).
- **c)** Confirmar con los PP: una segunda jugada real gasta PP. Depende de leer los PP, que hoy no se leen.

## Criterios de aceptación

- [ ] Test con avistamientos a 2–4 s de la misma Carta → una sola jugada.
- [ ] Sigue registrando dos copias jugadas en Turnos distintos y, si se elige a), lo que Luis decida para dos copias en el mismo Turno.
