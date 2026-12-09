# 16 — Amuletos en el campo

**What to build:** `live` lee los Amuletos de cada lado del campo, con nombre y, si tiene, la cuenta regresiva. El tablero en vivo (ticket 12) los muestra junto a los Seguidores. Hoy el campo solo cuenta los Seguidores, por sus insignias de ataque y defensa, y los Mazos que juegan con Amuletos quedan sin campo. Por ejemplo, Páramo de la Destrucción en tu Mazo Dimensional.

**Blocked by:** 12 — Tablero en vivo: líderes, campo y posible jugada del Rival

**Status:** needs-triage

## Para qué

- **Ver el campo completo**, en tus Mazos y en los del Rival.
- **Fusión de Amuletos (ticket 15):** cuando una Carta con Fusión que es un Amuleto sale en grande, cruzar con el campo para saber si fue jugada o Fusión. Mientras este ticket no exista, queda dudosa con ⚠.

## Lo que ya sabemos

- **Los Amuletos no tienen ataque ni defensa:** la lectura actual, por insignias (`vision/field.py`), no los ve. Hace falta otra señal (forma del marco, posición en la fila) y nombrarlos con el catálogo (`type` 2 en `cards`).
- **Cuenta regresiva:** algunos Amuletos la tienen, con una insignia propia.
- **Riesgos:**
  - animaciones;
  - que el juego recentra las Cartas de la fila;
  - Amuletos y Seguidores mezclados en la misma fila.

## Preguntas abiertas (para triar)

1. ¿Basta con la presencia y el nombre, o también hace falta la cuenta regresiva?
2. Qué capturas de referencia hacen falta (tecla G): Amuleto solo, mezclado con Seguidores, con y sin cuenta regresiva, de tu lado y del Rival.

## Tareas

- [ ] Triar las preguntas abiertas.
- [ ] Capturas de referencia con G.
- [ ] Detectar y nombrar Amuletos en el campo. Tests con capturas.
- [ ] Mostrarlos en el tablero en vivo. Tests.
- [ ] Usarlos para la Fusión de Amuletos (ticket 15).
- [ ] Probar en una Partida real.
