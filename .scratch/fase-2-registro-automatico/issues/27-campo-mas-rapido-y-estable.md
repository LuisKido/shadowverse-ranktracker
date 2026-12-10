# 27 — Campo más rápido y estable: nombres que llegan antes y no se pierden

**What to build:** Los Seguidores del campo en vivo (ticket 09) se nombran en una fracción de segundo, conservan su nombre cuando una animación tapa el tablero un momento, y se reintentan si no se reconocieron a la primera.

**Blocked by:** —

**Status:** hecho (rama `stable-field`)

## Pedido de Luis (2026-12-09)

> "Hay que ver si podemos acelerar o dar mucho más estable la detección de la Partida, en especial cuando las Cartas están superevolucionadas."

## Lo que se midió (capturas de `samples/capturas/2026-12-0*` y el registro de la Partida #54)

- Leer el campo (insignias y líderes) tarda 25–50 ms por imagen: no es el problema.
- Nombrar un Seguidor por su arte tarda **~2 s**: compara contra los 299 Seguidores de todas las Clases (arte normal y evolucionado, 12 escalas). Los nombres se piden en fila, de a uno.
- Cuando una animación tapa el tablero (Carta agrandada, superevolución, ataque), el campo se lee vacío durante ~1 s. Eso se toma como real: los Seguidores se borran con sus nombres y, al reaparecer, se vuelven a nombrar (2 s cada uno, en fila).
- Un Seguidor que no se reconoce a la primera (tapado por el velo de un efecto o por la Guardia) queda "?" para siempre, aunque después se vea claro. Zirconia superevolucionada sí se reconoce: el marco grande no es el problema.

## Decisiones (2026-12-09)

1. **Buscar primero entre las Cartas jugadas.**
   - Primero, los Seguidores que ese lado jugó en la Partida, con sus Cartas relacionadas (fichas que generan).
   - Después, los Seguidores de las Clases de esas jugadas, más los neutrales.
   - Al final, todos.
   - Se acepta el primer nivel con un nombre claro (mismas reglas de puntaje y margen de hoy). Con Prim: 2 s → 0,04 s con las jugadas; 0,3–0,45 s con Clase y neutrales.
2. **No borrar por un vacío breve.**
   - Una lectura en que falta algún Seguidor que se estaba mostrando tiene que mantenerse el doble de lecturas (~1,5 s) antes de mostrarse. Vale para el campo entero vacío y para un solo lado tapado. Un Seguidor nuevo se sigue mostrando a los ~0,75 s.
   - Un Seguidor que desaparece se recuerda unos segundos. Si reaparece cerca del mismo lugar con los mismos números, conserva su nombre sin volver a buscarlo.
3. **Reintentar a los "?".**
   - Un Seguidor sin nombre se vuelve a buscar con una imagen nueva cada ~2 s, hasta 5 intentos.
   - Un nombre pedido para un Seguidor que ya no está en el campo no se busca, para no atrasar la fila.

## Criterios de aceptación

- [x] El identificador prueba los niveles en orden y se queda con el primero que da un nombre claro.
- [x] `live` arma los niveles con las jugadas detectadas de cada lado en la Partida en curso.
- [x] Un campo vacío breve no borra los Seguidores; uno que dura, sí.
- [x] Un Seguidor que reaparece con los mismos números conserva su nombre.
- [x] Un Seguidor sin nombre se reintenta cada ~2 s, hasta 5 veces.
- [x] No se busca el nombre de un Seguidor que ya salió del campo.
- [x] Medido con las capturas: el tiempo por Seguidor baja y no se pierden nombres que hoy salen.

## Medición (2026-12-09, capturas `2026-12-09 22-51-44`, reproducidas en tiempo real)

| | Antes | Después |
|---|---|---|
| Nombrar un Seguidor | ~2 s | 0,01–0,03 s (entre las jugadas) |
| Devota del Lazo (Rival) | 2,3 s después de aparecer; se borró con un vacío y se volvió a nombrar | al aparecer; el vacío de 131:39 no se muestra |
| Lishenna (propia) | 3,7 s después, esperando en la fila | al aparecer |

Pendiente: en la Partida #55 un Seguidor propio superevolucionado (8/8) aparecía y desaparecía de la lectura durante varios segundos, y nunca se nombró. No hay imágenes de ese momento: hacen falta capturas (tecla G) para ver si las insignias del marco superevolucionado se pierden.

## Corrección (2026-12-09, Partida #57)

Luis: "no detecta la Lishenna en el campo". Su arte evolucionado coincide al 94 %; el problema era seguir a los Seguidores entre lecturas. Lancero Marioneta (2/1) murió y Titiritero Enamorado (2/2) quedó en su lugar: el watcher los emparejó por cercanía y el Titiritero heredó el nombre. Después, Lishenna evolucionada (4/6) heredó ese mismo nombre.

Decisión: un Seguidor cuyos números cambian (evoluciona, recibe daño o es otro en el lugar de uno que murió) se vuelve a buscar. Conserva su nombre hasta que la búsqueda encuentre uno, y se reintenta como los "?" hasta que se confirme. Un resultado que llega cuando sus números ya cambiaron otra vez se descarta.
