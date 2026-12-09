# 09 — Eventos del Turno: Cartas añadidas a la mano, Ataques y Seguidores destruidos

**What to build:** Además de las Cartas jugadas, el detector registra por Turno y jugador:

- las **Cartas añadidas a la mano**;
- los **Ataques**: qué Seguidor atacó y a qué Seguidor o líder;
- los **Seguidores destruidos**.

Todo con captura de pantalla solamente (ADR 0001). Así las estadísticas pueden responder más que "qué Carta jugué y en qué Turno". Por ejemplo, qué Seguidores cambian el combate o cuáles mueren sin aportar.

**Pedido de Luis:** 2026-12-09, después de las primeras Partidas en vivo con el Mazo Imperial.

**Blocked by:** 03 — Registrar en la app la Partida detectada en vivo (hecho). Los Ataques y los Seguidores destruidos dependen además del **Estado del campo** (spec, "Etapa siguiente").

**Status:** en curso: primero las Cartas añadidas a tu mano.

## Lo que ya sabemos de la pantalla

- **Carta añadida a la mano.** El lector ya la ve y hoy la **descarta** a propósito, para no contarla como Carta jugada (ticket 02: el caso de Nonia, que Prim agrega a la mano).
  - Mano propia en vivo: el nombre aparece centrado, con el borde superior en y≈321 y 24 px de alto.
  - Mano propia en la repetición: x≈1190 o más, borde superior en y≈484.
  - Mano del Rival: centro en x≈766, borde superior en y≈216.
  - Es el paso más barato: basta con registrar lo que ya se reconoce, en vez de tirarlo.
- **Efectos activados.** Abajo a la izquierda aparecen el nombre de la Carta y el texto de su efecto (ticket 06), y suelen decir "Pon … en tu mano". Sirven para confirmar lo anterior y para saber qué Carta lo causó.
- **Ataques y destrucciones.** **No aparece texto.** Solo se ven el número de daño, que el Seguidor desaparece y que baja la defensa del líder. Para saber quién atacó a quién y quién murió hay que seguir a cada Seguidor en el campo, a partir del Estado del campo.

## Tareas

- [ ] **Capturas de referencia.** Luis pulsa G en `live` cuando pasan estas cosas, para ambos jugadores:
  - una Carta añadida a la mano;
  - un Ataque a un Seguidor y otro al líder;
  - un Seguidor destruido en combate y otro destruido por un efecto.
- [x] **Carta añadida a la mano:** se registra en vez de descartarse, con el Turno en que pasó. Solo la propia (decisión de Luis). Ver "Hecho (2026-12-09)".
- [ ] **Modelo:** (`card_added` ya existe) tipos de evento nuevos en `match_events`. Hoy existen `card_play`, `evolve` y `super_evolve`; se agregan `card_added`, `attack` y `destroyed`. El Ataque necesita además un objetivo: otra Carta o el líder. Requiere una migración (por ejemplo `target_card_id` y `target_is_leader`), y que la API y la app los muestren y permitan corregirlos.
- [ ] **Estado del campo:** quedó como "Etapa siguiente" en la spec. Hay que leer los Seguidores de cada fila (nombre, ataque y defensa) y seguirlos entre fotogramas. Es requisito de las dos tareas siguientes.
- [ ] **Ataques:** se detectan siguiendo el Estado del campo. Cuentan el Seguidor que atacó, su objetivo y el Turno.
- [ ] **Seguidores destruidos:** un Seguidor que desaparece del campo. Hay que distinguir si murió, si volvió a la mano o si fue desterrado. Si no se puede asegurar, va como Evento dudoso (ticket 06).
- [ ] **La app** los muestra en "Lo registrado" y en el Historial, y permite marcar "No pasó" o agregar lo que faltó, como hoy con las Cartas jugadas.

## Preguntas abiertas (para Luis)

1. **Orden:** ¿empezamos por las Cartas añadidas a la mano, que es lo barato, y dejamos Ataques y Seguidores destruidos para cuando esté el Estado del campo?
2. **Cartas añadidas a la mano del Rival:** muchas veces se ven boca abajo, sin nombre. ¿Se registran igual, como "una Carta sin nombre"?
3. **Estadísticas:** ¿qué preguntas quieres responder con estos eventos? Por ejemplo: "qué Seguidor rival me destruye más Seguidores" o "cuántos Turnos sobrevive cada Seguidor". Eso define qué datos guardar.

## Decisiones (2026-12-09, Luis)

- **Solo nuestras Cartas.** Las Cartas añadidas a la mano del Rival se dejan como están: no se registran.
- **Todo es automático.** El detector registra los eventos en la Partida sin que Luis haga nada. La app solo sirve para corregir.
- **Orden:** primero las Cartas añadidas a la mano, que el lector ya ve. Los Ataques y los Seguidores destruidos vienen después, con el Estado del campo.

## Diseño de "Carta añadida a la mano" (primera parte)

- **Cómo se reconoce en vivo.** Sale el nombre centrado, como en una jugada, pero más abajo (borde superior en y>280) y en letra más chica (menos de 30 px). La jugada se asienta en y≤280 y, mientras se acerca, su letra mide ~38 px.
- **Repetición.** En la repetición la Carta sale abajo a la derecha, cortada en el borde de la región: por ahora no se registra.
- **Desempate.** Si la misma Carta se ve "añadida" y en menos de 1 s "jugada", es una jugada que todavía se estaba acercando: cuenta como Carta jugada.
- **Cómo se guarda.** Es un evento `card_added` en el Turno en que pasó, aunque sea el del Rival: por ejemplo, la Última Voluntad de tu Seguidor cuando el Rival lo destruye. Siempre significa que la Carta llegó a **tu** mano.
- **Lo que no hace:** no genera avisos de "no está en tu Lista", no cambia la Clase del Rival y no cuenta en las estadísticas de Cartas jugadas.

## Hecho (2026-12-09): Cartas añadidas a tu mano

- **Lector** (`card_reader.py`): `CardPlayReader.see()` devuelve en una sola lectura la Carta jugada y la que va a tu mano. Una Carta va a tu mano si su nombre sale centrado, debajo de donde se asienta una jugada (y>280) y en letra chica (<30 px). Vale para cualquier Carta, generada o del Mazo. Antes, una Carta del Mazo en esa posición contaba como jugada.
- **Detector** (`plays.py`): `DetectedPlay.kind` es `card_play` o `card_added`. Si la misma Carta se ve "añadida" y a menos de 1 s "jugada", es una jugada que se estaba acercando: cuenta solo la jugada.
- **API:** el evento `card_added` va en el Turno en que pasó, aunque sea el del Rival. No genera avisos de Lista ni de Clase y no cuenta en las estadísticas por Carta.
- **`live`:** escribe "+ Carta a tu mano" en la consola y la registra en la app. No usa estas Cartas para deducir la Clase del Rival.
- **App:** salen en "Lo registrado" y en el Historial con el prefijo "A tu mano ·", con borde punteado. "Faltó una Carta" tiene el tipo "Añadida a tu mano".
- **Comprobado** con las capturas en vivo del 8/12: solo detecta la Nonia que agrega Prim, que es lo correcto. Fixture en `samples/fixtures/added/`.

### Caso pendiente

- **Ruby, Querubín Codiciosa** ("Selecciona una carta de tu mano. Devuélvela al mazo") muestra la Carta elegida en el mismo lugar que una que llega a la mano. En la grabación corta, a las 03:01, Leah sale como "añadida a tu mano", pero en realidad volvió al mazo. Antes salía como Carta jugada, que era peor. Para distinguirlos hace falta seguir hacia dónde se mueve la Carta (abajo, a la mano; a la derecha, al mazo) o leer el cuadro del efecto. Pide capturas con G cuando pase.
- **Cartas que van a la mano del Rival** (Partida #7, 2026-12-09): en vivo, a veces aparecen donde aparecen las tuyas. Pasó con Esqueleto y Alas del Deseo, de Shadowcraft, y se registraron como "a tu mano".
  - **Arreglo provisional:** `AppRecorder` registra la Carta como `opponent_card_added` ("A la mano del Rival") si es de la Clase del Rival, esa Clase ya se conoce y no es la de tu Mazo. Luis pidió registrarlas en vez de descartarlas. En la consola de `live` la línea del detector sigue diciendo "a tu mano", y justo después `[app]` aclara: "fue a la mano del Rival: la registro así".
  - **Pendiente:** las Cartas que vuelan arriba a la izquierda hacia la mano del Rival (la Nonia de Prim) todavía no se registran.
  - **Límite:** en un espejo (misma Clase) o antes de conocer la Clase del Rival, no se puede distinguir.
  - **Falta:** ver en qué se diferencian en pantalla. La captura con G de esa Partida empezó 4 s después de Alas del Deseo y no la cubre. Hay que pulsar G antes de que pasen 30 s.
- **Nombre cortado** (Partida #7): tu "Devota de la Usurpación", leída cortada como "Devota de la", se tomó por la "Devota del Lazo" del Rival. Ahora el lector rechaza una lectura inexacta si es el comienzo del nombre de otra Carta.

## Lo que muestra la pantalla en combate (captura del 2026-12-09 12-18-52, 08:12–08:28)

- **Filas:** los Seguidores del Rival van arriba (bordes superiores en y≈240 a 1080p) y los tuyos debajo (y≈470). Cada Seguidor es un retrato con el arte recortado; **no muestra el nombre**.
- **Insignias:** ataque abajo a la izquierda (azul) y defensa abajo a la derecha (roja). El color del número cambia:
  - blanco: valor base;
  - verde: valor aumentado;
  - rojo: Seguidor dañado (por ejemplo, defensa 4 de 6).
- **Indicadores del Seguidor:**
  - marco dorado cuadrado: evolucionado;
  - escudo verde superpuesto: Guardia;
  - brillo turquesa: puede atacar.
- **Daño:** aparece un número grande rojo ("2", "6") sobre el objetivo y un rayo hacia él. No hay texto que diga quién atacó.
- **Seguidor destruido:** desaparece, y los demás de su fila se reacomodan al centro.
- **Líder:** su defensa es un número en un escudo rojo junto al retrato (12 → 7 → …).
- **Otras pantallas:** el menú de batalla (Abandonar/Configuración) puede tapar el campo, y los recuadros de efecto a la izquierda dicen qué hizo cada Carta ("Selecciona … aliado del campo. Obtiene Ímpetu.").
- **Para nombrar a los Seguidores** hay que comparar el arte del retrato con las imágenes del catálogo (`card_image_hash`; la evolucionada está en `evo.card_image_hash`; ver research.md). Hay un riesgo: los estilos de arte alternativos (`style_card_list`).
- **Material para desarrollar:** la grabación larga `2026-10-22 20-02-56.mp4` tiene unas 8 Partidas con combates.

## Plan del combate (decidido el 2026-12-09; ver spec, "Combate y Estado del campo")

- [x] **Parte 1 — Lector del campo** (2026-12-09)
  - [x] Descargar el arte de las Cartas (normal y evolucionado) a una caché local.
  - [x] Sacar cuadros de combate de la grabación larga como fixtures.
  - [x] Casillas de cada fila: posición, ataque y defensa.
  - [x] Nombre de cada Seguidor, comparando su arte.
  - [x] Defensa de los líderes.

  **Hecho — Parte 1 (2026-12-09):**
  - `vision/field.py` (`FieldReader`) lee en ~20 ms por cuadro:
    - los Seguidores de cada fila: posición, ataque y defensa;
    - la defensa de cada líder.
  - **Insignias.** Se buscan por plantilla con máscara (relleno y borde dorado). Un Seguidor necesita su insignia de ataque y su escudo de defensa. Las filas están a una altura fija (y=379 la del rival, y=633 la mía).
  - **Números.** Se leen por vecinos más cercanos sobre el histograma de gradientes (HOG) de la distancia de color al relleno, así que da igual que el número esté blanco, verde o rojo.
    - Insignias: 1155 muestras. Entrenado solo con las de ataque, acierta el 99,4 % de los escudos de defensa.
    - Líderes: modelo aparte, de 594 escudos etiquetados. Sus cifras no se leen como las de las insignias. Con capturas en vivo dejadas fuera acierta el 100 % de los valores con muestras.
  - **Huecos de los números:**
    - En los líderes no hay muestras de 3, 4 ni 9. Por distancia salen como desconocidos, no como otro número.
    - En los Seguidores, los números de dos cifras salen como desconocidos (solo hay una muestra de 10).
    - Para agregar muestras: copiar recortes a `samples/fixtures/campo/{digitos,lider}/<n>/` y correr `python -m ranktracker.vision.field`.
  - **Arte.**
    - `python -m ranktracker.vision.art` descarga el arte normal y el evolucionado de los Seguidores a `backend/card_art/`, fuera de Git (12 MB). El hash del arte evolucionado se guarda en `cards.evo_card_image_hash` (migración 0009) al sincronizar el catálogo.
    - `FollowerIdentifier` compara un parche del retrato, a varias escalas, con el arte de los candidatos. Tarda ~0,4 s por Seguidor con 3 clases y ~1,2 s con todas.
    - En la grabación larga nombró 17 de 20 Seguidores sin errores a la vista.
  - **Hueco del arte: Guardia.** El escudo verde tapa el retrato, así que esos Seguidores quedan sin nombre. La parte 2 debe nombrarlos por la Carta jugada que los trajo y conservar el nombre mientras sigan en el campo. La identificación es lenta, así que solo debe correr cuando aparece un Seguidor nuevo, y fuera del ciclo de captura.
- [ ] **Parte 2 — Eventos simples.** Seguidor destruido, con su causa cuando hay un efecto o un combate que la explique, y daño al líder. Hace falta modelo y migración, y que la app los muestre.
- [ ] **Parte 3 — Ataques deducidos.** Solo los que tienen una única combinación posible.
