# 17 — Turnos falsos: el botón de Turno tarda más de 4 s en cambiar

**What to build:** Que un botón de Turno atrasado no cree Turnos que no existieron. Hoy, después del cartel "TU TURNO", el detector ignora durante `BUTTON_LAG` (4 s) el botón que todavía muestra el Turno del Rival. Si el botón tarda más, aparecen dos Turnos falsos: uno del Rival de ~1 s y otro tuyo nuevo.

**Blocked by:** —

**Status:** hecho; falta probarlo en una Partida real

## Lo que pasó (Partida #34, 2026-12-09, Dimensional, Primero, Victoria)

| Salida de `live` | Lo que pasó de verdad (Luis, en la repetición) |
|---|---|
| 06:30 Yo T10 · 06:34 Rival T10 · 06:35 Yo T11 → Suplicante, Odin | Un solo Turno tuyo (T10): jugó Suplicante y Odin |
| 07:24 Yo T12 · 07:29 Rival T12 · 07:30 Yo T13 → Axia, La Tenaz | Un solo Turno tuyo (T11): jugó Axia y La Tenaz y ganó |

- El salto llega 4–5 s después del cartel, justo cuando termina `BUTTON_LAG`.
- Pasó al final de la Partida, con varios Páramo en el campo. Probablemente sus efectos de inicio de Turno atrasan el botón.
- **Consecuencias:**
  - la Partida quedó con 13 Turnos tuyos en vez de 11;
  - Tu Mazo contó 2 robos de más;
  - las jugadas quedaron en Turnos corridos.
- El registro de la #34 se corrigió a mano. Respaldo: `samples/respaldos/ranktracker-antes-arreglo-34.db`.

## Propuesta

En `timeline._OpenMatch`, en vez de un tiempo fijo: después de un cartel, ignorar el botón que lo contradiga hasta ver una vez el botón del mismo jugador que el cartel. El cartel siguiente reinicia la regla.

- **Riesgo:** si un cartel se lee mal, el botón quedaría ignorado hasta el cartel siguiente. Hay que medirlo con las grabaciones de los fixtures.
- **Alternativa:** subir `BUTTON_LAG` a ~8 s. Es más simple, pero vuelve a fallar si una animación dura más.

## Criterios de aceptación

- [x] Test con muestras: cartel "me", 5 s de botón "opponent", después botón "me" → un solo Turno tuyo.
- [ ] Las grabaciones (ticket 08) siguen dando los mismos Turnos. Los 452 tests del backend pasan, pero ninguno usa una grabación real con Turnos. Falta que Luis lo confirme en una Partida en vivo o con `live --video`.

## Hecho (2026-12-09)

- **Regla nueva** en `vision/timeline.py` (`_OpenMatch.add_button`): después de un cartel, el botón que lo contradice se ignora hasta que muestre una vez al jugador del cartel.
- **Tope:** `BUTTON_LAG` subió a 15 s y ahora solo funciona como tope, para que un cartel mal leído no deje el botón ignorado para siempre.
- **Tests** en `tests/test_vision_timeline.py`:
  - el caso de la #34: botón atrasado 5 s → un solo Turno;
  - el botón vuelve a cambiar Turnos apenas coincide con el cartel;
  - un cartel mal leído deja de silenciar el botón después del tope.
- Para usarlo en vivo hay que reiniciar `live`, no el backend.
