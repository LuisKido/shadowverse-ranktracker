# Catálogo y Listas desde endpoints no documentados del sitio LatAm

El catálogo de Cartas (incluidas las Cartas generadas) y la decodificación de Listas salen de los endpoints JSON públicos, pero no documentados, que usa el sitio oficial `latam.shadowverse-wb.com`. Son `CardList/cardList` con `Lang: es` y `DeckBuilder/deckHashDetail`, que convierte el link de mazo del Deck Portal en las 40 cartas exactas. Es la única fuente oficial con los nombres en español latinoamericano y con el pool del servicio LatAm, que tiene su propio calendario de expansiones, distinto del global. A cambio, es frágil: Cygames puede cambiarla sin aviso.

## Consequences

- El catálogo se guarda localmente y solo se actualiza a pedido ("Actualizar catálogo") o cuando un link de mazo trae una Carta desconocida. Si el sitio cambia, la app sigue funcionando con lo que ya tiene guardado.
- Toda la integración con el sitio queda aislada en un solo módulo, para poder adaptarla o reemplazarla sin tocar el resto.

## Considered Options

- **Datasets de la comunidad en GitHub**: reflejan el servicio global, no tienen español LatAm y sus licencias no están claras.
- **Carga manual de cartas**: inviable con más de 200 cartas y sus actualizaciones.
