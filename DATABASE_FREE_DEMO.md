# FixIt database-free hackathon demo

Set `DEMO_MODE=true` to use a process-local in-memory SQLite database. No
`DATABASE_URL` or PostgreSQL service is required. Startup creates tables and seeds
five fictional laptop records. Data, uploads, and reports reset on process restart.

## Render

Use Docker, set Root Directory to `backend`, Dockerfile Path to `Dockerfile`,
and run a single Uvicorn worker.

```env
DEMO_MODE=true
ENVIRONMENT=production
CORS_ORIGINS=https://YOUR-FRONTEND.vercel.app
ALLOWED_HOSTS=YOUR-BACKEND.onrender.com
STORAGE_DIR=/tmp/fixit-storage
VISION_PROVIDER=none
```

Do not set `DATABASE_URL` in demo mode.

## Vercel

```env
VITE_API_URL=https://YOUR-BACKEND.onrender.com/api
VITE_DEMO_MODE=true
```
