# Instalación y configuración

## Opción A — Docker Compose (recomendada)

Requisitos: Docker Desktop.

```bash
cp .env.example .env
# Edita .env: POSTGRES_PASSWORD, SECRET_KEY, ADMIN_EMAIL, ADMIN_PASSWORD
docker compose up -d --build
```

| Servicio | URL |
|---|---|
| Frontend (nginx) | http://localhost:8080 |
| Backend / Swagger | http://localhost:8000/docs |
| PostgreSQL | `localhost:5433` |

El backend aplica las migraciones (`alembic upgrade head`) al arrancar, crea las categorías y, si definiste `ADMIN_EMAIL` y `ADMIN_PASSWORD`, el usuario administrador.

Detener: `docker compose down` (los volúmenes `pgdata` y `storage` conservan los datos; `docker compose down -v` los borra).

## Opción B — Instalación manual

Requisitos: Python 3.12, Node.js 22 y, opcionalmente, PostgreSQL.

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

Sin `DATABASE_URL`, el backend usa SQLite en `backend/lexflow.db`. Para PostgreSQL:

```
DATABASE_URL=postgresql+psycopg://usuario:clave@localhost:5432/lexflow
```

### Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, con proxy de /api a :8000
```

## Variables de entorno

Todas están documentadas en [`.env.example`](../.env.example). Las más importantes:

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | Conexión SQLAlchemy |
| `SECRET_KEY` | Firma de los JWT. Obligatoria (32+ caracteres) con `ENVIRONMENT=production` |
| `CORS_ORIGINS` | Orígenes permitidos, separados por comas |
| `ADMIN_EMAIL` / `ADMIN_PASSWORD` | Administrador inicial |
| `MAX_UPLOAD_MB` / `MAX_FILES_PER_UPLOAD` / `MAX_PDF_PAGES` | Límites de carga |
| `PROCESSING_WORKERS` / `MAX_PROCESSING_ATTEMPTS` | Pipeline en segundo plano |

## Pruebas

```bash
cd backend
pytest                                   # SQLite temporal
TEST_DATABASE_URL=postgresql+psycopg://... pytest   # contra PostgreSQL
```
