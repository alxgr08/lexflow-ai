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

## Fase 2 — Clasificación documental con NLP (2026-12-18)

### Decisiones

- **Dataset sintético** con 32 plantillas independientes, en lugar de documentos reales. Así no hay datos personales y se puede evaluar con plantillas que el modelo nunca vio.
- **Evaluación principal: validación cruzada dejando fuera una plantilla por categoría.** La primera evaluación, una sola partición reservada, daba 71 %, pero resultó frágil: una clase llegó a 0 % de recall. La división aleatoria da 100 % y se reporta solo como referencia.
- **Regularización elegida por log-loss.** La primera versión la elegía por F1 y producía probabilidades planas (confianza media de 0,33): con un umbral de 0,6, todo habría ido a revisión. Con log-loss, la confianza de los aciertos sube a 0,76 y la de los errores queda en 0,43.
- **Umbral de 0,6** según el análisis de cobertura y exactitud: el 60 % se clasifica automáticamente con un 94 % de acierto.
- **La decisión humana prevalece.** Las reclasificaciones posteriores se guardan, pero no sobrescriben una corrección manual.
- **La categoría se cambia solo por `PATCH /classification`** y ya no desde la edición de metadatos. Así cada cambio queda auditado como revisión.
- **Migración portable.** La migración autogenerada usaba `server_default=sa.text('0')`, que solo funciona en SQLite. Se cambió a `sa.false()`, que también funciona en PostgreSQL.

### Completado

- Generador del dataset, preprocesamiento, entrenamiento con validación anidada, métricas en JSON y artefacto versionado.
- Tabla `classifications`, columna `documents.needs_review`, paso de clasificación en el pipeline, reclasificación, corrección y confirmación manual, y endpoint de métricas.
- Frontend:
  - tarjeta de clasificación con el top 3 de predicciones y acciones de revisión;
  - columna de confianza y filtro de revisión en la lista;
  - página *Clasificación* con indicadores, matriz de confusión, umbral y métricas por clase.

### Pruebas (resultado real)

- `pytest` sobre SQLite y sobre PostgreSQL 17: **45 passed** en ambos.
- Migración aplicada sobre la base PostgreSQL existente del entorno Docker, sin pérdida de datos.
- Revisión visual con capturas en Edge headless (escritorio y móvil). Se corrigieron los encabezados truncados de la matriz de confusión.

### Pendiente o limitaciones

- La clase "Otros" tiene un recall bajo (16,7 %) con plantillas nuevas.
- No hay reentrenamiento a partir de las correcciones manuales.

## Fase 3 — Extracción de datos, dashboard y reportes (2026-12-18)

### Decisiones

- **Extracción híbrida.** Se usan expresiones regulares para los formatos fijos y spaCy para los nombres. Una primera prueba de spaCy sin filtrar devolvió "Convenio", "PRIMERA" y "S/" como personas, con una precisión de 49 % en personas y de 5 % en organizaciones. Con filtros de reglas y regex de razón social, el F1 llegó a 87,8 % y 92,7 % ([detalle](ENTITY_EXTRACTION.md)).
- **Modelo `es_core_news_sm`** (unos 13 MB, CPU, gratuito), fijado por URL y hash en `requirements.txt` para que el build sea reproducible.
- **Las decisiones humanas sobreviven al reprocesamiento**, igual que en la clasificación: los datos verificados, corregidos o añadidos se conservan y los descartados no reaparecen.
- **Indicadores con SQL agregado** (`COUNT`, `AVG`, `GROUP BY`) sobre los documentos visibles para cada usuario. La agrupación por periodo usa `date_trunc` en PostgreSQL y `strftime` en SQLite, y los periodos vacíos se rellenan.
- **Reportes con pandas + openpyxl.** Los reportes usan la misma consulta que la lista de documentos, así que respetan los mismos filtros y permisos. Las fechas se exportan en hora de Lima, y el CSV lleva BOM para que Excel muestre bien las tildes.
- **Recharts se carga bajo demanda** solo en el dashboard. El bundle inicial bajó de 796 KB a 330 KB.

### Completado

- Tabla `extracted_entities` (migración `094d48afb43e`) y paso del pipeline.
- Endpoints para listar, añadir, corregir, verificar y descartar datos, con auditoría.
- La búsqueda también encuentra coincidencias en los datos extraídos.
- Endpoints del dashboard (indicadores, categorías, serie temporal, histograma de confianza) y lista de usuarios para el administrador.
- Reporte Excel de 4 hojas (Documentos, Datos extraídos, Indicadores, Por categoría) y CSV.
- Frontend:
  - pestaña *Datos extraídos* agrupada por tipo, con enlace a la página del texto;
  - página *Dashboard* con filtros, 6 indicadores, 4 gráficos con tooltip y vista en tabla;
  - exportación desde la lista de documentos.

### Pruebas (resultado real)

- `pytest` sobre SQLite y PostgreSQL 17: **61 passed** en ambos.
- Migración aplicada sobre la base PostgreSQL del entorno Docker.
- Prueba en Docker con 8 PDF sintéticos (uno por categoría): 27 datos extraídos, Excel con las 4 hojas y CSV correctos.
- Capturas en Edge headless (escritorio y móvil).

### Pendiente o limitaciones

- La evaluación de personas y organizaciones usa un corpus sintético; con documentos reales las cifras serían menores.
- El modelo `sm` de spaCy prioriza el tamaño y la velocidad. `es_core_news_md` o un modelo ajustado mejorarían el recall de personas.

## Próximas fases

4. Resúmenes con IA mediante una capa de proveedor (Gemini primero, luego OpenAI o Anthropic).
5. RAG con embeddings y fuentes, OCR, despliegue y documentación final.
