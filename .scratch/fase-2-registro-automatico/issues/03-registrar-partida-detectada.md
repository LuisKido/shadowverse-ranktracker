# 03 — Registrar en la app la Partida detectada en vivo (tracer bullet)

**What to build:** Mientras corre `live`, el detector crea y llena la Partida en curso a través de la API del backend: la abre con el mulligan, avanza los Turnos, registra las Cartas jugadas de ambos jugadores y la cierra con el Resultado y la Clase del Rival. Luis la ve llenarse en la pantalla de Registro de la Fase 1 mientras juega. Ver `spec.md`, "Decisiones › Registro en la app".

**Blocked by:** 04 — Detección en vivo mientras se juega

**Status:** ready-for-human

> Implementado y probado con la grabación corta contra una base de prueba; falta que Luis lo pruebe en una Partida real.

- [x] **Al arrancar `live`:** se elige la Lista de la sesión (por ejemplo `--lista <id>`, o la última usada) y la URL del backend. Modo Ranked y Formato Rotation, fijos.
- [x] **Partida detectada:** queda marcada como tal en la base, con una migración nueva, y la API la expone para poder filtrarla.
- [x] **Escritura:** el detector escribe solo con la API (crear Partida, avanzar Turno, registrar evento, cerrar). **Solo agrega:** nunca modifica ni reenvía lo ya enviado. El traductor (`AppRecorder`) se prueba contra la API real con el `TestClient`, sin backend corriendo.
- [x] **Clase del Rival por sus Cartas:** la define la primera Carta no neutral (ni generada) que juega el Rival; si otra la contradice, se avisa en la consola. La Partida detectada puede cerrarse sin Clase.
- [ ] **Clase del Rival por la pantalla VS:** pendiente. Solo se conocen con certeza los nombres Imperial (Swordcraft), Rúnico (Runecraft) y Dimensional (Portalcraft); faltan ejemplos de las otras Clases.
- [x] **Casos que hoy rechaza la API** (Carta propia que no está en la Lista, Partida en curso que quedó abierta antes de arrancar): el detector avisa en la consola y sigue sin caerse. Los Eventos dudosos llegan en el ticket 06.
- [ ] **Hora de cada evento:** la del momento en vivo. Con `--video`, la hora de la grabación (nombre del archivo de OBS) más el segundo del video.
- [x] **Estado de registro:** Completo si se vio el mulligan, todos los Turnos y el Resultado; si no, Incompleto.
- [x] **Prueba:** `live --video` con la grabación corta contra una base de prueba deja la misma Partida que muestra `scan` (Primero, Victoria, 13 Turnos, 18 Cartas jugadas).

## Comments

- 2026-12-08: reescrito después del grilling. Antes era `scan --importar` desde grabaciones; ahora es en vivo y por la API. La Lista se elige al arrancar (decisión de Luis).
- 2026-12-08: implementado.
  - **Backend:** columna `matches.detected` (migración 0007). Una Partida detectada puede cerrarse sin Clase del Rival y sin Resultado (`result_required` para las manuales).
  - **`AppRecorder`:** relee la Partida en curso en cada paso, así que respeta los Turnos avanzados a mano y deja de escribir si Luis la cierra o la borra.
  - **Frontend:** la pantalla Partida consulta la Partida en curso cada 2 s y muestra la marca "Detectada".
  - **Lo que todavía no está hecho:**
    - Hora del video (`--video`): todavía se usa la del momento en que se procesa.
    - Una Carta vista tarde, cuando su Turno ya pasó en la app, se avisa pero no se registra. Hace falta poder registrar en un Turno anterior (ticket 09 de la Fase 1).
  - **Prueba con la grabación corta contra una copia de la base:** Detectada, Primero, Victoria, Completa, Clase del Rival Runecraft, 13 Turnos y las 18 Cartas en sus Turnos. En la app se vio llenarse sola y volver a "Nueva Partida" al cerrarse.
