# Registro de desarrollo

## Fase 1 — Base del sistema y gestión documental (2026-12-18)

### Decisiones

- **Proyecto nuevo en Python.** El repositorio previo de referencia (registro de asistentes para eventos) estaba en Java / Spring Boot y resolvía otro dominio. Solo se reutilizó el diseño del frontend: el layout con barra lateral, los toasts, los encabezados y la paleta.
- **FastAPI + SQLAlchemy 2 + Alembic.** El esquema se crea solo con migraciones (las pruebas también las usan), nunca con `create_all`.
- **Pipeline con `ThreadPoolExecutor`.** Es suficiente para el prototipo y evita añadir Redis y Celery. Para no procesar un documento dos veces, se reclama de forma atómica (`UPDATE … WHERE status='pending'`). Los documentos interrumpidos se reencolan al arrancar.
- **Reintentos.** Los errores transitorios se reintentan con backoff exponencial, hasta `MAX_PROCESSING_ATTEMPTS`. Los errores permanentes (PDF inválido, archivo ausente) fallan de inmediato.
- **Tabla `document_pages`.** Guarda el texto por página para poder citar páginas más adelante (RAG). `documents.extracted_text` conserva el texto completo para la búsqueda.
- **Documentos ajenos devuelven 404 y no 403**, para no revelar que existen.
- **bcrypt directo en lugar de passlib**, que ya no recibe mantenimiento.

### Completado

- Autenticación: registro, login, `/me`, JWT, roles y administrador inicial por variables de entorno.
- Gestión documental: carga múltiple, validación, deduplicación, almacenamiento, listado con búsqueda, filtros, orden y paginación, detalle, edición, descarga, visor y eliminación.
- Extracción de texto por página, limpieza y detección de páginas escaneadas.
- Estados `pending → processing → completed | error`, historial de trabajos y reprocesamiento.
- Auditoría de actividad.
- Frontend: login y registro, documentos, detalle (texto por página, visor PDF, historial) y actividad.
- Docker Compose (PostgreSQL 17, backend y nginx) y CI con GitHub Actions.

### Pruebas (resultado real)

- `pytest` sobre SQLite: **34 passed**.
- `pytest` sobre PostgreSQL 17 (Docker): **34 passed**.
- Prueba de humo de extremo a extremo contra el stack en Docker: health, registro, carga válida e inválida, extracción completada, búsqueda por contenido, descarga, aislamiento (404 para otro usuario), auditoría, eliminación y ruta SPA.
- Frontend: `tsc` + `vite build` sin errores. `oxlint` reporta 2 advertencias `set-state-in-effect`, que son falsos positivos: el estado se actualiza después de un `await`.

### Pendiente o limitaciones

- OCR: los PDF escaneados se detectan y marcan, pero aún no se leen (Tesseract, Fase 5).
- La búsqueda por contenido usa `ILIKE`. Para volúmenes grandes convendría el full-text search de PostgreSQL.
- El token se guarda en `localStorage`. En producción se evaluarían cookies `httpOnly`.
- Sin limitación de intentos de login (rate limiting).

## Próximas fases

2. Clasificación NLP: dataset sintético etiquetado, TF-IDF + Logistic Regression, métricas reales, umbral de revisión y corrección manual.
3. Extracción de entidades, dashboard y reportes Excel / CSV.
4. Resúmenes con IA mediante una capa de proveedor (Gemini primero, luego OpenAI o Anthropic).
5. RAG con embeddings y fuentes, OCR, despliegue y documentación final.
