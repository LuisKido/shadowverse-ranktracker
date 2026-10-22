# Backend en Python para todas las fases

El backend es Python (FastAPI + SQLite) desde la Fase 1, aunque esa fase sea solo un CRUD con estadísticas que también se podría hacer en TypeScript. El frontend es React/TS. La razón es la Fase 2: la captura de pantalla y la visión por computadora (OpenCV, template matching y OCR) son más maduras en Python. Así, la detección automática escribe en el mismo modelo y la misma base de datos que el registro manual, sin un segundo servicio ni un contrato entre procesos.

## Considered Options

- **Todo TypeScript (Node) con un proceso aparte en Python solo para la visión**: obliga a mantener dos runtimes y un protocolo entre ellos.
- **Electron (como SVWB-Analyzer)**: facilita el overlay de la Fase 3, pero es más pesado y la visión seguiría necesitando código nativo (Rust o Python). El overlay se puede resolver más adelante sin cambiar el backend.
