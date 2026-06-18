# SportSkill Architecture

SportSkill is a Django monolith with tenant-aware SaaS boundaries.

Core apps:

- `organizations`: tenants, memberships, roles, subscription plans, invitations, sports, branches, audit logging.
- `dojo`: groups, athletes, attendance, point events, achievements, ranking and sport-specific data.
- `activity_detection`: explainable activity-decline rules, alerts, dataset export, demo data and background jobs.
- `api`: minimal DRF API under `/api/v1/`.
- `ml`: dataset preparation, Isolation Forest training, prediction, evaluation and model registry.

Runtime components:

- Django web process.
- PostgreSQL for Docker/deploy.
- SQLite remains the default when `DATABASE_URL` is not set.
- Redis as Celery broker/result backend.
- Celery worker for asynchronous jobs.
- Celery beat for daily schedules.

Background jobs are thin wrappers over service-layer functions. The same operations are also available as management commands, so development and recovery tasks can run without Redis.

Key commands:

```powershell
python manage.py migrate
python manage.py generate_demo_data
python manage.py generate_activity_alerts
python manage.py calculate_activity_features
python manage.py close_stale_activity_alerts
python manage.py aggregate_activity_analytics
python manage.py train_activity_model
```
