# LexFlow AI

**Sistema inteligente de gestión documental** para automatizar el trabajo administrativo y legal con documentos PDF: carga, extracción de texto, clasificación con NLP, extracción de datos, resúmenes con IA y un asistente de consulta sobre los propios documentos.

Pensado para el flujo de un centro de arbitraje y conciliación, donde llegan a diario contratos, solicitudes, actas y resoluciones que hoy se ordenan y revisan a mano.

[![CI](https://github.com/alxgr08/lexflow-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/alxgr08/lexflow-ai/actions/workflows/ci.yml)

> Proyecto de portafolio. Todos los documentos de prueba y demostración son **sintéticos o públicos**; no contiene información real de personas ni casos.

## Funcionalidades

| Módulo | Estado |
|---|---|
| Autenticación JWT, roles (administrador / usuario) y aislamiento de documentos por usuario | ✅ |
| Carga múltiple de PDF con validación (formato, firma, tamaño, páginas, cifrado) | ✅ |
| Detección de duplicados por hash SHA-256 | ✅ |
| Extracción automática de texto por página (PyMuPDF), limpieza y normalización | ✅ |
| Detección de documentos escaneados (marcados para OCR) | ✅ |
| Procesamiento en segundo plano con estados, reintentos controlados y reprocesamiento manual | ✅ |
| Búsqueda por nombre y contenido, filtros por categoría / estado / fecha, orden y paginación | ✅ |
| Visor PDF, descarga, edición de metadatos y eliminación con datos derivados | ✅ |
| Auditoría de actividad | ✅ |
| Métricas reales del modelo (matriz de confusión, F1 por clase, análisis de umbral) en la app | ✅ |
| Clasificación documental con TF-IDF + Logistic Regression, umbral de revisión y corrección manual | ✅ |
| Extracción de datos (personas, organizaciones, fechas, montos, expedientes, correos, referencias) con regex + spaCy, revisable por el usuario | ✅ |
| Dashboard con indicadores reales, filtros y gráficos (Recharts) | ✅ |
| Reportes Excel (4 hojas) y CSV con los mismos filtros de la lista | ✅ |
| Resúmenes con IA (Gemini, proveedor configurable) | 🔜 Fase 4 |
| Asistente RAG con fuentes y número de página, OCR | 🔜 Fase 5 |

## Modelo de clasificación

TF-IDF (1-2 gramas) + Logistic Regression, entrenado con un [dataset sintético](datasets/synthetic/) de 1 920 documentos en 8 categorías.

| Evaluación | Exactitud | F1 macro |
|---|---|---|
| Plantillas no vistas (validación cruzada, métrica principal) | **73,2 %** ± 6,9 | 71,2 % |
| Con umbral de 0,6: el 60 % se clasifica automáticamente | **94,2 %** | — |

El resto va a revisión humana. Protocolo, errores y limitaciones en [docs/ML_MODEL.md](docs/ML_MODEL.md).

## Extracción de datos

Expresiones regulares para los formatos fijos y NER de spaCy filtrado por reglas para nombres. Evaluado sobre 400 documentos sintéticos:

| Tipo | F1 spaCy sin filtrar | F1 híbrido |
|---|---|---|
| Personas | 62,3 % | **87,8 %** |
| Organizaciones | 6,9 % | **92,7 %** |

Detalle en [docs/ENTITY_EXTRACTION.md](docs/ENTITY_EXTRACTION.md).

## Arquitectura

```text
React + TypeScript (Vite, Tailwind)
        │  REST / JSON + JWT
        ▼
FastAPI ── services ── pipeline (ThreadPool) ── PyMuPDF ─► scikit-learn ─► spaCy + regex
   │                         │
   ▼                         ▼
PostgreSQL (SQLAlchemy 2 + Alembic)     Almacenamiento de archivos
```

- **Backend:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, PyMuPDF, scikit-learn, spaCy, pandas + openpyxl, bcrypt, PyJWT.
- **Frontend:** React 19, TypeScript, Vite, Tailwind CSS 4, React Router, Recharts, lucide-react.
- **Base de datos:** PostgreSQL 17 (SQLite opcional para desarrollo rápido).
- **Infraestructura:** Docker Compose, GitHub Actions (pruebas sobre PostgreSQL y build del frontend).

## Inicio rápido (Docker)

```bash
cp .env.example .env      # y reemplaza las claves
docker compose up -d --build
```

- Aplicación: http://localhost:8080
- API y Swagger: http://localhost:8000/docs

Instalación manual y opciones: [docs/SETUP.md](docs/SETUP.md).

## Pruebas

```bash
cd backend
pip install -r requirements-dev.txt
pytest
```

61 pruebas cubren autenticación, autorización, aislamiento entre usuarios, validación de archivos, extracción de texto y de datos, duplicados, búsqueda, filtros, reprocesamiento, clasificación, correcciones manuales que sobreviven al reprocesamiento, dashboard, reportes, manejo de errores y path traversal. Se ejecutan sobre SQLite en local y sobre PostgreSQL en CI.

## API

Documentación interactiva en `/docs` (Swagger) con el botón **Authorize** habilitado.

| Método | Ruta | Descripción |
|---|---|---|
| POST | `/api/auth/register` · `/api/auth/login` | Registro e inicio de sesión |
| GET | `/api/auth/me` | Usuario actual |
| GET / POST | `/api/documents` | Listar (filtros, orden, paginación) / cargar PDF |
| GET / PATCH / DELETE | `/api/documents/{id}` | Detalle con texto por página / metadatos / eliminar |
| GET | `/api/documents/{id}/download` · `/file` | Descarga / vista inline |
| POST | `/api/documents/{id}/process` | Reprocesar |
| POST | `/api/documents/{id}/classify` | Ejecutar el clasificador de nuevo |
| PATCH | `/api/documents/{id}/classification` | Corregir o confirmar la categoría |
| GET | `/api/classification/metrics` | Métricas de evaluación del modelo |
| GET / POST | `/api/documents/{id}/entities` | Datos extraídos / añadir uno manualmente |
| PATCH / DELETE | `/api/entities/{id}` | Corregir o verificar / descartar |
| GET | `/api/dashboard/stats` · `/categories` · `/timeline` · `/confidence` | Indicadores con filtros de fecha, categoría, estado y usuario |
| GET | `/api/reports/excel` · `/api/reports/csv` | Reportes con los filtros de la lista |
| GET | `/api/categories` · `/api/activity` · `/api/health` | Catálogo, auditoría, estado |

## Seguridad

- Contraseñas con bcrypt; sesiones con JWT firmado y expiración.
- Cada consulta filtra por propietario; un documento ajeno responde 404 (no revela su existencia).
- Archivos guardados con nombres generados por el servidor y ruta verificada dentro del almacenamiento (sin path traversal).
- Validación por firma `%PDF-` y apertura real del archivo, no solo por extensión.
- Consultas parametrizadas con el ORM; comodines de búsqueda escapados.
- Secretos solo por variables de entorno; `.env` excluido del repositorio.

## Roadmap

Ver [docs/DEVELOPMENT_LOG.md](docs/DEVELOPMENT_LOG.md).

## Autor

Alexis — [github.com/alxgr08](https://github.com/alxgr08)
