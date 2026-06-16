# Current Project Audit

Date: 2026-06-16

Branch: `feature/multisport-saas`

Scope: technical audit only. No models, views, forms, templates, user logic, or historical migrations were changed.

## Executive Summary

Judo Skill is a compact Django MVP for one sport and a small number of coaches/students. The current code is usable for the existing flow: coach dashboard, groups, student cards, point events, achievements, and student cabinet.

The project is not yet a SaaS tenant system. The strongest current isolation boundary is `Group.coach`; there is no `Organization`, no tenant middleware/context, no tenant-scoped managers, and no database-level tenant constraints. `Achievement`, `User`, roles, ranks, belts, and many labels are global or hard-coded.

The most important migration risks are:

- existing data is tied to `auth.User`, `Profile`, `Group`, and `Student` without an organization boundary;
- `Achievement` is a global catalog visible to every coach in the award form;
- admin screens expose all domain objects without tenant filtering;
- `Group` deletion cascades `Student` records but does not delete the related `User` records, which can leave orphan student accounts/profiles;
- point totals are denormalized in `Student.total_points` and must stay consistent during future writes and migrations;
- the current automated test suite contains no real tests.

## Repository Structure

Top-level files and directories:

- `accounts/`: login/logout views and URL routes. No custom account models.
- `config/`: Django settings, root URL routing, ASGI/WSGI entry points.
- `dojo/`: domain app with models, admin, decorators, forms, services, views, URLs, templates, and migrations.
- `templates/`: shared `base.html`.
- `static/css/style.css`: the only source static asset found.
- `staticfiles/`: collected static output exists in the repository.
- `db.sqlite3`: local SQLite database is present in the repository.
- `requirements.txt`, `README.md`, `README.en.md`, `manage.py`.

No `Dockerfile`, `docker-compose.yml`, GitHub Actions workflow, or other CI YAML files were found.

## Runtime And Dependencies

From `requirements.txt`:

- `Django==6.0.5`
- `asgiref==3.11.1`
- `gunicorn==26.0.0`
- `packaging==26.2`
- `sqlparse==0.5.5`
- `tzdata==2026.2`

Actual local virtualenv:

- Python: `3.14.3`
- Django: `6.0.5`

README says Python 3.12, so the checked local venv differs from the documented runtime.

Database:

- Django setting: SQLite, `BASE_DIR / "db.sqlite3"`.
- Existing local DB counts at audit time:
  - users: 5
  - profiles: 4
  - coaches: 1
  - students: 2
  - groups: 1
  - point events: 3
  - achievements: 3
  - student achievements: 1

## Settings

`config/settings.py` is a single development-style settings module:

- `DEBUG = True`
- `SECRET_KEY` is committed in source
- `ALLOWED_HOSTS`: `127.0.0.1`, `localhost`, `111.88.242.221`
- installed apps: Django contrib apps, `accounts`, `dojo`
- no environment-variable based settings
- no production/test split
- no `MEDIA_URL` or `MEDIA_ROOT`
- static:
  - `STATIC_URL = "static/"`
  - `STATICFILES_DIRS = [BASE_DIR / "static"]`
  - `STATIC_ROOT = BASE_DIR / "staticfiles"`

Important check detail: Django test client requests with the default host `testserver` return 400 because `testserver` is not in `ALLOWED_HOSTS`. Requests with `HTTP_HOST='localhost'` work.

## Django Applications

### accounts

Files inspected:

- `accounts/views.py`
- `accounts/urls.py`
- `accounts/models.py`
- `accounts/tests.py`
- `accounts/templates/accounts/login.html`

Behavior:

- provides custom `login_view` and `logout_view`;
- authenticates via standard `django.contrib.auth.authenticate`;
- redirects users based on `user.profile.role`;
- redirects superusers to `/admin/`;
- no custom forms;
- no models;
- no real tests.

### dojo

Files inspected:

- `dojo/models.py`
- `dojo/admin.py`
- `dojo/decorators.py`
- `dojo/forms.py`
- `dojo/services.py`
- `dojo/views.py`
- `dojo/urls.py`
- `dojo/tests.py`
- `dojo/templates/dojo/*.html`
- `dojo/migrations/*.py`

This app contains nearly all product logic.

## Models

Current models:

- `Profile`
  - one-to-one with `auth.User`
  - `role`: `coach` or `student`
  - global role; no tenant or organization
- `Group`
  - `name`
  - `coach` FK to `auth.User`, `related_name='judo_groups'`
  - current main isolation anchor
- `Student`
  - one-to-one with `auth.User`
  - FK to `Group`
  - first/last name, age, total points, belt, avatar emoji
  - belt choices are hard-coded in the model
- `PointEvent`
  - FK to `Student`
  - FK to coach `auth.User`
  - points, comment, timestamps
- `Achievement`
  - title, description, icon
  - global catalog, no coach/org/sport scope
- `StudentAchievement`
  - FK to `Student`
  - FK to global `Achievement`
  - `awarded_by` FK to `auth.User`
  - unique by `(student, achievement)`

## Migrations

Existing app migrations:

- `dojo/migrations/0001_initial.py`
  - creates `Achievement`, `Group`, `Profile`, `Student`, `PointEvent`, `StudentAchievement`
- `dojo/migrations/0002_alter_student_options_student_avatar_emoji.py`
  - changes student ordering to `first_name`, `last_name`
  - adds `Student.avatar_emoji`

`accounts` has no migrations.

All current migrations are applied in the local SQLite database.

No historical migrations were changed during this audit.

## Forms

Current forms:

- `GroupForm`
- `PointEventForm`
- `StudentAchievementForm`
- `StudentCreateForm`
- `StudentUpdateForm`
- `StudentPasswordChangeForm`
- `StudentAvatarForm`

Notes:

- `StudentAchievementForm` excludes achievements already awarded to the student, but its base catalog is global `Achievement.objects`.
- `StudentCreateForm.clean_username` checks global `User.username` uniqueness, which is compatible with Django's default user model but not tenant-local usernames.
- business operations such as creating a user/profile/student are still in views, not forms.

## Services

`dojo/services.py` contains:

- `RANKS`
- `get_rank_info(total_points)`
- `recalculate_student_points(student)`
- `get_group_rating(group)`
- `get_group_students_by_name(group)`
- `get_student_place(student)`

The rank ladder is global and hard-coded. Point total recalculation is centralized here and used by views/admin.

## Views And URLs

Main URL groups:

- public: `/`, `/login/`, `/logout/`, `/admin/`
- coach:
  - `/coach/`
  - group CRUD
  - student CRUD
  - student password change
  - point event create/edit/delete
  - achievement assign/delete
- student:
  - `/student/me/`
  - `/student/avatar/`

Direct integer IDs are used throughout URLs:

- `group_id`
- `student_id`
- `event_id`
- `student_achievement_id`

Most coach views correctly filter by the current coach:

- groups: `id=group_id, coach=request.user`
- students: `id=student_id, group__coach=request.user`
- point events: `id=event_id, student__group__coach=request.user`
- student achievements: `id=student_achievement_id, student__group__coach=request.user`

Student views use `user=request.user`, which is correct for the current single-student-account model.

Remaining concerns:

- no shared tenant access helper or service, so future views can easily forget tenant filtering;
- admin has no tenant filtering;
- `Achievement` selection is global;
- `PointEvent.coach` is not database-constrained to the student's group coach;
- `StudentAchievement.awarded_by` is not database-constrained to the student's group coach;
- views are moderately large and still contain object creation/update workflows that should move to services before the SaaS migration.

## Templates

Templates are server-rendered Django templates with a single shared `base.html`.

Important screens:

- `dojo/index.html`
- `accounts/login.html`
- `dojo/coach_dashboard.html`
- `dojo/coach_group_detail.html`
- `dojo/coach_student_detail.html`
- `dojo/point_event_form.html`
- `dojo/student_achievement_form.html`
- `dojo/student_my_profile.html`
- `dojo/student_avatar_form.html`

Hard-coded brand/domain language appears throughout templates:

- title: `Judo Skill`
- role labels: trainer/student
- belt/rank/points language
- dojo namespace in template paths and URLs

## Authorization And Roles

Roles are implemented via `dojo.Profile.role`:

- `coach`
- `student`

Decorators:

- `coach_required`
- `student_required`

Manual role checks with Django test client:

- anonymous request to `/coach/`: 302 to `/login/?next=/coach/`
- student request to `/coach/`: 302 to `/login/?next=/coach/`
- coach request to `/student/me/`: 302 to `/login/?next=/student/me/`
- coach request to `/`: 302 to `/coach/`
- student request to `/`: 302 to `/student/me/`

This role protection works for current pages, but it is not a tenant authorization model.

## Points, Ranks, Belts, Achievements

Points:

- `PointEvent` stores immutable-ish event history but can be edited/deleted.
- `Student.total_points` is denormalized.
- views and admin call `recalculate_student_points`.
- no database trigger or signal protects against missed recalculation.

Ranks:

- rank thresholds are hard-coded in `dojo/services.py`.
- ranks are not stored in the database.
- rank names are global.

Belts:

- belt choices are hard-coded in `Student.BELT_CHOICES`.
- belt model is not normalized.
- belt order/progression is not enforced.

Achievements:

- achievement definitions are global.
- assignment is per student.
- uniqueness is per `(student, achievement)`.
- current coach UI can award any global achievement that the student does not already have.

## Tenant Isolation Findings

Current isolation mechanisms:

- coach views scope groups/students/events through `coach=request.user` or `student__group__coach=request.user`;
- student views scope profile data through `Student.user=request.user`;
- a student sees only the rating for `student.group`.

Potential leaks or future SaaS blockers:

- `Achievement` is global and unscoped.
- Django admin exposes all records globally.
- `auth.User` is global; no organization membership model exists.
- `Profile.role` is global per user; a user cannot be coach in one organization and student/coach in another.
- `Group.coach` directly encodes ownership as a user, not an organization/team.
- `User.username` uniqueness is global.
- URL IDs are sequential integer IDs. View filters mitigate current cross-coach access, but SaaS should avoid relying on scattered filters.
- `PointEvent.coach` and `StudentAchievement.awarded_by` can theoretically reference a user outside the student's group/tenant if created through admin or future unsafe code.

## Judo Coupling

Hard-coded judo/project coupling found in:

- project name: `Judo Skill`
- app namespace: `dojo`
- `Group.coach.related_name='judo_groups'`
- templates and README copy
- domain URL in README: `judoskill.dpdns.org`
- belt choices on `Student`
- point examples in forms/README around judo technique, sparring, belt tests
- rank names/thresholds are global
- achievement examples/icons are global and sport-flavored

The app can become multisport, but it needs domain extraction before renaming or generalizing the UI.

## Tests

Files:

- `accounts/tests.py`
- `dojo/tests.py`

Both are placeholders.

Command result:

```text
python manage.py test
Found 0 test(s).
System check identified no issues (0 silenced).
Ran 0 tests in 0.000s
NO TESTS RAN
```

No functionality is currently verified by automated tests.

## Django Check And Migration Check

`python manage.py check`:

```text
System check identified no issues (0 silenced).
```

`python manage.py makemigrations --check --dry-run`:

```text
No changes detected
```

## Local Manual Checks

Local server check:

- started `python manage.py runserver 127.0.0.1:8000 --noreload`
- `GET /`: 200, contains `Judo Skill`
- `GET /login/`: 200, contains login form username field

Authenticated checks:

- real passwords are not available from the database, so password login was not verified.
- closed pages were checked with Django test client and `force_login`.
- checked with `HTTP_HOST='localhost'` because default `testserver` is rejected by `ALLOWED_HOSTS`.

Coach flow results:

- `/coach/`: 200
- `/coach/groups/<group_id>/`: 200
- `/coach/students/<student_id>/`: 200
- `/coach/students/<student_id>/points/add/`: 200
- `/coach/students/<student_id>/achievements/add/`: 200
- point creation POST returned 302 and updated totals inside a rollback transaction.
- after rollback, `PointEvent` count returned from 4 to 3 and student points returned from 7 to 0.

Student flow results:

- `/student/me/`: 200
- `/student/avatar/`: 200

## Docker, CI, Deploy

Docker:

- no Dockerfile or Compose files found.

CI:

- no CI workflow files found.

Deploy:

- README describes production as Yandex Cloud VM with Nginx, Gunicorn, Django, SQLite.
- `gunicorn` is present in requirements.
- no deploy scripts or service files are committed.

## Static And Media

Static:

- source static file: `static/css/style.css`
- collected static directory exists: `staticfiles/`
- templates load CSS through `{% static 'css/style.css' %}`

Media:

- no `MEDIA_URL`
- no `MEDIA_ROOT`
- no upload fields
- avatars are emoji stored on `Student.avatar_emoji`

## Risks For Future Migration

High:

- missing test coverage before tenant/schema changes;
- global `Achievement`;
- no tenant model or tenant-scoped query API;
- admin global access;
- `Group` delete can orphan student `User`/`Profile` rows;
- single global `Profile.role`;
- committed dev settings for production-like deployment.

Medium:

- direct integer IDs in URLs;
- point totals are denormalized;
- business logic for create/update flows remains in views;
- no environment-based settings split;
- SQLite limits future SaaS concurrency and operational safety.

Low:

- static-only frontend is simple to migrate;
- current coach-side view filters are mostly consistent;
- services already exist for rank/rating/point recalculation and can be expanded.
