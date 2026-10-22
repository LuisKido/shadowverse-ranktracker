# Spec: Fase 1 — Registro manual de Partidas y estadísticas

Status: ready-for-agent

> Vocabulario: ver `CONTEXT.md`. Decisiones de arquitectura: ADR 0001 (solo captura de pantalla), ADR 0002 (endpoints del sitio LatAm como fuente de Cartas y Listas) y ADR 0003 (backend Python para todas las fases).

## Problem Statement

Juego Ranked Rotation en Shadowverse: Worlds Beyond (cliente Latinoamérica, en español) y quiero mejorar mis decisiones: qué Cartas conviene jugar en cada Turno, cuáles conservar en el Mulligan y cuándo evolucionar. El juego no me da nada para analizar eso. No tiene historial exportable, los replays se borran en cada mantenimiento de set y ningún tracker existente registra qué Carta se jugó en qué Turno. Hoy todo depende de mi memoria y de impresiones, no de datos.

## Solution

Una aplicación web local que uso en mi segundo monitor mientras juego:

- **Mazos y Listas**: pego el link de mazo que genera el Deck Portal LatAm y la app obtiene la Lista exacta. Yo confirmo si corresponde a un Mazo que ya tengo (con cambios) o a uno nuevo. A los Mazos les pongo Etiquetas.
- **Registro de cada Partida**:
  - antes de empezar: la Lista, el Orden de turno y el Mulligan;
  - en cada Turno: mis Cartas jugadas y las del Rival, y las Evoluciones y Superevoluciones de ambos;
  - al final: el Resultado, si hubo Rendición y el Estado de registro.
  - Todo debe poder registrarse en pocos segundos y con teclado.
- **Dashboard**: estadísticas por Carta y Turno, por Mulligan y por Evolución, filtrables por Orden de turno, Clase rival, Etiqueta del Rival y Mazo o Lista.
- **Catálogo de Cartas** en español, incluidas las Cartas generadas, guardado localmente y actualizable con un botón.

Cada evento guarda la hora exacta en que lo registré. Así, si grabo mis partidas con OBS, en la Fase 2 puedo alinear el video con lo registrado para validar la detección automática.

## User Stories

### Catálogo

1. Como jugador, quiero descargar el catálogo de Cartas del servicio LatAm en español, para que la app muestre los nombres tal como los veo en el juego.
2. Como jugador, quiero que el catálogo incluya las Cartas generadas (Hadas, Marionetas, etc.), para poder registrarlas cuando las juego desde la mano.
3. Como jugador, quiero un botón "Actualizar catálogo", para incorporar las Cartas de un set nuevo cuando salga.
4. Como jugador, quiero que la app siga funcionando con el catálogo ya guardado aunque el sitio oficial no responda, para no depender de él durante una sesión de juego.
5. Como jugador, quiero que, al importar un link de mazo con una Carta que la app no conoce, el catálogo se actualice solo, para no tener que hacerlo a mano cuando sale un set.
6. Como jugador, quiero ver de cada Carta su coste, su Clase, su tipo y si es una Carta generada, para reconocerla rápido en el buscador.

### Mazos, Listas y Etiquetas

7. Como jugador, quiero pegar el link de mazo del Deck Portal LatAm y que la app obtenga las 40 Cartas exactas con sus copias, para no tener que cargar la Lista a mano.
8. Como jugador, quiero ver la Lista decodificada (Cartas, copias, costes y Clase) antes de guardarla, para comprobar que es el mazo correcto.
9. Como jugador, quiero que, si la Lista pegada es idéntica a una que ya tengo, la app la reconozca y la reutilice, para no crear duplicados.
10. Como jugador, quiero que, si la Lista es nueva, la app me sugiera el Mazo de la misma Clase con más Cartas en común (por ejemplo "37/40 en común con Swordcraft Imperial"), para asignarla con un clic.
11. Como jugador, quiero decidir si la Lista nueva pertenece a un Mazo existente o crear un Mazo nuevo con nombre, porque solo yo sé si fue un ajuste o una idea distinta.
12. Como jugador, quiero ver qué cambió entre una Lista y la anterior del mismo Mazo (Cartas que entraron y salieron), para recordar mis ajustes.
13. Como jugador, quiero ver el historial de Listas de cada Mazo con sus fechas, para entender cómo fue evolucionando.
14. Como jugador, quiero agregar y quitar Etiquetas libres en mis Mazos, para agruparlos (por ejemplo "aggro").
15. Como jugador, quiero que un link inválido o que no corresponde a un mazo de 40 Cartas muestre un error claro, para saber que tengo que copiarlo de nuevo.

### Inicio de Partida y Mulligan

16. Como jugador, quiero iniciar una Partida eligiendo la Lista, con la última que usé preseleccionada, para empezar rápido.
17. Como jugador, quiero indicar el Orden de turno (Primero o Segundo), porque cambia todas las estadísticas.
18. Como jugador, quiero que Modo y Formato vengan puestos por defecto en Ranked y Rotation, pero se puedan cambiar, para no tocarlos en el caso normal.
19. Como jugador, quiero registrar las 4 Cartas de mi Mano inicial buscando solo entre las Cartas de mi Lista, para hacerlo en segundos.
20. Como jugador, quiero marcar cada Carta de la Mano inicial como Conservada o Devuelta, para medir mis decisiones de Mulligan.
21. Como jugador, quiero registrar el Reemplazo de cada Carta Devuelta, para saber qué me llegó a cambio.
22. Como jugador, quiero que la app me avise si la cantidad de Reemplazos no coincide con la de Cartas Devueltas, para no guardar un Mulligan inconsistente.
23. Como jugador, quiero indicar la Clase rival cuando la vea, normalmente en su primer Turno, sin que eso bloquee el resto del registro.
24. Como jugador, quiero poner Etiquetas libres al Rival de la Partida (por ejemplo "Dragon rampa"), para marcar su arquetipo.

### Registro de Turnos

25. Como jugador, quiero que la app me muestre de quién es el Turno actual y su número por jugador, siguiendo la alternancia que corresponde a mi Orden de turno, para no tener que contarlo.
26. Como jugador, quiero que el buscador de Cartas tenga siempre el foco y con autocompletado, para registrar una Carta jugada en 2 o 3 segundos.
27. Como jugador, quiero que en mis Turnos el buscador priorice las Cartas de mi Lista y muestre aparte las Cartas generadas, para encontrarlas al instante.
28. Como jugador, quiero que en los Turnos del Rival el buscador ofrezca las Cartas de su Clase, las neutrales y las Cartas generadas, para registrar lo que juega.
29. Como jugador, quiero registrar las Cartas jugadas del Rival solo cuando pueda, porque registrarlas es opcional.
30. Como jugador, quiero registrar una Evolución o Superevolución en el Turno actual indicando el Seguidor objetivo, tanto mías como del Rival, porque son decisiones clave de tempo.
31. Como jugador, quiero pasar al siguiente Turno con un atajo de teclado, para no usar el mouse.
32. Como jugador, quiero ver en pantalla lo registrado en el Turno actual y en los anteriores, para detectar errores.
33. Como jugador, quiero deshacer o borrar el último evento registrado, porque me voy a equivocar al registrar rápido.
34. Como jugador, quiero volver a un Turno anterior para corregir o agregar eventos, porque a veces me acuerdo tarde.
35. Como jugador, quiero que la misma Carta pueda registrarse varias veces en un Turno o en la Partida, porque puedo jugar varias copias o varias Cartas generadas iguales.
36. Como jugador, quiero que cada evento guarde la hora exacta en que lo registré, para poder alinearlo con mis grabaciones en la Fase 2.
37. Como jugador, quiero que la app me advierta (sin bloquearme) si registro como mía una Carta que no está en mi Lista y no es una Carta generada, porque probablemente me equivoqué de Carta.

### Cierre de Partida

38. Como jugador, quiero registrar el Resultado (Victoria o Derrota), para que la Partida cuente en las estadísticas.
39. Como jugador, quiero marcar si la Partida terminó por Rendición, para distinguirla de una partida terminada por daño.
40. Como jugador, quiero marcar el Estado de registro (Completo, Incompleto o Inválido), para que las estadísticas usen solo datos confiables.
41. Como jugador, quiero poder cambiar el Estado de registro de una Partida más tarde, por ejemplo para marcarla Inválida si descubro un error.
42. Como jugador, quiero agregar una nota libre a la Partida, para recordar algo puntual.
43. Como jugador, quiero que una Partida en curso no se pierda si cierro el navegador o recargo la página, para retomarla.

### Historial

44. Como jugador, quiero ver la lista de mis Partidas con fecha, Mazo, Clase rival, Orden de turno, Resultado y Estado de registro, para revisarlas.
45. Como jugador, quiero abrir una Partida pasada y ver su Mulligan y todos sus Turnos, para repasarla.
46. Como jugador, quiero editar o borrar una Partida pasada, para corregir errores.

### Estadísticas

47. Como jugador, quiero ver el winrate de cada una de mis Cartas según el Turno en que la jugué, para saber en qué Turno rinde más.
48. Como jugador, quiero ver junto a cada winrate su tamaño de muestra y un intervalo de confianza, y que las muestras chicas aparezcan marcadas, para no sacar conclusiones de pocos datos.
49. Como jugador, quiero comparar el winrate de las Partidas en que jugué una Carta con el de las Partidas en que estaba en mi Lista y no la jugué, para medir su impacto.
50. Como jugador, quiero ver por Carta con qué frecuencia la conservo o la devuelvo en el Mulligan, y el winrate en cada caso, para mejorar mis Mulligans.
51. Como jugador, quiero ver en qué Turno hago mi primera Evolución y mi primera Superevolución y cómo se relaciona con el winrate, para afinar mi tempo.
52. Como jugador, quiero ver mi winrate general por Clase rival y por Orden de turno, para saber contra qué sufro.
53. Como jugador, quiero filtrar todas las estadísticas por Orden de turno, Clase rival, Etiqueta del Rival y Mazo o Lista, para analizar situaciones concretas.
54. Como jugador, quiero ver las Cartas del Rival que más aparecen según su Clase, para anticipar lo que voy a enfrentar.
55. Como jugador, quiero que las Partidas Incompletas solo cuenten para el winrate general y las Inválidas no cuenten para nada, para que mis números sean confiables.

## Implementation Decisions

### Arquitectura

- Aplicación local para un solo usuario, sin autenticación. El backend es Python (FastAPI) y escucha solo en `localhost`. El frontend es React + TypeScript (Vite) y se usa desde el navegador en el segundo monitor (ADR 0003).
- Persistencia en una base SQLite local, excluida del repo. El esquema se versiona con migraciones desde el inicio, porque la Fase 2 lo va a extender.
- El frontend se comunica con el backend solo por la API HTTP JSON. Toda la lógica de dominio y de estadísticas vive en el backend.

### Módulos

1. **Fuente LatAm** (_LatamSiteClient_): el único módulo que conoce el sitio oficial (ADR 0002). Su interfaz:
   - `fetch_cards()`: devuelve el catálogo completo en español, Cartas generadas incluidas. Pagina de a 30 (`offset`), usa el header `Lang: es` y el parámetro que incluye tokens.
   - `decode_deck(hash)`: devuelve la Clase, el Formato y las copias por `card_id` de la Lista. Falla con un error de dominio si el sitio responde que el hash no corresponde a un mazo válido (`result_code` distinto de 1).
   - Extraer el hash de un link del Deck Portal (parámetro `hash` de la URL) es una función pura, separada del cliente.
   - El resto del sistema depende de una interfaz (puerto) de este módulo, no del cliente concreto. En los tests se usa un fake con JSON grabados.
   - Datos útiles del sitio, ya verificados:
     - campos de una Carta: `card_id`, `base_card_id`, `name`, `cost`, `atk`, `life`, `class`, `type`, `card_set_id`, `rarity`, `is_token`, `is_include_rotation`, `card_image_hash`;
     - las Cartas generadas tienen `is_token: true` y `card_set_id` 90000;
     - Clase 0 corresponde a neutral.
2. **Catálogo** (_CardCatalog_): guarda y consulta las Cartas localmente.
   - Operaciones: sincronizar desde la Fuente LatAm (upsert por `card_id`; nunca borra Cartas ya referenciadas por Partidas) y buscar por texto con filtros (Clase, neutral, generadas, pertenencia a una Lista).
   - La búsqueda no distingue mayúsculas ni tildes ("angel" encuentra "Ángel").
3. **Mazos** (_Decks_): Mazo (nombre, Clase, Etiquetas) y Lista (Mazo, copias por Carta, fecha y hash de origen).
   - Importar un link sigue dos pasos. Primero, **preview**: devuelve la Lista decodificada, si ya existe una Lista idéntica y las sugerencias de Mazo de la misma Clase ordenadas por Cartas en común con su última Lista. Después, **confirmación**: asigna la Lista a un Mazo existente o crea un Mazo nuevo.
   - Dos Listas son idénticas si tienen las mismas copias por Carta.
   - El diff entre Listas es un cálculo puro: Cartas que entran y salen, con copias.
   - Las Etiquetas son texto libre, normalizado (sin espacios sobrantes, sin distinguir mayúsculas al comparar). Las de Mazo y las de Rival son el mismo concepto, pero se guardan aparte.
4. **Partidas** (_Matches_): es el agregado central.
   - **Partida**: Lista, Orden de turno, Modo (por defecto Ranked), Formato (por defecto Rotation), Clase rival (opcional hasta el cierre), Etiquetas del Rival, Resultado, Rendición (sí/no), Estado de registro, nota, fecha de inicio y de cierre.
   - **Mulligan**: exactamente 4 Cartas de la Mano inicial, cada una Conservada o Devuelta. Debe haber tantos Reemplazos como Cartas Devueltas.
   - **Evento de Turno**: jugador (propio o Rival), número de Turno por jugador, tipo (Carta jugada, Evolución o Superevolución), Carta y hora de registro. En la Evolución y la Superevolución, la Carta es el Seguidor objetivo. El orden dentro del Turno no tiene significado en la Fase 1.
   - **Turno actual**: se deriva de los eventos y del Orden de turno (yo Primero: mi T1, su T1, mi T2…; yo Segundo: su T1, mi T1, su T2…). "Siguiente turno" es una operación explícita, porque un Turno puede quedar sin eventos.
   - Las Partidas en curso se guardan en el backend a medida que se registran.
   - Para cerrar una Partida se exige Resultado y Clase rival.
   - **Validaciones**:
     - Bloquean: Cartas inexistentes en el catálogo; Mulligan inconsistente; eventos fuera de una Partida en curso, salvo al editar Partidas cerradas.
     - Solo advierten: una Carta propia que no está en la Lista y no es generada; una Carta del Rival que no es de su Clase, neutral ni generada.
     - **No** se validan reglas del juego, como desde qué Turno se puede evolucionar o el máximo de 2 Evoluciones, porque hay Cartas que las alteran.
5. **Estadísticas** (_Stats_): solo lectura. Calcula todo a partir de las Partidas.
   - Las Partidas **Inválidas** no cuentan para nada. Las **Incompletas** solo cuentan para el winrate general (por Clase rival y por Orden de turno). Las métricas por Carta, Mulligan y Evolución usan solo Partidas **Completas**.
   - Filtros comunes: Orden de turno, Clase rival, Etiqueta del Rival, Mazo o Lista, y Modo/Formato (por defecto Ranked/Rotation).
   - Métricas:
     1. Winrate por Carta y Turno jugado. La unidad es la combinación Partida–Carta–Turno: si se juegan 2 copias en el mismo Turno, cuenta una vez.
     2. Winrate de las Partidas en que una Carta se jugó al menos una vez, comparado con las Partidas en que estaba en la Lista y no se jugó.
     3. Mulligan por Carta: cuántas veces apareció en la Mano inicial, tasa de Conservada, winrate cuando se Conserva y cuando se Devuelve.
     4. Winrate según el Turno de la primera Evolución propia y según el de la primera Superevolución, incluyendo el grupo "no evolucionó".
     5. Winrate general por Clase rival y por Orden de turno.
     6. Cartas del Rival más vistas por Clase rival, contadas como Partidas en que aparecieron.
   - Cada winrate se entrega con n, victorias y un intervalo de Wilson al 95 %. Una muestra es "chica" si n < 10; el umbral es un parámetro.
   - Las Cartas se agrupan por `base_card_id`, para que una reimpresión cuente como la misma Carta.

### API (contratos a nivel de recurso)

- **Catálogo**: sincronizar y buscar.
- **Mazos**: listar; preview de importación desde link; confirmar importación; ver un Mazo con su historial de Listas; diff entre Listas; editar nombre y Etiquetas.
- **Partidas**:
  - crear;
  - registrar o reemplazar el Mulligan;
  - agregar o borrar eventos de Turno;
  - avanzar Turno;
  - actualizar datos: Clase rival, Etiquetas, nota;
  - cerrar con Resultado, Rendición y Estado de registro;
  - listar con filtros, ver detalle, editar y borrar;
  - obtener la Partida en curso.
- **Estadísticas**: un endpoint por métrica, todos con los mismos filtros.
- Errores de dominio con códigos claros: link inválido, Carta desconocida, Mulligan inconsistente y Partida ya cerrada. Las advertencias van en la respuesta exitosa, no como error.

### Interfaz

- Pantallas: Registro de Partida (la principal), Mazos, Historial, Dashboard y Catálogo.
- El Registro de Partida está optimizado para el segundo monitor y el teclado:
  - buscador siempre enfocado, con navegación por flechas y Enter para registrar la Carta jugada;
  - atajos para cambiar el tipo de evento (Evolución o Superevolución) y para "siguiente turno";
  - deshacer el último evento;
  - indicador visible de Turno actual y de jugador.
- Las imágenes de Cartas son opcionales: el sitio devolvió 403 al pedirlas directamente. La interfaz debe funcionar bien solo con nombre, coste y Clase.
- Interfaz en español.

## Testing Decisions

- **Qué es un buen test aquí**: verifica comportamiento observable a través de una costura pública, nunca detalles internos (tablas, funciones privadas, estructura de componentes). Un refactor que no cambia el comportamiento no debe romper tests. TDD con ciclo rojo-verde-refactor.
- **Seam 1, la API HTTP del backend (pytest)**: es la costura principal. Los tests usan la app FastAPI con un cliente de test y una SQLite temporal por test, y cubren:
  - importación de Listas (preview, detección de duplicados, sugerencias por Cartas en común, confirmación, diff);
  - ciclo completo de una Partida (creación, Mulligan y sus validaciones, eventos de ambos jugadores, avance y derivación del Turno actual, deshacer, cierre, edición posterior y cambio de Estado de registro);
  - **todas las estadísticas** construyendo escenarios de Partidas a través de la API: exclusión de Inválidas, Incompletas solo en el winrate general, unidad Partida–Carta–Turno, intervalos de Wilson, marca de muestra chica, filtros y agrupación por `base_card_id`.
- **Seam 2, la Fuente LatAm (puerto)**: en los tests de la API se reemplaza por un fake alimentado con **JSON reales grabados** del sitio (páginas de `cardList` con `Lang: es` incluyendo tokens, una respuesta de `deckHashDetail` válida y una inválida). Ningún test llama al sitio real. El cliente concreto se prueba aparte contra esas mismas respuestas grabadas, servidas por un transporte HTTP falso, para verificar paginación, headers y manejo de `result_code`. La extracción del hash desde el link se prueba como función pura con links reales.
- **Seam 3, el flujo de registro en el frontend (vitest + Testing Library)**: contra un cliente de API falso. Cubre:
  - el foco en el buscador;
  - registrar una Carta con teclado (escribir, flechas, Enter);
  - la prioridad de la Lista y la sección de Cartas generadas en el Turno propio;
  - el pool de Clase rival, neutrales y generadas en el Turno del Rival;
  - el atajo de siguiente turno;
  - deshacer y la visualización de advertencias.
  - El Dashboard no tiene tests de UI propios: su lógica está cubierta por el Seam 1.
- **Prior art**: el repo no tiene código todavía; estos tests son la base. Como fixture inicial se puede usar el mazo Swordcraft del usuario. Link de ejemplo: `https://latam.shadowverse-wb.com/es-419/deck/detail/?hash=2.2.cEpU.cEpU.cYLU.cYLU.cYb6.cYb6.cYqk.cYqk.cc-q.cc-q.cc-q.cc--.cc--.cc--.cdE8.cdE8.cdEI.cdEI.cdEI.cdTc.cdTc.cdTc.cdTm.cdTm.cdTm.cdTw.cdTw.cdTw.cdU4.cdU4.cdU4.cdWk.cdjE.cdjE.cdjE.cdjO.cdjO.cdjO.cdjY.cdjY&lang=es`. Al decodificarlo se obtienen 40 Cartas de Clase 2 (Swordcraft), por ejemplo Phildau, Guardia Leonino (10103110) ×2 y Amalia, Paladina Aceroluz (10123140) ×3.

## Out of Scope

- **Fase 2**:
  - captura de pantalla y visión por computadora;
  - registro de robos;
  - orden de las acciones dentro del Turno;
  - registro automático del Rival;
  - Rol (presionar o defender);
  - estado del campo y vida de los líderes.
- **Fase 3**: overlay sobre el juego.
- Distinguir "el Rival no jugó nada" de "no registré su Turno". En la Fase 1 lo del Rival es opcional y solo alimenta conteos de aparición.
- Validar reglas del juego (Turnos de evolución, máximos de puntos, tamaño de mano).
- Arena 2Pick y otros Modos o Formatos en la interfaz. Los campos existen, pero el foco es Ranked Rotation.
- Seguimiento de rango o puntos de ranked.
- Cliente global (no LatAm), juego en móvil, multiusuario, nube, sincronización entre dispositivos y exportación de datos.
- Mulligan del Rival.

## Further Notes

- La Fuente LatAm depende de endpoints no documentados (ADR 0002). Si cambian, solo debería tocarse ese módulo; el catálogo local permite seguir registrando mientras tanto.
- La versión LatAm salió el 8 de octubre de 2026 y su pool es chico: unas 198 Cartas jugables y 241 con Cartas generadas. Esto hace viable registrar a mano las Cartas del Rival y facilitará la Fase 2.
- Las estadísticas de una sola persona tienen poca muestra y sesgo de supervivencia (las Cartas de Turnos tardíos aparecen más en Partidas que ya iban bien). Los intervalos de confianza y la marca de muestra chica existen para no sobreinterpretar.
- Para preparar la Fase 2, se recomienda grabar las Partidas con OBS o Win+G. La hora exacta de cada evento permite alinear el video con lo registrado.
- Los detalles del flujo de registro se van a refinar con el uso real. Conviene priorizar una primera versión usable del Registro de Partida antes de pulir el Dashboard.
