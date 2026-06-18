# Deployment

Local SQLite run:

```powershell
python -m venv venv
venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

To run destructive local checks on a temporary SQLite database:

```powershell
$env:SQLITE_DATABASE_PATH="tmp/smoke.sqlite3"
python manage.py migrate --noinput
python manage.py generate_demo_data
```

Docker demo run:

```powershell
copy .env.example .env
docker compose up --build
```

Docker services:

- `web`: Django + Gunicorn.
- `db`: PostgreSQL.
- `redis`: Redis broker/backend.
- `celery-worker`: asynchronous task worker.
- `celery-beat`: periodic scheduler.

Required production environment:

- `DJANGO_SECRET_KEY`
- `DJANGO_DEBUG=false`
- `DJANGO_ALLOWED_HOSTS`
- `DATABASE_URL`
- `CELERY_BROKER_URL`
- `CELERY_RESULT_BACKEND`

Pre-deploy checklist:

```powershell
python manage.py check --deploy
python manage.py makemigrations --check --dry-run
python manage.py migrate
python manage.py test
```

Before migrating an existing Judo Skill database, create a database backup and verify it can be restored. The repository keeps the detailed backup checklist in `docs/database-backup-before-tenant-migration.md`.
