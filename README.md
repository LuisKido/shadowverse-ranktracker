# Shadowverse RankTracker

Registro personal de Partidas de Shadowverse: Worlds Beyond (cliente LatAm) y estadísticas por Carta, Turno, Mulligan y Evolución. Vocabulario en [CONTEXT.md](CONTEXT.md); decisiones en [docs/adr/](docs/adr/).

- `backend/`: Python + FastAPI + SQLite (migraciones con Alembic). Escucha solo en `127.0.0.1:8000`.
- `frontend/`: React + TypeScript (Vite) en `http://localhost:5173`; redirige `/api` al backend.

## Requisitos

- Python 3.12+ (lanzador `py` de Windows).
- Node.js 20+.

## Instalación

```sh
npm install        # herramientas de la raíz (concurrently)
npm run setup      # crea backend/.venv con sus dependencias e instala el frontend
```

## Desarrollo

```sh
npm run dev        # levanta backend y frontend juntos
```

Abrir `http://localhost:5173`. La página debe decir "Backend conectado".

### Primer uso

1. **Mazos**: pega el link de tu mazo del Deck Portal LatAm, revisa la Lista y guárdala con un nombre. Si el catálogo está vacío, se descarga solo.
2. **Partida**: elige la Lista y el Orden de turno, y empieza.
   - Escribe parte del nombre de la Carta y usa ↑/↓ y Enter para registrarla.
   - Ctrl+Enter pasa al siguiente Turno. Ctrl+Z deshace el último evento.
   - Para cerrar, elige la Clase rival y el Resultado, y luego "Cerrar Partida".
3. **Catálogo**: "Actualizar catálogo" descarga las Cartas de un set nuevo.

Al arrancar, el backend aplica las migraciones pendientes sobre `backend/ranktracker.db`, que está ignorado por git. Para usar otra base, define `RANKTRACKER_DATABASE_URL` (por ejemplo `sqlite:///C:/ruta/otra.db`).

Para crear una migración nueva:

```sh
cd backend
.venv\Scripts\alembic revision -m "descripcion"
```

## Detección desde grabaciones (Fase 2, en curso)

Lista las Partidas de una grabación de OBS, con su Orden de turno, su Resultado, sus Turnos y las Cartas jugadas en cada uno:

```sh
cd backend
.venv\Scripts\python -m ranktracker.vision.scan "..\samples\grabaciones\partida.mp4"
```

Analiza 4 fotogramas por segundo y solo mira la pantalla (ADR 0001). Las Cartas se leen con el OCR de Windows, que necesita el idioma de OCR en español (`Get-WindowsCapability -Online -Name 'Language.OCR*'`), y se comparan con los nombres del catálogo local. Con Cartas, el análisis va unas 4 veces más rápido que el video; con `--sin-cartas`, unas 15. Las plantillas de la interfaz están en `backend/ranktracker/vision/templates/`.

### En vivo, mientras juegas

No hace falta OBS: el comando captura la ventana del juego directamente (Windows Graphics Capture) y **registra la Partida en la app mientras juegas**. En la pantalla Partida la ves llenarse sola, con la marca "Detectada", y puedes corregir o agregar a mano lo que falte. En la consola también se ven los Turnos y las Cartas a medida que ocurren. Juega en ventana o en pantalla completa sin bordes; con pantalla completa exclusiva la captura puede salir negra.

Con el backend corriendo (`npm run dev`, o el backend solo):

```sh
cd backend
.venv\Scripts\python -m ranktracker.vision.live                 # usa la Lista de tu última Partida
.venv\Scripts\python -m ranktracker.vision.live --mazo princesa   # la Lista actual del Mazo con ese nombre
.venv\Scripts\python -m ranktracker.vision.live --sin-app       # solo consola, sin registrar
.venv\Scripts\python -m ranktracker.vision.live --video "..\samples\grabaciones\partida.mp4" --velocidad 10 --app http://127.0.0.1:8001   # simulado, contra un backend de prueba
```

- **Partida que empezó antes de arrancar `live`:** no se registra, porque no se vio el mulligan y no se sabe el Orden de turno.
- **Turnos avanzados a mano:** el detector no los vuelve a avanzar.
- **Partida cerrada o borrada a mano:** deja de escribirla.
- **Clase del Rival:** sale de sus Cartas no neutrales.

Si detecta algo mal, pulsa **G** en la consola (antes de 30 s): guarda las imágenes de los últimos 30 segundos en `samples/capturas/<fecha y hora>/`, con el mismo minuto y segundo que muestra la consola, para revisar qué vio.

## Tests

```sh
npm test               # ambas suites
npm run test:backend   # pytest
npm run test:frontend  # vitest
```

Costuras de test (ver la spec en `.scratch/fase-1-registro-manual/spec.md`):

1. **API HTTP** (`backend/tests/`): la app FastAPI con `TestClient` y una SQLite temporal por test (fixture `client`).
2. **Fuente LatAm** (`backend/tests/test_latam_source_contract.py`): un contrato que toda implementación del puerto `LatamSource` debe cumplir. Hoy corre contra `FakeLatamSource`, que usa respuestas reales grabadas en `backend/tests/fixtures/latam/`. Ningún test llama al sitio real.
3. **Frontend** (`frontend/src/**/*.test.tsx`): vitest + Testing Library contra `fakeApiClient`.
4. **Visión** (`backend/tests/test_vision_*.py`): la línea de tiempo y las Cartas jugadas con secuencias sintéticas; el clasificador y el lector de Cartas contra fotogramas reales etiquetados en `samples/fixtures/frames/<estado>/` y `samples/fixtures/cards/<nombre de la Carta>/` (ignorados por Git; esos tests se saltan si la carpeta falta o si no hay OCR de Windows).
