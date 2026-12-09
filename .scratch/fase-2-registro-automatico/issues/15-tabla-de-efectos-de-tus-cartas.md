# 15 — Tabla de efectos de tus Cartas

**What to build:** un archivo de efectos, escrito a mano, solo para las Cartas de tus Mazos. Con él, a partir de una jugada detectada, la app deduce lo que hoy no ve o ve mal:

- los **robos por efectos**, para que "Tu Mazo" y "Tu mano" (ticket 13) dejen de ser aproximados;
- las **búsquedas en el Mazo**, como una copia menos en el Mazo;
- las **Cartas generadas** que entran a tu mano, sin leerlas en pantalla;
- las **Fusiones**: Sinciro y otras Cartas con Fusión salen en grande sin jugarse, y hoy se registran como jugadas.

La jugada sigue detectándose en pantalla, porque es lo que dispara el efecto. El archivo solo deduce lo que viene después.

**Blocked by:** 13 — Tablero en vivo: tu Mazo y probabilidades de robo (hecho; falta la prueba en una Partida real)

**Status:** ready-for-agent

## Decisiones (triadas con Luis, 2026-12-09)

1. **El archivo vive en el repo:** `backend/ranktracker/card_effects.json`, versionado y cubierto por tests. Es JSON y no YAML (Luis, 2026-12-09): no suma una dependencia, y el campo `name` reemplaza a los comentarios y permite validar el id contra el catálogo. Se usa la opción más simple; una pantalla para editarlo queda para después, si hace falta.

2. **Campos por Carta** (por `base_card_id`, con el nombre como comentario):
   - `draws`: cuántas roba al jugarse;
   - `searches`: qué busca en el Mazo (por nombre, o por coste y tipo);
   - `generates`: qué Cartas generadas pone en tu mano;
   - `conditional`: el efecto solo pasa con una condición (Potenciar, Cristalizar, "si tienes X").

   Se agrega un campo solo cuando una Carta concreta lo pida.

3. **La Fusión sale del catálogo, no del archivo.**
   - La fuente del catálogo trae `skill_text`, con las palabras clave marcadas (`<color=Keyword>Fusión</color>`). Hoy no se guarda.
   - Se guarda al sincronizar, y una Carta tiene Fusión si su texto lleva esa palabra clave.
   - Lo mismo sirve después para otras palabras clave.

4. **Borrador automático del archivo:**
   - Un script lo genera para las Cartas de tus Listas (hoy 42 distintas), leyendo "Roba N cartas", "Agrega X a tu mano" o "de tu Mazo" en `skill_text`, y usando `related_card_ids` para las generadas.
   - Se revisa con Luis Carta por Carta, sobre todo las condicionales.
   - Se empieza por Sinciro, Páramo de la Destrucción y Sylvia.

5. **Cuándo se aplica un efecto:**
   - Los efectos sin `conditional` se aplican al jugarse la Carta.
   - Los condicionales, solo cuando el **registro de efectos** en pantalla lo confirma (spec, "Registro de efectos": abajo a la izquierda, con el nombre de la Carta y su texto, leído por OCR).

6. **Una Carta con Fusión sale en grande:**
   - **Si es un Seguidor:** se cruza con el campo (ticket 12). Si en unos segundos aparece de tu lado un Seguidor con ese nombre, fue jugada. Si no aparece, fue Fusión, y también si tu campo estaba lleno, porque entonces no se puede jugar un Seguidor. El margen de segundos se fija al implementar, según la frecuencia de lectura del campo.
   - **Si es un Amuleto:** queda dudosa con ⚠ hasta que se lean los Amuletos del campo (ticket 16).
   - **La decisión se guarda** en el evento en el momento de detectarla, porque el campo solo vive en memoria y no se puede recalcular después.
   - **Una Fusión no es una jugada:** no cuenta en ninguna estadística y se ve en "Lo registrado" como Fusión.
   - **Limitación conocida:** la Fusión se lleva Cartas de tu mano sin decir cuáles, y la mano inferida las sigue contando.

7. **Lo deducido se ve y cuenta:**
   - **En "Lo registrado"**, bajo la jugada y marcado como deducido: "Sylvia → robaste 1 (efecto)".
   - **Se calcula con el archivo cada vez**, sin guardarlo: corregir el archivo corrige también las Partidas pasadas.
   - **En los números:**
     - las Fusiones no son jugadas;
     - las Cartas buscadas o generadas cuentan como "en tu mano" ("Sabes que tienes", con sus estadísticas del Turno);
     - los robos por efectos y las búsquedas ajustan "Tu Mazo" y sus probabilidades.
   - Una estadística nueva sobre efectos (por ejemplo, el winrate cuando una Carta roba o busca) queda fuera; sería otro ticket, si Luis la pide.

8. **Cartas sin datos en el archivo:** se comportan como hoy, con los robos que faltan inferidos como "robos por efectos". "Tu Mazo" dice cuántas Cartas de tu Lista no tienen datos.

9. **Partidas pasadas:**
   - Las jugadas ya registradas de Cartas con Fusión pasan a dudosas con ⚠ y dejan de contar. Por ejemplo, las 35 de Sinciro, la mayoría probablemente Fusiones.
   - Antes se respalda la base en `samples/respaldos/`.
   - Las que sí se jugaron se confirman cuando exista la edición del historial (ticket 09 de la Fase 1).

## Qué resuelve y qué no

| Resuelve | No resuelve |
| --- | --- |
| Cuántas Cartas robaste por efectos | Qué Carta robaste por un efecto |
| Que una búsqueda saca una copia del Mazo | Cuál copia buscó, si hay varias candidatas |
| Cartas generadas en tu mano | La mano del Rival |
| Fusión leída como jugada (Seguidores) | Qué Cartas se llevó la Fusión de tu mano |
| Efectos condicionales confirmados por el registro | Condicionales que el registro no mostró |

## Tareas

- [x] Guardar `skill_text` en el catálogo al sincronizar (migración Alembic) y deducir las Cartas con Fusión. Tests.
- [x] Formato y carga de `card_effects.json`, con validación (ids que existen, campos conocidos). Tests.
- [x] Script del borrador para las Cartas de tus Listas; revisarlo con Luis.
- [x] Fusión en vivo: cruzar con el campo, guardar la decisión en el evento y mostrar "Fusión" en "Lo registrado". Tests.
- [x] Efectos deducidos en "Lo registrado" y en "Tu Mazo" / "Tu mano" (robos, búsquedas, generadas, aviso de Cartas sin datos). Tests.
- [ ] Condicionales: aplicarlos solo con la confirmación del registro de efectos. Tests. **Bloqueado:** `live` todavía no lee el registro de efectos (ticket 06); mientras tanto no se aplican.
- [x] Partidas pasadas: respaldo y marcar dudosas las jugadas de Cartas con Fusión.
- [ ] Probar en una Partida real.

## Avance (2026-12-09)

- **Catálogo:** guarda `skill_text` y `related_card_ids` (migración 0010; esta última sale de `data.cards[id]` de la respuesta del sitio). `ranktracker.card_effects` lee las habilidades: una palabra clave seguida de ":" es una habilidad de la Carta, y una que solo se menciona no lo es. `/api/cards` devuelve `has_fusion`.
- **Fusión en el catálogo real:** entre las Cartas de tus Listas, solo la tienen Sinciro y Corte Retornante. Páramo de la Destrucción y Sylvia no la tienen: sus jugadas de más deben venir de otra cosa, quizá la Última Voluntad de Páramo o la Evolución de Sylvia mostradas en grande. Hace falta verlo con una captura con G (ticket 06).
- **El registro de efectos todavía no se lee:** `card_reader.py` solo lo distingue para ignorarlo. Mientras no se lea (ticket 06), los efectos condicionales no se confirman y se comportan como hoy.
- **Formato:** cada Carta tiene una lista de `effects`, porque una Carta puede tener varios con distinto momento (Páramo: Aparición y Última Voluntad). Cada efecto lleva `draws`, `searches`, `generates`, `banishes_duplicates`, `conditional` y `note`.
- **Borrador:** `python -m ranktracker.card_effects_draft` agrega las Cartas de tus Listas que falten, sin tocar las que ya están. Cada Modo es un efecto aparte. Lo que toca el Mazo y no entiende queda marcado REVISAR.

### Revisión del borrador con Luis

1. **Losa de las Tribulaciones** destierra los duplicados de tu Mazo: después de jugarla queda 1 copia de cada Carta que esté en el Mazo. Se agregó `banishes_duplicates`. No se sabe cuáles de las desconocidas de tu mano son segundas copias, así que el Mazo queda aproximado.
2. **Amelia y Rosé:** basta con "busca un Seguidor", sin saber cuál.
3. **Corte Retornante, un Hechizo con Fusión:** cuenta como jugada solo si su efecto aparece en el registro de efectos. Un Hechizo lanzado deja su efecto ahí y una Fusión no. Hasta que se lea el registro, queda dudosa con ⚠.
4. **Teatro de Títeres:** la Marioneta del final de Turno cuenta solo cuando el registro la confirme.

### Fusión en vivo y efectos aplicados (2026-12-09)

- **Fusión (`ranktracker/fusion.py`):**
  - `live` marca sus jugadas con `seen: true`. Una jugada vista de una Carta con Fusión queda en `match_events.fusion` (migración 0011):
    - `pending`: espera el campo;
    - `fusion`: no es jugada;
    - `unconfirmed`: no se pudo saber.
  - Para un Seguidor:
    - si en 8 s aparece uno más con ese nombre del lado de quien jugó, es jugada;
    - si llegó un campo después y no aparece, es Fusión;
    - si no llegó campo, queda dudosa;
    - con ese lado lleno (5), es Fusión al instante.
  - Un Amuleto o un Hechizo queda dudoso.
  - Se resuelve con cada campo que manda `live` y con cada consulta del tablero.
  - Al cerrar la Partida, lo pendiente queda dudoso.
  - Una jugada anotada a mano es jugada.
  - En "Lo registrado" se ve "Fusión · Sinciro…".
  - Ninguna de esas jugadas cuenta en las estadísticas.
- **Efectos aplicados:**
  - Las jugadas que cuentan aplican sus efectos sin condición:
    - los robos y las búsquedas por tipo suman robos por efectos;
    - las búsquedas por nombre sacan esa Carta del Mazo y la ponen en tu mano;
    - las generadas van a tu mano ("Sabes que tienes", con sus estadísticas);
    - Losa deja 1 copia de cada Carta.
  - Si `live` además ve llegar a la mano lo que un efecto ya puso ahí en ese Turno, se cuenta una vez.
  - "Lo registrado" muestra bajo la jugada lo deducido: "Suplicante → a tu mano: Collar Dorado".
  - "Tu Mazo" dice cuántas Cartas de tu Lista no tienen datos.
  - Los tests usan sus propios efectos, no el archivo real.
- **Partidas pasadas:** se respaldó la base en `samples/respaldos/ranktracker-antes-fusiones.db`. Se marcaron dudosas 82 jugadas de Partidas detectadas:
  - Sinciro: 35 tuyas y 13 del Rival;
  - Corte Retornante: 21 tuyas y 13 del Rival.
- **Probado** en un backend de prueba con una copia de la base: lo deducido, la mano, la jugada pendiente, la dudosa y la Fusión.
