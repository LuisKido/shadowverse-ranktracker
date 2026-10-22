# 04 — Mazos: Listas duplicadas, sugerencias, historial, diff y Etiquetas

**What to build:** Cuando pego el link de un mazo que ajusté, la app reconoce si es exactamente una Lista que ya tengo, o me sugiere a qué Mazo pertenece ("37/40 en común con Swordcraft Imperial") para que la asigne con un clic o cree un Mazo nuevo. En cada Mazo veo el historial de sus Listas, qué cambió entre una y la anterior, y puedo ponerle Etiquetas libres.

**Blocked by:** 03 — Importar una Lista desde un link a un Mazo nuevo

**Status:** ready-for-agent

- [ ] El preview indica si ya existe una Lista idéntica (mismas copias por Carta). Si existe, la confirmación la reutiliza y no crea nada nuevo.
- [ ] El preview devuelve sugerencias de Mazos de la misma Clase, ordenadas por Cartas en común (contando copias) con la última Lista de cada Mazo.
- [ ] La confirmación permite asignar la Lista nueva a un Mazo existente (pasa a ser su última Lista) o crear un Mazo nuevo.
- [ ] Ver un Mazo muestra su historial de Listas con fechas.
- [ ] El diff entre dos Listas (Cartas que entran y que salen, con copias) es un cálculo puro probado, y la interfaz lo muestra contra la Lista anterior.
- [ ] Se pueden agregar y quitar Etiquetas en un Mazo y renombrarlo. Las Etiquetas se normalizan (sin espacios sobrantes y sin distinguir mayúsculas al comparar).
- [ ] La interfaz de importación muestra el resultado "Lista ya existente" o las sugerencias, con la opción de crear un Mazo nuevo.
