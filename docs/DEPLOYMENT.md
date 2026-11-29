# Deployment

## Production with Docker Compose

1. Copy `.env.example` to `.env` and set:
   - `ENVIRONMENT=production`
   - `POSTGRES_PASSWORD` — strong, unique
   - `SECRET_KEY` — `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   - `SEED_DEMO_DATA=false` (no demo accounts, and the login page hides the demo hint)
   - `CORS_ORIGINS` / `HTTP_PORT` for your host name and port
2. `docker compose up --build -d`
3. Create the first administrator (no default account exists when seeding is off):

   ```bash
   docker compose exec backend python -c "
   from app.core.database import SessionLocal; from app.core.security import hash_password; from app.models import User
   db = SessionLocal(); db.add(User(email='you@institution.edu', full_name='Your Name', role='admin', hashed_password=hash_password('CHANGE-ME-NOW'))); db.commit()"
   ```
4. Sign in, change the password, then create departments, programs, POs, years/semesters, users, courses and offerings.
5. Put the stack behind HTTPS (institutional reverse proxy or a TLS-terminating proxy in front of port `HTTP_PORT`).

## Upgrades

`docker compose up --build -d` — the backend runs `alembic upgrade head` on start. Take a backup first.

## Backups

```bash
docker compose exec db pg_dump -U copo copo | gzip > copo-$(date +%F).sql.gz        # backup
gunzip -c copo-YYYY-MM-DD.sql.gz | docker compose exec -T db psql -U copo copo         # restore into an empty DB
```

Generated reports are stored in the database, so the dump contains everything.

## Removing demo data

Demo data is only loaded into an empty database. To start clean: `docker compose down -v` (destroys the volume), set
`SEED_DEMO_DATA=false`, and start again.

## Operational notes

- Upload size limit: `MAX_UPLOAD_MB` (backend) and `client_max_body_size` (frontend/nginx.conf).
- Logs: `docker compose logs -f backend`.
- Health: `GET /api/health`.
