# Investigación: viabilidad del registro automático (Fase 2)

Fecha: 2026-10-22

## Resumen

- **Es viable por captura de pantalla, por etapas.** La "cabecera" de la Partida (Orden de turno, Clase del Rival, Resultado) se lee de pantallas grandes y estáticas: la pantalla VS muestra "1.º"/"2.º" y la Clase en texto, y la final dice "VICTORIA". Ya existe una herramienta abierta y compatible con ADR 0001 que lo hace ([SVWB-Analyzer](https://github.com/zrecordy1003/SVWB-Analyzer): Windows Graphics Capture + template matching + OCR).
- **Las Cartas jugadas son el problema abierto.** Ninguna herramienta pública compatible con ADR 0001 reconoce Cartas jugadas en SVWB. La única que lo logra en vivo ([Sephie's Lab](https://github.com/DaydreamStarRiver/ShadowverseTracker)) **lee la memoria del proceso** y viola ADR 0001. Tampoco hay fuente oficial que muestre cómo aparece en pantalla la Carta que juega el Rival.
- **El Registro de batalla tiene una pestaña "Jugadas"** con las Cartas jugadas por ambos jugadores (ayuda oficial). No sabemos si indica el Turno de cada Carta ni cómo se ve.
- **Las repeticiones del cliente son oficiales** (hasta 30 Partidas online). Permiten jugar sin distracción y procesar después, reproduciendo la Partida mientras se captura la ventana.
- **Imágenes de referencia resueltas.** La URL es `https://latam.shadowverse-wb.com/uploads/card_image/es419/card/{card_image_hash}.png` y responde 200 sin cabeceras especiales (PNG 530×687 con el nombre en español impreso). El arte evolucionado está en `evo.card_image_hash`, con la misma ruta. El 403 anterior casi seguro era una ruta mal formada: S3 responde 403 a claves inexistentes.
- **Evolución y Superevolución son fáciles de detectar en ambos jugadores**: los indicadores PE (amarillo) y PSE (morado) de cada líder pierden un rombo. El Seguidor objetivo se identifica comparando la casilla que cambió con el arte evolucionado.
- **Captura recomendada**: [`windows-capture`](https://github.com/NiiightmareXD/windows-capture) (WGC por ventana, MIT, mantenido), con el juego en ventana o sin bordes. Plan B: `dxcam` 0.3.0 si hace falta pantalla completa exclusiva. `winsdk` está abandonado y `mss` no captura ventanas.
- **Reconocimiento recomendado**:
  - Template matching sobre una imagen normalizada (p. ej. 1280×720) para los elementos fijos de la UI.
  - OCR del nombre impreso de la Carta + *fuzzy matching* contra los 241 nombres del catálogo (lista cerrada).
  - ORB/SIFT sobre el arte cuando no se ve el nombre.
  - CLIP solo como plan C.
  - OCR: Tesseract `spa` con preprocesado es lo más simple de instalar. Windows OCR es liviano, pero su uso sin paquete MSIX no está verificado.
- **Recomendación de orden**: (1) Orden de turno + Clase del Rival + Resultado; (2) Mulligan (4 Cartas grandes y fijas); (3) Evolución/Superevolución; (4) Carta jugada, empezando por las del jugador y luego las del Rival. Todo **desde grabaciones de OBS** primero (TDD con videos reales y medición contra el registro manual de la Fase 1), y en vivo después con el mismo detector.
- **ToS**: los términos LatAm (vigentes desde el 6 oct 2026) prohíben herramientas externas "que afecten a los Servicios", la ingeniería inversa, el acceso a "servidores y sistemas de red", "combinar los Servicios con otro software" y la "automatización abusiva, uso de bots". No mencionan la captura de pantalla. Las Pautas de contenido y el "Modo Streamer" muestran que Cygames contempla la captura, la grabación y la transmisión. ADR 0001 sigue siendo coherente; conviene además **no dibujar overlays sobre el juego ni enviarle clics**.
- **Mayores riesgos e incógnitas**:
  - Cómo se ve la jugada del Rival y el banner de Turno (no verificado; hacen falta grabaciones).
  - Estilos de carta, Cartas prémium y totalmente animadas, que alteran el arte.
  - Precisión del OCR sobre la tipografía del juego.
  - Comportamiento de WGC en pantalla completa exclusiva.
  - Copiar imágenes del sitio no tiene permiso explícito (art. 5(3)); mantenerlas solo como caché local.

## 1. Qué muestra el juego en pantalla

Fuentes principales: la guía oficial de batalla del sitio LatAm ([es-419/system/cardbattle/battle](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/)) y su versión global ([en/system/cardbattle/battle](https://shadowverse-wb.com/en/system/cardbattle/battle/)), con sus capturas oficiales en español, más las 7 capturas que Cygames publica en la ficha de Steam del cliente LatAm (app 4583630, "Shadowverse WB Latin America", lanzado el 5 oct 2026 según la [API de Steam](https://store.steampowered.com/api/appdetails?appids=4583630&l=spanish)). Las capturas de Steam están en inglés aunque sean de la ficha LatAm; las de la guía LatAm están en español.

| Momento | Qué se ve (fuente) | Utilidad para visión | Confianza |
|---|---|---|---|
| **Inicio de Partida / Orden de turno** | Pantalla "VS" con ambos líderes, el nombre de la Clase en texto ("Forestal", "Dimensional"), el nombre del líder y un emblema grande "1.º" / "2.º" para cada lado. La guía dice: "Verás a tu líder y el orden de turno en la pantalla de inicio de batalla" y "El jugador que va primero se decide al azar cuando comienza la partida" ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/), imagen `assets/images/slide_2.CFTcyNjVKPTQOKPLv7mb.jpg`; en inglés "1st"/"2nd" en la captura de Steam `ss_2d503fd2…`). | Muy alta: pantalla estática, texto grande, un solo fotograma basta para Orden de turno **y** Clase del Rival (texto o ícono de Clase). | Alta (oficial) |
| **Mulligan** | Panel con 4 Cartas completas (arte + nombre en español sobre el marco), zonas "CAMBIAR" y "MANTENER", botón "Aceptar", aviso "Tu rival está seleccionando." y un recuadro "Es tu turno 2.°" ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/), `slide_3.DJdOkwX4EHCrhMADAKvX.jpg`). Reglas: "Cada jugador roba cuatro cartas de su mazo al inicio de la partida" y "Puedes elegir cualquiera de esas cuatro cartas para cambiarlas una vez". | Alta: las 4 Cartas aparecen grandes y en posiciones fijas; el recuadro "Es tu turno 1.°/2.°" confirma el Orden de turno. Ver qué se cambió exige comparar antes/después de "Aceptar". | Alta (oficial) |
| **Tablero en juego** | Líder propio abajo y del Rival arriba; defensa junto al retrato; contador de PJ ("PJ 10/10"); botón "Terminar turno"; contadores de mano/mazo/cementerio en las esquinas; mano propia abajo a la derecha con nombre de cada Carta en letra pequeña; botón de **Registro de batalla** (ícono de documento) a la izquierda ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/), `howto.CJFcOVI9mAxNsX8GVucd.jpg`). | Media: los contadores numéricos (mano, mazo, cementerio, PJ, defensa) son OCR fácil de dígitos y permiten inferir eventos (p. ej. la mano del Rival baja en 1 y su cementerio sube → jugó un hechizo). | Alta (oficial) |
| **Puntos de Evolución / Superevolución** | Junto a cada líder hay un indicador amarillo (PE) y uno morado con alas (PSE). Muestran los puntos restantes como rombos y, antes de desbloquearse, un número de turnos restantes ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/), `slide_6…`, `slide_7…`). La guía: PE desde el 5.º Turno propio si se juega primero, 4.º si segundo; Superevolución "durante el séptimo turno, si juegas primero, o el sexto turno, si juegas segundo"; cada tipo se usa 2 veces por Partida ([guía global](https://shadowverse-wb.com/en/system/cardbattle/battle/)). | Alta: detectar que un indicador pierde un rombo es una señal simple y robusta de Evolución/Superevolución **de cualquiera de los dos jugadores**. Identificar el Seguidor objetivo es más difícil (ver abajo). | Alta (oficial) |
| **Evolución (animación)** | La Carta en el campo muestra "+2 +2" (Evolución) o "+3 +3" (Superevolución) y cambia su arte al evolucionado (`slide_6`, `slide_7`). La Superevolución dispara además una animación a pantalla completa con la Carta agrandada (nombre visible arriba) y el líder (captura de Steam `ss_0f49783e…`). | Media-alta: el arte evolucionado está en el catálogo (`evo.card_image_hash`, ver §3), así que el Seguidor objetivo se puede reconocer comparando la casilla del campo que cambió. | Alta para la UI; la animación de Evolución simple no está documentada en detalle. |
| **Panel de información de Carta** | Al seleccionar una Carta aparece arriba a la izquierda un panel con costo, **nombre en texto** ("Glade, Guardia del Bosque Aromático"), Clase, stats y habilidades (`slide_6`, `slide_7`). | Útil solo si el jugador selecciona la Carta; no sirve para las jugadas del Rival. | Alta (oficial) |
| **Registro de batalla** | "Registro de batalla: Puedes consultar este registro para ver el historial de una partida en curso" ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/)); en inglés "You can review the history of an ongoing match through this log" ([guía global](https://shadowverse-wb.com/en/system/cardbattle/battle/)). La ayuda oficial detalla sus pestañas: "Registro" (todas las acciones desde el inicio, "solo puede mostrar hasta 60 acciones"), **"Jugadas"** ("Consulta qué cartas has jugado durante la partida y qué cartas ha jugado tu rival"), "Destruidas" y "Estadísticas" (JSON de ayuda LatAm `https://latam.shadowverse-wb.com/web/System/helpList`, `Lang: es`, tema "Registro de batalla"). | Potencialmente la fuente más completa: lista de Cartas jugadas por ambos jugadores en una pantalla estática, ideal para OCR/matching. Pero hay que abrirlo a mano (o en la repetición), y la pestaña "Registro" se corta a 60 acciones. **No sabemos si "Jugadas" indica en qué Turno se jugó cada Carta.** | Existencia y pestañas: alta (oficial). **Aspecto visual y si incluye Turno: No verificado** (ninguna fuente oficial muestra el panel abierto). |
| **Inicio de Turno (banner)** | La guía oficial solo dice "Al inicio de sus respectivos turnos, cada jugador roba una carta de su mazo" y que los PJ máximos suben en 1. | El cambio de Turno se puede inferir sin banner: el botón "Terminar turno" se activa/desactiva y el contador "PJ x/y" se rellena al empezar el Turno propio. | **No verificado**: no encontré fuente oficial que muestre el texto del banner ("Tu turno"/"Turno del rival"). Hace falta una grabación del usuario. |
| **Carta jugada (propia y del Rival)** | No hay documentación oficial de cómo se muestra la jugada del Rival (si su Carta aparece agrandada unos instantes). La captura de Steam `ss_0f49783e…` muestra una Carta a gran tamaño, pero es la animación de Superevolución. | Es el punto crítico de la Fase 2. Si la Carta del Rival se muestra agrandada, el reconocimiento por imagen sobre el catálogo es directo. Si no, solo queda reconocer el Seguidor cuando entra al campo (arte recortado en forma de escudo) o los hechizos por el Registro de batalla. | **No verificado.** Prioridad #1 de lo que hay que pedir al usuario. |
| **Resultado** | Pantalla con "VICTORIA" en letras grandes arriba ([guía LatAm](https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/), `slide_8.Yppuspmtv495Jy1RwK6l.jpg`, en una práctica). En Ranked aparece "WIN" con el desglose de puntos y el rango (captura de Steam `ss_c5194821…`, en inglés). Rendirse "se contará como derrota". | Muy alta: texto enorme, pantalla estable. | "VICTORIA": alta. El texto exacto de la derrota ("DERROTA"?) y la pantalla de Ranked en español: **No verificado**. |

Notas:

- **Variaciones visuales de una misma Carta (oficial, ayuda):** existen Cartas prémium, "Cartas totalmente animadas" (con "efectos especiales al entrar al campo") y "Estilos de carta", que "permiten cambiar los marcos y las ilustraciones de determinadas cartas" (temas "Fully Animated Cards" y "Card Styles" de la [ayuda global](https://shadowverse-wb.com/en/help/); "Estilos de carta" en la ayuda LatAm). El Rival puede usar un arte distinto al de la Biblioteca de cartas: el matching por arte necesita tolerar esto o usar el nombre impreso.
- **Opciones del cliente que ayudan a la visión (oficial, ayuda global):** "Simple Stage" ("alleviates the battle stage's special effects"), selección de escenario de batalla ("Battle Stage") y "Frame Rate" de 30 o 60 FPS. Fijar un escenario simple reduce el ruido de fondo para el matching. "Modo Streamer" cambia el nombre del Rival a "Jugador": Cygames contempla oficialmente que se transmitan Partidas.
- La UI usa nombres de Clase en español LatAm ("Forestal", "Dimensional" en las capturas), distintos de los términos en inglés de `CONTEXT.md` (Forestcraft, Portalcraft). El detector necesita un mapeo nombre/ícono → `class_id`.
- Las capturas de la guía LatAm están en 1280×720 y las de Steam en 1920×1080: la UI escala con la resolución, por lo que las regiones de interés deben definirse en coordenadas relativas.

## 2. Herramientas existentes

Búsqueda en GitHub (API pública, READMEs y archivos de código concretos; no se clonaron repos ni se ejecutó código). Fechas = último `pushed_at` consultado el 2026-10-22.

| Herramienta | Juego | Qué detecta | Cómo | ¿Compatible con ADR 0001? |
|---|---|---|---|---|
| [zrecordy1003/SVWB-Analyzer](https://github.com/zrecordy1003/SVWB-Analyzer) (TS/Electron + Rust, Apache-2.0, 2026-09-21) | SVWB PC | Clase propia y del Rival, emblema, Orden de turno, Resultado, modo, BP/MP/CR. **No reconoce Cartas.** | Windows Graphics Capture sobre el HWND de `shadowversewb.exe` "entirely in memory" (README); template matching en Rust y OCR con Tesseract.js con consenso entre fotogramas (README; `tools/engine/src/capture_source.rs`, `tools/engine/src/calibration.rs` con regiones `CLASSES_OWN`, `PLAY_ORDER_OWN`, `RESULT`; plantillas en `resources/templates/{classes,emblems,play_order,result,…}`). Normaliza cada fotograma a 1280×720 (`docs/architecture.md`). | **Sí.** Es la referencia más cercana. Su red solo llama al portal web oficial para importar mazos (`src/main/data/svwbApi.ts`). |
| [kct1747/svwb-tracker-releases](https://github.com/kct1747/svwb-tracker-releases) ("SVWB-DeckTracker", beta 0.17.6, 2026-10-20) | SVWB PC | Nick, BP, rango, Clase y mazo estimado del Rival, Turno, HP/PP | Las notas de versión hablan de leer la pantalla (posición de lectura según el tamaño de la ventana, 25 resoluciones, errores de OCR de números). Código cerrado. | **No verificado** (sin código). |
| [numbero1240/WBColorCommentator-docs](https://github.com/numbero1240/WBColorCommentator-docs) (2026-10-21) | SVWB | Análisis posterior a la Partida | Por diseño solo procesa grabaciones o capturas de la repetición; `POLICY.md`: "ゲームクライアントの改変、メモリの読み取り、通信の傍受、自動操作はしない" y cita los art. 11.1.14 y 11.1.16 del ToS. `DESIGN.md`: OCR + template matching con plantillas recortadas de los propios vídeos. Código no publicado. | Sí (por diseño). Precedente del enfoque "desde grabación". |
| [inari-1234/shadowverse-wb-replay-reviewer](https://github.com/inari-1234/shadowverse-wb-replay-reviewer) (JS, 2026-10-21) | SVWB | Turno, mulligan, Clase, HP/PP/EP, mano | Visión en el navegador sobre un vídeo cargado (`index.html`: `<input type="file" accept="video/*">`; `PURPOSE.md`: "録画済みリプレイ"). | Sí. |
| [fl1r/svwb-archive-analyzer](https://github.com/fl1r/svwb-archive-analyzer) (Python, 2026-03-16) | SVWB | Mulligan (esqueleto) | OpenCV + pytesseract sobre vídeos (`src/analyzer.py`). | Sí. |
| [allenx555/MaaSVWB](https://github.com/allenx555/MaaSVWB) (2026-10-19) | SVWB en emulador Android | Cartas en mano, contador de mazo; además juega solo | Capturas por ADB + OCR (MaaFramework) a 1280×720; **envía clics** (bot). | No lee memoria, pero **es un bot**: el modo automático viola el ToS (Anexo LATAM: "automatización abusiva, uso de bots"). No copiar esa parte. |
| [xiakong130/shadowverse-pass-farmer](https://github.com/xiakong130/shadowverse-pass-farmer) | SVWB en emulador | Botones | ADB + template matching OpenCV + clics. | **Bot**: no copiar. |
| **[DaydreamStarRiver/ShadowverseTracker](https://github.com/DaydreamStarRiver/ShadowverseTracker)** ("Sephie's Lab", Python, 2026-09-08) | SVWB PC | Mazo, mano, tablero, historial | **Lectura de memoria del proceso**: README "会读取本机游戏进程中的对局状态"; `src/shadowverse_tracker/memory/win32.py` usa `OpenProcess`/`PROCESS_VM_READ`/`ReadProcessMemory`; `memory/discovery.py` recorre objetos IL2CPP; perfiles atados al SHA256 de `GameAssembly.dll` (`versioning.py`). | **VIOLA ADR 0001.** No copiar nada de su enfoque. |
| Trackers manuales SVWB (p. ej. [Namacha411/shadowverse-wb-tracker](https://github.com/Namacha411/shadowverse-wb-tracker), [marijo7/svwb-stats](https://github.com/marijo7/svwb-stats), [tachanka225/svwb-deck-tracker](https://github.com/tachanka225/svwb-deck-tracker), [wezqem/ShadowVerseWB_Tracker](https://github.com/wezqem/ShadowVerseWB_Tracker), [fl1r/svwbrecord](https://github.com/fl1r/svwbrecord)) | SVWB | Resultados | Entrada manual. | Sí (irrelevantes para la Fase 2). |
| **[Xnnoel/SV-DeckTracker](https://github.com/Xnnoel/SV-DeckTracker)** (C++/Qt, 2018) | SV original | Mano y mazo | `src/processreader.cpp`: `ReadProcessMemory` sobre `Shadowverse.exe`. | **VIOLA.** |
| **[Pr0gCat/SVAI](https://github.com/Pr0gCat/SVAI)** | SV original | Estado completo | `Readme.md`: "Mono DLL Injection, Modify IL Code, Bypassing Steam Detection, Speed Hack". | **VIOLA.** |
| [VivereSV/NioShadowverseLogger](https://github.com/VivereSV/NioShadowverseLogger) (2019), [bannaline/SVRT](https://github.com/bannaline/SVRT) (2021) | SV original | Clases, Orden de turno, Resultado | `nio.py`: `pyautogui.screenshot()` + cv2; `SVRT/main_window.py`: `win32gui.FindWindow`, BitBlt, `pyautogui.locate(confidence=0.75–0.90, region=…)`, Tesseract. | Sí. Precedentes en Python del mismo enfoque. |

Conclusiones:

- Ninguna herramienta pública **compatible con ADR 0001** reconoce Cartas jugadas en SVWB; todas se quedan en Clase, Orden de turno y Resultado (más números por OCR). El reconocimiento de Cartas jugadas sería trabajo nuevo.
- La única herramienta de SVWB que obtiene el detalle de Cartas en vivo lo hace leyendo memoria (Sephie's Lab), justo lo que prohíbe ADR 0001.
- SVWB-Analyzer confirma la viabilidad de WGC + template matching + OCR para la "cabecera" de la Partida y su licencia Apache-2.0 permite inspirarse en su código; su README excluye de la licencia las plantillas derivadas del juego.

**Archivos locales del juego (hechos, sin decidir si encajan en ADR 0001):**

- El cliente es Unity compilado con IL2CPP (`GameAssembly.dll`), según el README de [PumpkinGrea/svwb-mod-lab](https://github.com/PumpkinGrea/svwb-mod-lab) (fuente secundaria) y `memory/metadata.py` de Sephie's Lab. Los datos en disco (`ShadowverseWB_Data/…`, `Master/mastermemory.bytes`) son recursos y datos maestros, no registros de Partidas.
- Unity escribe por defecto un `Player.log` en `%USERPROFILE%\AppData\LocalLow\<Company>\<Product>\` ([Unity Manual: Log files](https://docs.unity3d.com/Manual/log-files.html)). **No verificado** que SVWB lo escriba ni qué contiene: ninguna herramienta revisada lo lee. Se puede comprobar mirando esa carpeta en la PC del usuario.
- **Repeticiones dentro del cliente (oficial):** "Puedes ver repeticiones de tus partidas más recientes, entre ellas las partidas normales, clasificatorias, privadas, …" y "ver hasta 30 partidas en tus repeticiones aparte de tus favoritas"; "las repeticiones, incluidas tus favoritas, pueden ser eliminadas durante el mantenimiento" (ayuda oficial LatAm, JSON `https://latam.shadowverse-wb.com/web/System/helpList` con `Lang: es`, tema "Repeticiones"; igual en la [ayuda global](https://shadowverse-wb.com/en/help/)). No se documenta exportarlas ni que existan como archivo local (**No verificado**). Consecuencia importante: el usuario puede **jugar sin distracciones y procesar la Partida después reproduciendo la repetición** mientras se captura la pantalla, sin necesidad de grabar durante la Partida.
- **Registro de batalla (oficial, misma ayuda, tema "Registro de batalla"):** pestañas "Registro" ("se registran todas las acciones realizadas desde el inicio de la partida. Sin embargo, el registro de batalla solo puede mostrar hasta 60 acciones"), **"Jugadas"** ("Consulta qué cartas has jugado durante la partida y qué cartas ha jugado tu rival"), "Destruidas" y "Estadísticas".

## 3. Imágenes de referencia para reconocer Cartas

**Patrón de URL (verificado).** La Biblioteca de cartas del sitio LatAm renderiza cada Carta con esta plantilla (HTML de `https://latam.shadowverse-wb.com/es-419/deck/cardslist/`, bloque `<script type="text/template" id="template-card-wrapper">`):

```html
[% const cardImageHash = isStarterFormat && cardInfo.starterCardImageHash ? cardInfo.starterCardImageHash : cardInfo.cardImageHash; %]
<img class="card-img" src="/uploads/card_image/[%= resourceLang %]/card/[%= cardImageHash %].png" ...>
```

y el JS de la página (`/assets/js/chunks/index.ClmTMCpzf0qwioVA_L6F.js`) define `resourceLangMapping:{en:"eng","es-419":"es419",pt_br:"pt_br"}`. Por lo tanto:

```
https://latam.shadowverse-wb.com/uploads/card_image/es419/card/{card_image_hash}.png
```

Prueba (2026-10-22, un `GET` sin cabeceras especiales) con `d37ce9ba16174a81ac6254e11b6ca4f7` (Peleador Indomable, id 10001110 del catálogo local): **HTTP 200**, `image/png`, 530×687 RGBA, 412 KB, servido por `AmazonS3` detrás de CloudFront. Es la Carta completa con marco, costo, stats y **el nombre en español impreso** ("Peleador Indomable"). No hace falta `Referer` ni `User-Agent`.

**Arte evolucionado (verificado).** El JSON de `CardList/cardList` trae para cada Carta tres bloques: `common`, `evo` y `style_card_list`. Los Seguidores tienen `evo.card_image_hash` (y `evo.card_banner_image_hash`); `common` también trae `card_banner_image_hash`. El hash evolucionado de "Caballero" (`eb9bbd555a094cde9feb63d1f694793b`) respondió 200 en la misma ruta `/card/`. Hoy `backend/ranktracker/latam.py` (`_parse_card`) solo guarda `common.card_image_hash`; para reconocer Evoluciones convendría guardar también `evo.card_image_hash`. La ruta de los `card_banner_image_hash` (probablemente la tira horizontal que usan las listas de mazo) **no se verificó**. `style_card_list` indica estilos alternativos de arte (cosméticos): una Carta puede verse en partida con un arte distinto al de referencia; su ruta no se verificó.

**Por qué el 403 anterior.** Una clave inexistente (`…/card/00000000000000000000000000000000.png`) también responde **403**, no 404. Es el comportamiento documentado de S3 cuando el cliente no tiene `s3:ListBucket`: "If you don't have the s3:ListBucket permission, Amazon S3 returns an HTTP status code 403 Access Denied error" ([AWS, GetObject](https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html)). Lo más probable es que el intento anterior usara una ruta o código de idioma equivocado (p. ej. `es` en vez de `es419`, o sin el segmento `/card/`), no un bloqueo por cabeceras. No pude confirmar qué URL exacta se probó entonces.

**Peso.** 241 Cartas (43 Cartas generadas) × ~400 KB ≈ 100 MB con arte normal; los Seguidores suman otra imagen evolucionada. Es una descarga única que se cachea localmente junto al catálogo (mismo criterio que ADR 0002: actualizar solo a pedido).

**Licencia / ToS para uso local.**

- Términos de servicio LatAm, art. 5(3): "el Cliente no podrá modificar, copiar, adaptar, realizar ingeniería inversa, descompilar o reducir a un formato humanamente perceptible, distribuir, transmitir, transferir, licenciar o sublicenciar, exhibir públicamente o vender el Contenido de cualquier forma o por cualquier medio, ya sea total o parcialmente" ([términos LatAm](https://latam.shadowverse-wb.com/es-419/terms/)). "Contenido" incluye "imágenes" (art. 1). Una copia local de las imágenes es técnicamente una copia del Contenido; el riesgo práctico de un caché privado, no redistribuido, que imita lo que hace el navegador al visitar la Biblioteca de cartas, es bajo, pero **no hay permiso explícito**. Recomendación: no versionar las imágenes en git, no redistribuirlas y descargarlas solo bajo demanda.
- Las "Pautas de contenido" (términos del Kit de fans) permiten usar capturas y grabaciones de la pantalla del juego **en sitios de fans** bajo condiciones (aviso de no afiliación, marcas TM/®, sin cobrar) ([pautas LatAm](https://latam.shadowverse-wb.com/es-419/guideline/)). No aplican a una herramienta privada, pero muestran que Cygames contempla la captura y grabación de pantalla.
- Alternativa sin descargar del sitio: construir las referencias a partir de recortes de las grabaciones del propio usuario (más lento de armar, pero refleja exactamente cómo se ve la Carta en partida, incluidos estilos alternativos).

## 4. Captura de pantalla de una ventana en Windows desde Python

Versiones y fechas de la API JSON de PyPI, consultada el 2026-10-22.

| Librería | ¿Ventana concreta? | Rendimiento (según sus docs) | Pantalla completa | Mantenimiento / licencia |
|---|---|---|---|---|
| **[windows-capture](https://github.com/NiiightmareXD/windows-capture)** (Windows Graphics Capture, WGC) | **Sí**: `window_name` o `monitor_index` ([bindings Python](https://github.com/NiiightmareXD/windows-capture/tree/main/windows-capture-python)); `Window::from_name`/`from_contains_name`/`foreground` (`src/window.rs`) | "Fastest Windows Screen Capture Library", sin cifras ni metodología; "Updates frames only when required"; `minimum_update_interval` "does not guarantee a constant frame rate" | No documentado. Trae además un modo DXGI Desktop Duplication por monitor | 2.0.1 (2026-08-08), MIT, wheel `abi3` win_amd64 ([PyPI](https://pypi.org/project/windows-capture/)) |
| **[winrt-Windows.Graphics.Capture](https://pypi.org/project/winrt-Windows.Graphics.Capture/)** ([pywinrt](https://github.com/pywinrt/pywinrt)) | Sí, vía [`IGraphicsCaptureItemInterop::CreateForWindow(HWND)`](https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createforwindow) | Sin cifras; hay que armar a mano D3D11 + frame pool | No verificado | 3.2.1 (2025-06-06), MIT. [`winsdk`](https://pypi.org/project/winsdk/) quedó en 1.0.0b10 (2023) y su sucesor es pywinrt: **no usar winsdk** |
| **[DXcam](https://github.com/ra1nty/DXcam)** (DXGI Desktop Duplication) | **No**: por monitor, con `region=(l,t,r,b)` | "240+fps on 1080p" (benchmark propio: 239 fps vs 76 de mss, en 5900X + RTX 3090) | "Stable capture for full-screen exclusive Direct3D apps" | 0.3.0 (2026-03-12), MIT, revivido en 2026 con backends `dxgi` y `winrt` ([PyPI](https://pypi.org/project/dxcam/)) |
| [BetterCam](https://github.com/RootKit-Org/BetterCam) / [DXCam-CPP](https://github.com/Fidelxyz/DXCam-CPP) (forks) | No (monitor + región) | BetterCam declara ">240Hz", pero su tabla muestra ~111–124 fps | BetterCam: dice capturar fullscreen exclusivo "even during alt+tab" | BetterCam 1.0.0 (2023, sin actividad); DXCam-CPP 0.2.5 (2025-12), MIT |
| **[mss](https://pypi.org/project/mss/)** | **No**: monitor o región. En Windows usa GDI `BitBlt` sobre la pantalla ([`gdi.py`](https://github.com/BoboTiG/python-mss/blob/main/src/mss/windows/gdi.py)) | "ultra fast", sin benchmarks | Lo que tape la ventana sale en la captura | 10.2.0 (2026-04-23), MIT |
| **pywin32 [`PrintWindow`](https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow)** | Sí (HWND) | Síncrono: depende de que la app procese `WM_PRINT` | `PW_RENDERFULLCONTENT` (0x2) **no está documentado** por Microsoft (solo `PW_CLIENTONLY`); WebRTC lo usa como flag no documentado ([commit](https://webrtc.googlesource.com/src/+/f89110d67902e787f6745ad2b52f7f09fc808512)). **No verificado** con el swapchain DirectX de Unity | pywin32 312 (2026-06-04) |

Detalles relevantes:

- **Desktop Duplication** (DXcam, BetterCam, el modo DXGI de windows-capture) entrega el escritorio entero de un monitor ([Microsoft, Desktop Duplication API](https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/desktop-dup-api)). `AcquireNextFrame` devuelve `DXGI_ERROR_ACCESS_LOST` en un cambio de modo o un "Switch from DWM on, DWM off, or other full-screen application", y hay que recrear la duplicación ([AcquireNextFrame](https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_2/nf-dxgi1_2-idxgioutputduplication-acquirenextframe)). Captura lo que esté encima del juego (notificaciones, otras ventanas).
- **Borde amarillo de WGC**: el sistema dibuja un borde alrededor de lo capturado ([Microsoft, screen capture](https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture)). [`IsBorderRequired`](https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.graphicscapturesession.isborderrequired) (desde el build 20348) permite quitarlo solo tras [`RequestAccessAsync(Borderless)`](https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.graphicscaptureaccess.requestaccessasync) con la capacidad `graphicsCaptureWithoutBorder`; si no hay permiso, el `false` "will succeed, but the value will be ignored". windows-capture llama `SetIsBorderRequired(false)` sin pedir acceso (`src/graphics_capture_api.rs`). **No verificado** si una app Python sin paquete MSIX logra quitar el borde. El borde es cosmético y no afecta los píxeles capturados del juego.
- **Oclusión**: con WGC por ventana se captura la ventana aunque esté tapada (lo dice OBS de su Window Capture: "only the selected window will be shown, even if there are other windows in front of it", [OBS KB](https://obsproject.com/kb/window-capture-sources)). **No verificado** el comportamiento con la ventana minimizada y con pantalla completa *exclusiva*.

Recomendación: **windows-capture** como primera opción (única mantenida que apunta a la ventana por nombre o HWND y entrega arrays numpy; es lo que usa SVWB-Analyzer vía Rust), con el juego en **ventana sin bordes o en ventana**. **DXcam 0.3.0** como plan B si el juego solo funciona en pantalla completa exclusiva, recortando la región del juego.

## 5. Técnicas de reconocimiento

### OCR en español

| Motor | Español | Instalación en Windows | Velocidad / precisión documentada |
|---|---|---|---|
| **Windows.Media.Ocr** ([`winrt-Windows.Media.Ocr`](https://pypi.org/project/winrt-Windows.Media.Ocr/) 3.2.1) | Sí, si está instalado el paquete OCR de Windows: `Get-WindowsCapability -Online \| ? Name -like 'Language.OCR*'` lista `es-ES` y `es-MX`; se instala con `Add-WindowsCapability` como admin ([Microsoft, Text Extractor](https://learn.microsoft.com/en-us/windows/powertoys/text-extractor)). [`TryCreateFromLanguage`](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.trycreatefromlanguage) devuelve null si falta el idioma | Liviana (viene con Windows). Pero el namespace dice estar soportado solo para "desktop apps with package identity" ([Windows.Media.Ocr](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr)); **No verificado** que `RecognizeAsync` funcione desde Python sin MSIX. [`MaxImageDimension`](https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.maximagedimension) existe, pero su valor no está publicado | Sin cifras; devuelve líneas y palabras con posición |
| **Tesseract 5 + `spa`** ([pytesseract](https://pypi.org/project/pytesseract/) 0.3.13) | [`spa.traineddata`](https://github.com/tesseract-ocr/tessdata_best/blob/main/spa.traineddata) en tessdata/best/fast | Binario aparte: instalador [UB Mannheim](https://github.com/UB-Mannheim/tesseract/wiki) 5.5.3 (2026-07) + `tesseract_cmd` | La guía de calidad ([ImproveQuality](https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html)) pide ≥300 DPI (reescalar), "dark text on light background" (invertir el texto claro de la UI), binarización, borde de ~10 px, `--psm 7`/`8` para una línea o palabra, y desactivar diccionarios o usar `tessedit_char_whitelist` |
| **PaddleOCR** 3.7.0 ([repo](https://github.com/PaddlePaddle/PaddleOCR)) | `lang='es'` en PP-OCRv6/v5/v3; modelo `latin_PP-OCRv5_mobile_rec` de 14 MB con precisión media del 84.7% ([docs OCR](https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html)) | `paddleocr` + `paddlepaddle` CPU (wheel de ~105 MB, [PyPI](https://pypi.org/project/paddlepaddle/)); Python 3.9–3.13, CPU con AVX ([guía de instalación](https://www.paddlepaddle.org.cn/documentation/docs/en/install/pip/windows-pip_en.html)) | Reconocimiento mobile: 21 ms por recorte; detección mobile: 58 ms (Xeon 6271C) |
| **EasyOCR** 1.7.2 ([repo](https://github.com/JaidedAI/EasyOCR)) | Sí (`es`) | Requiere PyTorch (wheel de torch ~124 MB, [PyPI](https://pypi.org/project/torch/)) | Sin cifras. Última release de sept-2024; los issues de más de 6 meses se cierran automáticamente "due to limited resources": **mantenimiento débil** |

Ninguna fuente oficial evalúa la precisión sobre tipografías de videojuego. La UI de SVWB usa una serif clara sobre fondos oscuros o con textura (capturas oficiales de §1), un caso donde el preprocesado (recortar la región exacta, invertir y binarizar) importa más que el motor (valoración).

### Matching de imágenes para el arte de las Cartas (~241 referencias)

| Técnica | Documentación | Ajuste a este problema (valoración) |
|---|---|---|
| `cv.matchTemplate` ([tutorial OpenCV](https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html)) | Desliza el template sobre la imagen y compara; umbral típico `0.8`; acepta máscara | Excelente para **elementos fijos de la UI** (pantalla VS, emblema 1.º/2.º, "VICTORIA", indicadores PE/PSE, botón "Terminar turno") tras normalizar la resolución (SVWB-Analyzer usa 1280×720). Malo para el arte de las Cartas, que aparece a escalas y recortes distintos (mano, campo con marco de escudo, Carta agrandada) |
| ORB / SIFT ([ORB](https://docs.opencv.org/4.x/d1/d89/tutorial_py_orb.html), [SIFT](https://docs.opencv.org/4.x/da/df5/tutorial_py_sift_intro.html), [matcher](https://docs.opencv.org/4.x/dc/dc3/tutorial_py_matcher.html)) | ORB es la alternativa "free"; SIFT pasó al repo principal en 4.4.0 "patent on SIFT is expired" ([changelog](https://github.com/opencv/opencv/wiki/OpenCV-Change-Logs-v2.2%E2%80%90v4.10)). `opencv-python` ya va por 5.0.0.93 (2026-07, [PyPI](https://pypi.org/project/opencv-python/)); en OpenCV 5 "SIFT, ORB, FAST ... are still available" ([changelog 5](https://github.com/opencv/opencv/wiki/OpenCV-Change-Logs)) | Buen candidato para **identificar la Carta** en un recorte: tolera escala y recorte parcial (la Carta en el campo solo muestra el centro del arte). 241 Cartas × descriptores precalculados se comparan en milisegundos |
| Hash perceptual ([imagehash](https://github.com/JohannesBuchner/imagehash) 4.3.2, BSD-2) | aHash/pHash/dHash/wHash/colorhash y crop-resistant hash | Rápido, pero exige recortes ya alineados con la referencia. Útil como primer filtro si el recorte es estable (p. ej. las 4 Cartas del Mulligan, que siempre salen en el mismo lugar y tamaño) |
| Embeddings tipo CLIP ([open_clip](https://github.com/mlfoundations/open_clip), [sentence-transformers clip-ViT-B-32](https://www.sbert.net/examples/sentence_transformer/applications/image-search/README.html), exportable a ONNX con [Optimum](https://huggingface.co/docs/optimum-onnx/onnx/overview)) | Búsqueda imagen-imagen por similitud | El más tolerante a animaciones, estilos alternativos y recortes, a cambio de PyTorch u ONNX (~cientos de MB) y más latencia. Mejor dejarlo como plan C si ORB/SIFT fallan |

### Combinación recomendada por objetivo

- **Orden de turno, Clase del Rival, Resultado**: template matching sobre regiones fijas de la pantalla normalizada (pantalla VS: emblema "1.º"/"2.º" y nombre o ícono de Clase; pantalla final: "VICTORIA"/derrota). Es lo que SVWB-Analyzer ya hace con éxito. El OCR de Tesseract (`--psm 7` + whitelist) queda como respaldo para leer el nombre de la Clase.
- **Inicio de Turno**: template matching del estado del botón "Terminar turno" (activo o inactivo) y de los indicadores PE/PSE, más OCR de dígitos del contador "PJ x/y". El banner de inicio de Turno, si existe, sería otro template; **No verificado**.
- **Evolución y Superevolución**: diferencia del indicador PE/PSE de cada líder (un rombo menos) mediante template matching. Para el Seguidor objetivo, comparar con ORB/SIFT la casilla del campo que cambió contra `evo.card_image_hash`.
- **Carta jugada**: OCR del **nombre impreso** sobre el marco cuando la Carta se ve completa (Mulligan, Carta agrandada, panel de detalle, pestaña "Jugadas"), con *fuzzy matching* contra los 241 nombres del catálogo local (lista cerrada: un OCR imperfecto basta). ORB/SIFT sobre el arte cuando no hay nombre visible (Seguidor en el campo). Combinar ambas señales.

## 6. En vivo vs desde una grabación

Hay tres modos posibles, que comparten el mismo detector sobre fotogramas:

| | **En vivo** (captura de la ventana mientras se juega) | **Grabación** (OBS graba la Partida y se procesa después) | **Repetición del cliente** (al terminar, el jugador abre la repetición y el detector captura la ventana) |
|---|---|---|---|
| Distracción durante la Partida | Ninguna si no muestra nada; mínima si avisa | Ninguna | Ninguna durante la Partida, pero hay que reproducir la repetición después (tiempo extra) |
| Carga de CPU/GPU mientras se juega | Captura + detección en paralelo al juego (se puede limitar a 2–5 fps de análisis) | Solo la codificación de OBS | Ninguna |
| Depuración y mejora del detector | Difícil (no queda el video) salvo que también se guarden fotogramas | **Excelente**: el mismo video se reprocesa cuando el detector mejora; sirve de conjunto de pruebas para TDD | Buena, pero las repeticiones "pueden ser eliminadas durante el mantenimiento" y solo se guardan 30 (ayuda oficial) |
| Corrección por el jugador | Inmediata, con la interfaz de la Fase 1 | Al terminar, con el video como evidencia | Igual que con grabación |
| Disco | Nada | Varios cientos de MB por Partida (según bitrate) | Nada |
| Ventaja extra | — | Alineación con los timestamps UTC que ya guarda la Fase 1 | Se puede pausar o abrir el Registro de batalla con calma; **No verificado** si la repetición muestra el Registro de batalla |

**Grabación con OBS (docs oficiales):**

- OBS recomienda **MKV** porque "will not corrupt the whole file if there is no graceful stoppage", con remux a MP4 opcional ([OBS, Standard recording output guide](https://obsproject.com/kb/standard-recording-output-guide)). **Hybrid MP4** (OBS 30.2+) también es recuperable ante un crash ([OBS, Hybrid MP4](https://obsproject.com/kb/hybrid-mp4)) y desde OBS 32.0 es el formato por defecto de los perfiles nuevos ([release 32.0.0](https://github.com/obsproject/obs-studio/releases/tag/32.0.0)).
- El **Replay Buffer** guarda los últimos N segundos con un atajo de teclado ([OBS overview](https://obsproject.com/kb/obs-studio-overview)); OBS acepta `--startrecording` y `--startreplaybuffer` al arrancar ([launch parameters](https://obsproject.com/kb/launch-parameters)).
- **obs-websocket** viene incluido desde OBS 28 (puerto 4455) y es la API de **OBS**, no del juego ([repo](https://github.com/obsproject/obs-websocket)). Ofrece `StartRecord`/`StopRecord` (devuelve `outputPath`), `RecordStateChanged`, `SplitRecordFile` y `CreateRecordChapter` (solo Hybrid MP4) ([protocolo](https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md)). El backend podría, al detectar la pantalla VS en vivo, iniciar la grabación y cortarla al detectar el Resultado. El cliente Python [`obsws-python`](https://pypi.org/project/obsws-python/) es **GPL-3.0-only** (a tener en cuenta si alguna vez se distribuye); el protocolo es JSON sobre WebSocket y se puede hablar directamente.

**Extracción de fotogramas:**

- OpenCV `VideoCapture` con backend `CAP_FFMPEG`. `CAP_PROP_POS_FRAMES` es el "0-based index of the frame to be decoded/captured next", pero `set()` devolviendo `true` "doesn't ensure that the property value has been accepted" ([videoio.hpp](https://github.com/opencv/opencv/blob/4.x/modules/videoio/include/opencv2/videoio.hpp)). El seek convierte frame a segundos con `get_fps()` y decodifica desde el keyframe anterior ([cap_ffmpeg_impl.hpp](https://github.com/opencv/opencv/blob/4.x/modules/videoio/src/cap_ffmpeg_impl.hpp)): es preciso pero lento y asume fps constante.
- **PyAV** 19.0.2 (2026-10-21, BSD-3, Python ≥3.12, [PyPI](https://pypi.org/project/av/)): `container.seek(offset, backward=True, any_frame=False)`; la doc recomienda los valores por defecto "followed by you demuxing/decoding to the position that you want" ([docs](https://pyav.basswood.io/docs/stable/api/container.html)). Da acceso a los timestamps reales (`frame.time`), útiles para alinear con los eventos UTC.
- Para análisis offline basta decodificar secuencialmente y muestrear cada N fotogramas, sin seek.

**Recomendación:** diseñar el detector como una función pura `frames → eventos` y empezar **desde grabaciones** (OBS, MKV o Hybrid MP4, a la resolución nativa del usuario): permite TDD con videos reales, medir precisión contra lo registrado a mano en la Fase 1 y no afecta al juego. Pasar a vivo (windows-capture → mismo detector) cuando la precisión sea aceptable. La repetición del cliente es un plan B útil para recuperar Partidas no grabadas.

## 7. Términos de servicio

Fuente primaria: [Términos del servicio LatAm](https://latam.shadowverse-wb.com/es-419/terms/) ("Fecha de entrada en vigor: 6 de Octubre de 2026"), que incluyen al final el "ANEXO A LOS TÉRMINOS DE SERVICIO PARA LATAM". Citas textuales:

- **Art. 11(1)(14)**: "Desmontar, descompilar o hacer ingeniería inversa a los Servicios; o bien cualquier acto que Cygames considere que entorpezca o pueda entorpecer los datos relacionados (incluidos los avisos de derechos), servidores y sistemas de red, como operar, modificar, adquirir, distribuir, publicar, dañar, eliminar u obtener acceso no autorizado a los datos relacionados (incluidos los avisos de derechos), servidores y sistemas de red."
- **Art. 11(1)(15)**: "Replicar, transmitir, transferir, alquilar, traducir, adaptar o modificar los Servicios, o bien combinar los Servicios con otro software."
- **Art. 11(1)(16)**: "Usar, crear, distribuir o vender recursos técnicos, como herramientas externas y bots o dispositivos modificados, que no haya proporcionado Cygames y que afecten a los Servicios; o bien cualquier acto que implique usar estos recursos para manipular los Servicios sin permiso de Cygames."
- **Art. 11(1)(21)** (cláusula general): "Cualquier otro acto que Cygames determine que interfiera, estorbe o dañe, o bien que pueda interferir…" (cita parcial).
- **Art. 11(2)**: si Cygames confirma o sospecha una infracción puede "Suspender el uso de los Servicios del Cliente, ya sea de forma total o parcial" y "Suspender o eliminar la Cuenta del Cliente".
- **Anexo LATAM, conducta prohibida**: "Además de la conducta prohibida tal como se define en los Términos Globales, el usuario no incurrirá en fraude, reventa no autorizada, comercialización no autorizada, uso de métodos de pago de terceros sin autorización, manipulación de ubicación mediante VPN/proxy para eludir normas territoriales, ingeniería inversa, automatización abusiva, uso de bots, aprovechamiento de errores, …"
- **Art. 5(3)**: prohíbe copiar, distribuir o "exhibir públicamente" el Contenido (cita completa en §3).

Lo que **no** dicen: los términos no mencionan capturas de pantalla, grabación ni transmisión en vivo (búsqueda en el texto completo de "captur", "grab", "stream", "transmisión en vivo": sin resultados; "transmitir" aparece solo en 5(3) y 11(1)(15) con sentido de redistribuir los Servicios). La única mención a captura y grabación está en las [Pautas de contenido](https://latam.shadowverse-wb.com/es-419/guideline/): "Al realizar capturas de pantalla o grabar audio o video a partir de la pantalla de juego de "Shadowverse: Worlds Beyond - Latin America" para usar en un sitio de fans, deben cumplirse las condiciones que se estipulan en estos términos de uso." La versión global dice lo mismo ([guideline global](https://shadowverse-wb.com/en/guideline/)) y tampoco trata el streaming ni herramientas de terceros. La página de [Preguntas y respuestas LatAm](https://latam.shadowverse-wb.com/es-419/usersupport/) no muestra entradas sin JavaScript; **No verificado** si el FAQ trata herramientas externas.

Lectura para el proyecto (interpretación, no garantía): una herramienta que solo **observa** la pantalla no "afecta a los Servicios" ni los "manipula" (11(1)(16)), no accede a servidores ni datos (11(1)(14)) y no automatiza el juego (Anexo: "automatización abusiva, uso de bots"). La frase "combinar los Servicios con otro software" (11(1)(15)) es amplia; un overlay que se dibuja sobre el juego estaría más cerca de ella que un proceso separado que lee capturas. ADR 0001 sigue siendo coherente con el texto vigente. Consejo práctico: no dibujar nada sobre la ventana del juego y no enviar entradas (clics/teclas) al cliente; abrir el Registro de batalla automáticamente con clics simulados sería "automatización" y conviene descartarlo.

## Lo que hace falta del usuario

1. **2–3 grabaciones completas de Partidas Ranked** con OBS (MKV o Hybrid MP4), a la **resolución y modo de ventana con que juegas habitualmente**, idealmente una yendo primero y otra yendo segundo, una ganada y otra perdida. Si es posible, registra esas mismas Partidas a mano con la Fase 1 para tener la "verdad" y medir precisión.
2. **Datos de configuración**: resolución, modo (pantalla completa, sin bordes o ventana), FPS (30/60), si usas "Simple Stage", qué escenario de batalla, y si tienes Cartas prémium, totalmente animadas o con estilos aplicados.
3. **Capturas de momentos concretos** (Win+Shift+S o la captura de Steam), si no salen claros en las grabaciones:
   - Inicio de Turno propio y del Rival: ¿hay banner? ¿qué texto exacto dice?
   - El instante en que **el Rival juega una Carta**: ¿se muestra agrandada y cuánto tiempo?
   - El instante en que juegas tú una Carta (Seguidor, hechizo y amuleto).
   - Una Evolución y una Superevolución del Rival.
   - El **Registro de batalla abierto**, en cada pestaña ("Registro", "Jugadas", "Destruidas"), a mitad y al final de una Partida.
   - La pantalla de **derrota** y la de **victoria** en Ranked, en español.
   - La pantalla VS en Ranked, en español.
4. **Una repetición abierta desde el cliente**: ¿se puede pausar y abrir el Registro de batalla dentro de la repetición?
5. **Confirmar si existe** la carpeta `%USERPROFILE%\AppData\LocalLow\Cygames\…` con un `Player.log`, y si se actualiza durante una Partida. Es solo para saberlo: si encaja o no en ADR 0001 es una decisión aparte.
6. **Decidir** si la captura en vivo (proceso aparte, sin overlay) entra en el alcance de la Fase 2 o se empieza solo con grabaciones y repeticiones.

## Fuentes

**Oficiales Cygames / Shadowverse: Worlds Beyond**

- https://latam.shadowverse-wb.com/es-419/system/cardbattle/battle/ (guía de batalla LatAm; imágenes `assets/images/howto.CJFcOVI9mAxNsX8GVucd.jpg`, `slide_2.CFTcyNjVKPTQOKPLv7mb.jpg`, `slide_3.DJdOkwX4EHCrhMADAKvX.jpg`, `slide_4.SLbIfc6-LbD5eR0dZuko.jpg`, `slide_6.DoxhY7lKmIjBKPOwzYQn.jpg`, `slide_7.gEefxSyfPxDeA6SfR9cE.jpg`, `slide_8.Yppuspmtv495Jy1RwK6l.jpg`, `thumb_10.CGDYhIQYkHZPCfk02XS4.jpg`)
- https://shadowverse-wb.com/en/system/cardbattle/battle/ (guía de batalla global)
- https://latam.shadowverse-wb.com/web/System/helpList (ayuda LatAm, `Lang: es`: "Registro de batalla", "Repeticiones", "Estilos de carta", "Modo Streamer")
- https://shadowverse-wb.com/en/help/ y https://shadowverse-wb.com/web/System/helpList (ayuda global, `Lang: en`: "Battle Log", "Replays", "Simple Stage", "Frame Rate", "Fully Animated Cards", "Card Styles", "Streamer Mode")
- https://latam.shadowverse-wb.com/es-419/terms/ (Términos del servicio LatAm, vigentes desde el 6 oct 2026, con el Anexo LATAM)
- https://latam.shadowverse-wb.com/es-419/guideline/ (Pautas de contenido LatAm)
- https://shadowverse-wb.com/en/guideline/ (Content Guidelines global)
- https://latam.shadowverse-wb.com/es-419/usersupport/ (FAQ LatAm; sin contenido sin JS)
- https://latam.shadowverse-wb.com/es-419/deck/cardslist/ (plantilla `template-card-wrapper`) y `/assets/js/chunks/index.ClmTMCpzf0qwioVA_L6F.js` (`resourceLangMapping`)
- https://latam.shadowverse-wb.com/uploads/card_image/es419/card/d37ce9ba16174a81ac6254e11b6ca4f7.png (prueba, 200) y `…/eb9bbd555a094cde9feb63d1f694793b.png` (arte evolucionado, 200)
- https://latam.shadowverse-wb.com/web/CardList/cardList?offset=0&include_token=1 (campos `common`, `evo`, `style_card_list`)
- https://store.steampowered.com/api/appdetails?appids=4583630&l=spanish (ficha Steam LatAm y capturas oficiales `ss_2d503fd2…`, `ss_0f49783e…`, `ss_c5194821…`, `ss_f3dd6ed6…`, `ss_628a3ed6…` en `shared.akamai.steamstatic.com/store_item_assets/steam/apps/4583630/`)

**Herramientas existentes (GitHub)**

- https://github.com/zrecordy1003/SVWB-Analyzer (README.md, docs/architecture.md, src/main/recognition/svwbDetector.ts, src/main/data/svwbApi.ts, tools/engine/src/capture_source.rs, tools/engine/src/calibration.rs)
- https://github.com/kct1747/svwb-tracker-releases
- https://github.com/numbero1240/WBColorCommentator-docs (POLICY.md, DESIGN.md)
- https://github.com/inari-1234/shadowverse-wb-replay-reviewer (PURPOSE.md, index.html)
- https://github.com/fl1r/svwb-archive-analyzer (src/analyzer.py)
- https://github.com/allenx555/MaaSVWB
- https://github.com/xiakong130/shadowverse-pass-farmer
- https://github.com/DaydreamStarRiver/ShadowverseTracker (README.md, src/shadowverse_tracker/memory/win32.py, memory/discovery.py, memory/metadata.py, tracker_service.py, versioning.py)
- https://github.com/Namacha411/shadowverse-wb-tracker, https://github.com/marijo7/svwb-stats, https://github.com/tachanka225/svwb-deck-tracker, https://github.com/wezqem/ShadowVerseWB_Tracker, https://github.com/fl1r/svwbrecord
- https://github.com/PumpkinGrea/svwb-mod-lab (README, estructura en disco; fuente secundaria)
- https://github.com/Xnnoel/SV-DeckTracker (src/processreader.cpp)
- https://github.com/Pr0gCat/SVAI (Readme.md)
- https://github.com/VivereSV/NioShadowverseLogger (nio.py)
- https://github.com/bannaline/SVRT (main_window.py)
- https://docs.unity3d.com/Manual/log-files.html

**Captura de pantalla**

- https://github.com/NiiightmareXD/windows-capture (+ /tree/main/windows-capture-python, src/window.rs, src/graphics_capture_api.rs), https://pypi.org/project/windows-capture/
- https://github.com/pywinrt/pywinrt, https://pypi.org/project/winrt-Windows.Graphics.Capture/, https://pypi.org/project/winsdk/
- https://github.com/ra1nty/DXcam, https://pypi.org/project/dxcam/
- https://github.com/RootKit-Org/BetterCam, https://github.com/Fidelxyz/DXCam-CPP
- https://pypi.org/project/mss/, https://github.com/BoboTiG/python-mss/blob/main/src/mss/windows/gdi.py
- https://learn.microsoft.com/en-us/windows/win32/api/winuser/nf-winuser-printwindow, https://webrtc.googlesource.com/src/+/f89110d67902e787f6745ad2b52f7f09fc808512
- https://learn.microsoft.com/en-us/windows/win32/direct3ddxgi/desktop-dup-api, https://learn.microsoft.com/en-us/windows/win32/api/dxgi1_2/nf-dxgi1_2-idxgioutputduplication-acquirenextframe
- https://learn.microsoft.com/en-us/windows/apps/develop/media-authoring-processing/screen-capture
- https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.graphicscapturesession.isborderrequired, https://learn.microsoft.com/en-us/uwp/api/windows.graphics.capture.graphicscaptureaccess.requestaccessasync
- https://learn.microsoft.com/en-us/windows/win32/api/windows.graphics.capture.interop/nf-windows-graphics-capture-interop-igraphicscaptureiteminterop-createforwindow
- https://obsproject.com/kb/window-capture-sources

**OCR y matching**

- https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr, https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.trycreatefromlanguage, https://learn.microsoft.com/en-us/uwp/api/windows.media.ocr.ocrengine.maximagedimension, https://learn.microsoft.com/en-us/windows/powertoys/text-extractor, https://pypi.org/project/winrt-Windows.Media.Ocr/
- https://tesseract-ocr.github.io/tessdoc/ImproveQuality.html, https://github.com/UB-Mannheim/tesseract/wiki, https://github.com/tesseract-ocr/tessdata_best/blob/main/spa.traineddata, https://pypi.org/project/pytesseract/
- https://github.com/PaddlePaddle/PaddleOCR, https://www.paddleocr.ai/latest/en/version3.x/pipeline_usage/OCR.html, https://www.paddlepaddle.org.cn/documentation/docs/en/install/pip/windows-pip_en.html, https://pypi.org/project/paddlepaddle/
- https://github.com/JaidedAI/EasyOCR, https://pypi.org/project/torch/
- https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html, https://docs.opencv.org/4.x/d1/d89/tutorial_py_orb.html, https://docs.opencv.org/4.x/da/df5/tutorial_py_sift_intro.html, https://docs.opencv.org/4.x/dc/dc3/tutorial_py_matcher.html
- https://github.com/opencv/opencv/wiki/OpenCV-Change-Logs-v2.2%E2%80%90v4.10, https://github.com/opencv/opencv/wiki/OpenCV-Change-Logs, https://pypi.org/project/opencv-python/
- https://github.com/JohannesBuchner/imagehash
- https://github.com/mlfoundations/open_clip, https://www.sbert.net/examples/sentence_transformer/applications/image-search/README.html, https://huggingface.co/docs/optimum-onnx/onnx/overview

**Grabación y video**

- https://obsproject.com/kb/standard-recording-output-guide, https://obsproject.com/kb/hybrid-mp4, https://github.com/obsproject/obs-studio/releases/tag/32.0.0, https://obsproject.com/kb/obs-studio-overview, https://obsproject.com/kb/launch-parameters
- https://github.com/obsproject/obs-websocket, https://github.com/obsproject/obs-websocket/blob/master/docs/generated/protocol.md, https://pypi.org/project/obsws-python/
- https://github.com/opencv/opencv/blob/4.x/modules/videoio/include/opencv2/videoio.hpp, https://github.com/opencv/opencv/blob/4.x/modules/videoio/src/cap_ffmpeg_impl.hpp
- https://pyav.basswood.io/docs/stable/api/container.html, https://pypi.org/project/av/

**Otros**

- https://docs.aws.amazon.com/AmazonS3/latest/API/API_GetObject.html (403 de S3 para claves inexistentes sin `s3:ListBucket`)
