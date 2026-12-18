# LexFlow AI — Frontend

React 19 + TypeScript + Vite + Tailwind CSS 4.

```bash
npm install
npm run dev     # http://localhost:5173 (proxy /api -> http://localhost:8000)
npm run build
npm run lint
```

Variables de compilación:

| Variable | Uso |
|---|---|
| `VITE_API_URL` | URL del backend cuando no se sirve en el mismo origen (p. ej. GitHub Pages). Vacía en desarrollo y Docker. |
| `VITE_BASE_PATH` | Ruta base del sitio (p. ej. `/lexflow-ai/` en GitHub Pages). Por defecto `/`. |
