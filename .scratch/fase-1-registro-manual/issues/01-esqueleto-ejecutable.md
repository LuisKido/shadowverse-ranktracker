# 01 — Esqueleto ejecutable

**What to build:** La base sobre la que se apoyan todos los demás tickets. Con un solo comando levanto backend y frontend en local, abro el navegador y veo una página que confirma que el frontend habla con el backend. Los tests de backend y de frontend corren y pasan. Este ticket es el único que no entrega funcionalidad de usuario: deja preparadas las costuras de test definidas en la spec.

Contexto: spec en `.scratch/fase-1-registro-manual/spec.md`, glosario en `CONTEXT.md` y ADRs 0001–0003 en `docs/adr/`.

**Blocked by:** None — can start immediately.

**Status:** done

**Done:** 9630843

- [x] Backend Python con FastAPI que escucha solo en `localhost`, con un endpoint de salud.
- [x] Persistencia SQLite local, con esquema versionado por migraciones desde el inicio. El archivo de base de datos está ignorado por git.
- [x] Frontend React + TypeScript (Vite) que muestra el estado del backend llamando a su API. La interfaz está en español.
- [x] Seam 1 listo: pytest con un cliente de test de la app y una SQLite temporal aislada por test, más un test de ejemplo contra el endpoint de salud.
- [x] Seam 2 listo: existe el puerto de la Fuente LatAm con sus dos operaciones, `fetch_cards` y `decode_deck`, y un fake alimentado con los JSON reales grabados en `.scratch/fase-1-registro-manual/fixtures/latam/` (9 páginas de `cardList` en español con tokens, un `deckHashDetail` válido y uno inválido). Los fixtures se copian a la carpeta de tests del backend.
- [x] Seam 3 listo: vitest + Testing Library configurados, con un test de ejemplo del frontend contra un cliente de API falso.
- [x] Scripts o instrucciones documentadas para instalar dependencias, levantar todo en desarrollo y correr ambas suites de tests.
