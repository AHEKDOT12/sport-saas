# Local Demo Database

The repository includes `demo.sqlite3` for quick local review.

Run with the bundled demo database:

```powershell
$env:SQLITE_DATABASE_PATH="demo.sqlite3"
python manage.py runserver
```

Open:

- http://127.0.0.1:8000/
- http://127.0.0.1:8000/org/demo-olimp/
- http://127.0.0.1:8000/org/demo-start/

Demo password for generated users:

```text
demo-password-123
```

Useful logins:

```text
demo_demo-olimp_owner
demo_demo-start_owner
demo_demo-olimp_coach_1
demo_demo-start_coach_1
demo_demo-olimp_athlete_1
```

The demo database contains two isolated organizations, sports, branches,
groups, coaches, athletes, training sessions, attendance, points,
achievements and activity alerts.
