# Database Backup Before Tenant Migration

Before applying the tenant migrations, create a database backup and verify that it can be read.

Current production documentation says the project uses SQLite, so the critical file is:

```text
db.sqlite3
```

## Local Backup

From the project directory:

```powershell
Copy-Item -LiteralPath .\db.sqlite3 -Destination ".\db.sqlite3.before-tenant-migration.$(Get-Date -Format yyyyMMdd-HHmmss).bak"
```

Verify the backup exists:

```powershell
Get-ChildItem .\db.sqlite3.before-tenant-migration.*.bak
```

## Server Backup

On the server, stop writes before copying the database if possible.

```bash
cd /home/user/judo-skill
cp db.sqlite3 "db.sqlite3.before-tenant-migration.$(date +%Y%m%d-%H%M%S).bak"
ls -lh db.sqlite3.before-tenant-migration.*.bak
```

Optionally verify the backup with SQLite:

```bash
sqlite3 db.sqlite3.before-tenant-migration.YYYYMMDD-HHMMSS.bak "PRAGMA integrity_check;"
```

Only run migrations after the backup is created and the file size looks correct.

## Migration Commands

```bash
source venv/bin/activate
python manage.py migrate
python manage.py check
python manage.py makemigrations --check --dry-run
```

If the migration must be rolled back, stop the app, restore the copied SQLite file, and restart Gunicorn/Nginx.
