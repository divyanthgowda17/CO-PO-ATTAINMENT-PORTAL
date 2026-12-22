# Deployment

## Production with Docker Compose

1. Copy `.env.example` to `.env` and set:
   - `ENVIRONMENT=production`
   - `POSTGRES_PASSWORD` — strong, unique
   - `SECRET_KEY` — `python -c "import secrets; print(secrets.token_urlsafe(48))"`
   - `VITE_INSTITUTION` / `VITE_DEPARTMENT` for the names on the sign-in page
   - `CORS_ORIGINS` / `HTTP_PORT` for your host name and port
2. `docker compose up --build -d`
3. Create the first administrator: `docker compose exec backend python -m app.create_admin you@college.edu "Your Name"`
   (or load the course workbooks, see the README).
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

## Operational notes

- Upload size limit: `MAX_UPLOAD_MB` (backend) and `client_max_body_size` (frontend/nginx.conf).
- Logs: `docker compose logs -f backend`.
- Health: `GET /api/health`.
