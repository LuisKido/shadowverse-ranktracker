# Spec: Fase 2 — Registro automático de Partidas

Status: ready-for-human

> Alcance acordado con Luis el 2026-12-08 (grilling). Vocabulario: ver `CONTEXT.md`. Restricción dura: ADR 0001 (solo captura de pantalla; nunca memoria ni red; no dibuja sobre el juego ni le envía entradas).

## Por qué es un paso clave

El 2026-10-22 se probó el registro manual de la Fase 1 en una Partida real. Funciona, pero **registrar a mano mientras se juega es incómodo**: obliga a desviar la atención del juego en cada Carta jugada. Por eso el registro automático pasa a ser **un paso clave del proyecto**. Sin él, cuesta sostener el volumen de Partidas que necesitan las estadísticas.

## Lo que ya prepara la Fase 1

- Cada evento guarda la hora exacta de registro en UTC, para alinear lo registrado con una grabación (OBS o Win+G) y medir la precisión de la detección.
- El modelo de Partida y eventos (jugador, Turno por jugador, Carta y tipo de evento) es el mismo que llenaría la detección automática (ADR 0003: mismo backend en Python y misma base).
- El catálogo local trae `card_image_hash` de cada Carta, que puede servir como referencia visual.

## Objetivo de esta etapa

Responder **con qué Carta, jugada en qué Turno, gano más** (winrate por Carta y Turno, ticket 11 de la Fase 1). Comparar contra las alternativas de la mano o según el estado del campo queda para cuando haya datos que lo justifiquen.

Orden de trabajo: **03 de la Fase 2** (guardar la Partida detectada) → **09 de la Fase 1** (historial, corrección y Revisión) → **10 y 11 de la Fase 1** (Dashboard y estadísticas por Carta y Turno).

## Decisiones

### Detección

- **En vivo, sin OBS.** El comando `live` captura la ventana del juego (Windows Graphics Capture) y corre en una consola aparte. Arrancarlo desde la app queda para después.
- **Observar, no simular.** Lo registrado sale siempre de lo que se ve en pantalla; los datos de las Cartas solo sirven para ponerle nombre a lo visto.
- Se detectan el Orden de turno, los Turnos, las **Cartas jugadas** de ambos jugadores, la **Mano inicial** (con lo Conservado, Devuelto y los Reemplazos), la **Clase del Rival** y el Resultado.
- **Clase del Rival:** OCR del nombre de Clase en la pantalla VS. Cada Carta no neutral que juega el Rival la confirma o la define si no se leyó. Si chocan, es un Evento dudoso.
- La misma lógica procesa grabaciones (`--video`), que sirven para validar.

### Registro en la app

- Es una **Partida detectada**: queda marcada como tal para poder filtrarla en las estadísticas.
- El detector escribe **a través de la API del backend**, nunca directo a la base: la Partida en curso aparece en la pantalla de Registro de la Fase 1 y se llena mientras se juega.
- **Lista:** se elige al arrancar `live` y vale para toda la sesión. **Modo y Formato:** siempre Ranked y Rotation.
- **Solo agrega.** El detector nunca modifica ni reenvía lo que ya envió, así que las correcciones de Luis siempre ganan. Si después cambia de opinión (por ejemplo, un Turno reinterpretado), lo registra como Evento dudoso.
- La Partida se cierra sola al ver el Resultado.

### Revisión

- **Eventos dudosos** (6 tipos):
  1. Una Carta jugada cuya cabecera se vio, pero cuyo nombre no está en el catálogo.
  2. Una Carta de la Mano inicial ilegible.
  3. La Clase del Rival ilegible, o en conflicto con sus Cartas.
  4. Turnos que no cuadran (el mismo jugador dos veces seguidas, o un número de Turno que salta).
  5. El mulligan o el Resultado no se vieron.
  6. Una Carta del **registro de efectos** (abajo a la izquierda) que no se vio jugar en ese Turno. Ver "Registro de efectos" más abajo.
- Los tipos 1 a 3 y el 6 guardan **la imagen** del momento; el 4 y el 5 son avisos sin imagen. Los eventos seguros no guardan imagen.
- **Registro de efectos:** el juego lista abajo a la izquierda cada efecto que se activa, con el nombre de la Carta sobre una barra azul (mía) o roja (del Rival) y su texto, y lo deja varios segundos. Es una **confirmación**, no la fuente de las jugadas: solo salen las Cartas con efecto, y también salen efectos que no son jugadas (Última Voluntad, efectos al evolucionar, habilidades que se activan solas). Si una Carta aparece ahí y el detector no la vio jugarse en ese Turno, queda un Evento dudoso del tipo 6. Propuesto por Luis en la tercera Partida en vivo, cuando Odin salió en el registro y no como jugada.
- **"Faltó algo":** para lo que el detector no vio (por ejemplo, el Odin de la primera prueba en vivo). Desde la app, o con la tecla G en la consola, crea un Evento dudoso con las imágenes de los últimos 30 segundos.
- **Cómo se revisa.** En el detalle de la Partida, cada Evento dudoso se resuelve como **Correcto**, **Corregido** (otra Carta, otro jugador u otro Turno) o **No pasó** (falso positivo). Los eventos seguros no quedan pendientes, pero se pueden editar.
- **Estado de registro.** La Partida queda **Incompleta** mientras tenga Eventos dudosos sin revisar o le falten datos irrecuperables (mulligan, Resultado). Pasa a **Completa** al resolverlos.
- **Imágenes.** Se guardan fuera de Git junto con la resolución de Luis y sirven como casos de test etiquetados: los "No pasó" son ejemplos de falso positivo. Cómo limpiarlas queda pendiente.

### Combate y Estado del campo (2026-12-09, Luis)

- **Para qué.** Luis quiere que la app sea **un coach**, que diga si en un Turno conviene jugar tal Carta o no. Por eso se guardan **los eventos en bruto**, cada uno con su Turno:
  - Seguidor destruido;
  - daño al líder;
  - Ataque.

  Las estadísticas se arman después, cuando haya datos.
- **Ambos jugadores**, tanto los Seguidores destruidos como el daño.
- **Nombres por el arte.** En el campo los Seguidores no muestran su nombre. Se descargan las imágenes de las Cartas del sitio LatAm (normal y evolucionada) y se compara el arte del retrato. Las imágenes van fuera de Git, en caché local, igual que el catálogo (ADR 0002). Los candidatos se acotan a tu Lista, las Cartas de la Clase del Rival, las neutrales y las Cartas generadas, para que la comparación sea rápida.
- **Entrega en tres partes**, cada una probada antes de la siguiente:
  1. **Lector del campo:** los Seguidores de cada fila con su ataque, defensa y nombre, y la defensa de los líderes.
  2. **Eventos simples:** Seguidor destruido y daño al líder.
  3. **Ataques deducidos:** quién atacó a quién, a partir de los cambios de defensa (el atacante pierde el ataque del objetivo y el objetivo pierde el del atacante).
- **Causa de la salida del campo.** Un Seguidor que desaparece se registra siempre.
  - **Con efecto:** si justo antes salió en el **registro de efectos** una Carta cuyo texto destruye, destierra o devuelve a la mano, se le atribuye a esa Carta, con ese modo de salida.
  - **Sin efecto, en combate:** si recibió daño en un Ataque, lo destruyó su atacante.
  - **Sin explicación:** queda como destruido sin causa.
- **Ataque ambiguo:** solo se registra si la deducción da una única combinación. Si no, va al log hasta que existan los Eventos dudosos (ticket 06).
- **Material para desarrollar:** cuadros puntuales de la grabación larga del 2026-10-22. Luis valida los resultados.

### Tablero en vivo (2026-12-09, Luis)

- **Para qué.** Durante la Partida, la pantalla Partida deja de ser solo para corregir y pasa a ser **un tablero de coach**. Muestra la vida de los líderes, el campo, lo que el Rival suele jugar en su próximo Turno, tu Mazo con las probabilidades de robo y, más adelante, tu mano. Se mira en otra ventana o monitor (ADR 0001: nada sobre el juego).
- **Corrección a un clic (P5).** "Faltó una Carta" y "Lo registrado" pasan a un panel plegable "Corregir". El cierre de la Partida queda como está.
- **Estado en vivo.** Igual que el Mulligan en vivo (ticket 10), `live` le manda a la app lo que ve, la app lo guarda **en memoria** y la pantalla lo consulta cada 2 s. Lo que se guarda en la base sigue siendo lo de siempre: Turnos, Cartas y Mulligan.
- **Posible jugada del Rival (P3):** sale **solo de tu historial** contra esa Clase, y de la Etiqueta del Rival si se la pusiste. El meta de Tieralis queda fuera.
- **Tus métricas (P4):** una insignia solo cuando la diferencia es notable ("▲ en T3 se asocia con ganar"). Los números completos van al pasar el mouse.
- **Tu mano (P1):** primero **inferida** de lo registrado (Mulligan, Cartas jugadas y añadidas). El Mazo se rastrea a partir de eso. Después se **lee en pantalla**.
- **Probabilidades de robo (P2):** las Cartas que quedan en tu Mazo agrupadas por coste, con las copias que quedan y la probabilidad de robarlas, destacando el coste de tu próximo Turno.
- **Orden (P6):**
  1. Ticket 12: líderes, campo y posible jugada del Rival.
  2. Ticket 13: tu Mazo y las probabilidades de robo.
  3. Ticket 14: leer tu mano.

  Cada uno se prueba en una Partida real antes del siguiente.

### Validación

1. **Base de prueba:** la grabación corta más 2 o 3 Partidas del video largo, procesadas con `live --video` contra una base aparte, para probar el flujo completo (API, Eventos dudosos, Revisión).
2. **Base real:** solo la grabación corta, que Luis ya revisó. El resto de las grabaciones queda como material de validación.

## Etapa siguiente (fuera de este alcance)

Para cuando las estadísticas muestren qué falta. Lo encontrado el 2026-12-08:

- **Estado del campo:** los Seguidores de cada lado con nombre, ataque y defensa, la defensa de los líderes y los PP, tomados al inicio de cada Turno. La idea es **observar**: contar los Seguidores de cada fila por sus insignias de ataque y defensa, y nombrar los que aparecen con el catálogo. Cada Carta trae `atk`, `life` y `related_card_ids`, las Cartas generadas que crea (por ejemplo, la Lancera Luminosa y su Caballero). El texto del efecto (`skill_text`) es libre, sin estructura, así que simular efectos equivaldría a escribir el motor del juego. Riesgos: leer las insignias durante las animaciones, y que el juego recentra los Seguidores.
- **Efectos activados:** a la izquierda aparecen cuadros con el nombre de la Carta y el texto del efecto, durante 1 a 6 s, para ambos jugadores, y el OCR los lee bien ("Majestad de Coronacero | Invoca un Caballero de Acero y un Caballero."). Hay que separarlos del panel de detalle, que sale en la misma zona.
- **Ataques y destrucciones:** **no hay texto** cuando muere un Seguidor ni cuando ataca. Solo se ven el número de daño, que el Seguidor desaparece y que la defensa del líder baja. Saber qué Seguidor murió exige seguirlo en el campo. El log de partida (ícono de documento a la izquierda) no sirve, porque Luis no lo abre mientras juega.
- **Mano por Turno:** necesaria para comparar contra las alternativas. Tu mano se ve abajo con los nombres.
- **2026-12-09, Luis:** hay que empezar ya a registrar las **Cartas añadidas a la mano**, los **Ataques** y los **Seguidores destruidos**. Pasa al ticket 09; los Ataques y las destrucciones dependen del Estado del campo.
- **Evoluciones y Superevoluciones:** requieren saber qué Seguidor evolucionó.
- **Arrancar la detección desde la app** y **limpiar las imágenes revisadas**.
- **Cartas que quedan en el Mazo (idea de Tieralis, 2026-12-09):** pasa al ticket 13 ("Tablero en vivo"). Las copias que quedan de cada Carta de la Lista y la probabilidad de robar cada una, actualizadas con cada robo. Hace falta leer los robos (la mano), que hoy no leemos. Ante la duda, mostrar "desconocido" o un rango ("2–3 copias") en vez de un número que parezca cierto.
- **Logs del juego (revisado 2026-12-09):** Tieralis dice leer los logs que el juego escribe en la PC. Los `Player.log` de `AppData\LocalLow\Cygames\ShadowverseWB` y `...\ShadowverseWBLatinAmerica` solo traen mensajes del motor (`logLevel:Suppress`), sin jugadas, robos ni resultados. Por ahí no hay nada que leer; si eso cambiara, leer un archivo del disco no es memoria ni red, pero habría que revisar el ADR 0001.

## Observaciones de las grabaciones (2026-12-08)

Muestras en `samples/grabaciones/` (ignoradas por Git), OBS, MP4 H.264 1920×1080 a 60 fps, sin reescalar:

- `2026-10-22 16-52-10.mp4` (4 min): **una** Partida. Imperial vs Rúnico, Primero, Victoria.
- `2026-10-22 20-02-56.mp4` (73 min): **unas 8 Partidas seguidas** con menús entre medio. Hay Victorias y pantallas "RESULTADO" (probablemente Derrotas) y al menos una yendo Segundo. Ninguna está registrada en la Fase 1: no hay verdad de referencia; Luis confirmó a mano los Resultados de 3 Derrotas.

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


Primera prueba en vivo (2026-12-08): se capturó la ventana `ShadowverseWBLatinAmerica.exe` a 1920×1080. El detector vio bien el mulligan, el Orden de turno, los 15 Turnos, la Victoria y 13 Cartas jugadas, pero no detectó el Odin, Destino Crepuscular de Luis en su T7.

## Comments
