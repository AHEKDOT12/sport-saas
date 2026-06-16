# SaaS Migration Plan

Date: 2026-06-16

Scope: planning only. This document does not implement `Organization`, `Sport`, or any other new model.

## Goals

Transform the current single-sport, coach-owned MVP into a multisport SaaS while preserving existing data and current user workflows.

The migration should:

- keep historical migrations unchanged;
- add new migrations only;
- preserve existing SQLite data during development and production data during deploy;
- introduce tenant isolation before broad feature changes;
- move complex business logic out of views;
- keep current judo behavior working as the initial/default sport.

## Current Starting Point

Important current facts:

- main domain app is `dojo`;
- user model is standard `auth.User`;
- role is stored in `dojo.Profile`;
- coach ownership is represented by `Group.coach`;
- students belong to `Group`;
- points belong to `Student`;
- achievements are global;
- belts and ranks are hard-coded;
- there are no real tests;
- database is SQLite;
- all existing `dojo` migrations are applied.

## Non-Goals For The First Implementation Step

Do not start by renaming the app or rewriting the project.

Do not change historical migrations.

Do not remove existing judo features.

Do not introduce every future SaaS feature at once.

Do not make `Organization`/`Sport` non-null in the same migration that creates them.

## Recommended Order

### Phase 0: Safety Net Before Schema Changes

Add automated tests around existing behavior before touching models.

Minimum test coverage:

- login redirects by role;
- coach cannot access another coach's group/student/event;
- student cannot access coach pages;
- student sees only own cabinet and own group rating;
- group list scoped by coach;
- student create creates `User`, `Profile`, `Student`;
- point create/edit/delete recalculates `Student.total_points`;
- achievement award/delete works;
- `Group` deletion behavior is explicitly tested, including current orphan-user behavior.

This phase should not change models. It may expose existing bugs that should be fixed in small separate commits before tenant work.

### Phase 1: Move Write Workflows Into Services

Before adding tenant fields, move risky business operations out of views:

- create group;
- create student user/profile/student;
- update student and sync `auth.User` names;
- delete student and related user;
- create/edit/delete point events with recalculation;
- award/delete achievements.

Keep the public behavior the same. This reduces the number of places that must be tenant-hardened later.

Suggested service module split:

- `dojo/services/ranks.py`
- `dojo/services/points.py`
- `dojo/services/groups.py`
- `dojo/services/students.py`
- `dojo/services/achievements.py`

If a package split is too large for the moment, keep `dojo/services.py` but add focused functions first.

### Phase 2: Introduce Tenant Read Helpers

Add query/access helpers before schema migration:

- `get_coach_group_or_404(user, group_id)`
- `get_coach_student_or_404(user, student_id)`
- `get_coach_point_event_or_404(user, event_id)`
- `get_coach_student_achievement_or_404(user, student_achievement_id)`

Initially these helpers can keep using `group__coach=request.user`. After tenant fields are added, only these helpers need to change.

### Phase 3: First Tenant Schema Migration, Nullable Only

Create new migration, for example `dojo/0003_add_organization_nullable_fields.py`.

Recommended schema additions:

- create `Organization`
  - name
  - owner or created_by FK to `auth.User`
  - timestamps
- add nullable `organization` FK to `Group`
- add nullable `organization` FK to `Profile` or introduce a separate membership model, depending on final auth design
- add nullable `organization` FK to `Achievement`

Do not make these fields non-null yet.

Reason: existing rows need a data migration and the app must remain deployable between schema and data backfill.

### Phase 4: Backfill Existing Data

Create data migration, for example `dojo/0004_backfill_default_organization.py`.

Backfill strategy for current data:

- for each existing coach profile, create one organization;
- assign that coach profile to its organization;
- assign each `Group` to the organization of `Group.coach`;
- assign each student profile to the organization of `Student.group.coach`;
- duplicate or assign current global achievements into the existing organization.

For the current local DB this means:

- one existing coach organization;
- one existing group assigned to that organization;
- two existing students assigned through their group;
- three existing achievements moved/copied into that organization's scope.

Important: decide before this migration whether achievements should be copied per organization or remain a global template catalog plus organization-specific assigned copy. For SaaS isolation, direct global `Achievement` use in forms should stop.

### Phase 5: Update Runtime Tenant Scoping

After nullable fields are backfilled, update code to use organization-aware access:

- coach dashboard lists groups for the coach's active organization;
- group/student/event access checks include organization;
- `StudentAchievementForm` lists only achievements available to the active organization and sport;
- admin querysets are tenant-aware for non-superusers;
- services require organization or tenant context for writes;
- tests assert cross-organization isolation.

Only after this phase should tenant fields become required.

### Phase 6: Enforce Tenant Constraints

Create migration, for example `dojo/0005_enforce_organization_constraints.py`.

Potential changes:

- make `Group.organization` non-null;
- make organization membership/profile link non-null;
- make organization-scoped achievements non-null;
- add indexes on tenant fields;
- add uniqueness constraints such as:
  - group name unique within organization if desired;
  - achievement title unique within organization/sport if desired;
  - membership unique by user and organization.

Do this only after tests prove all code paths set tenant fields.

### Phase 7: Introduce Sport Model

Create migration, for example `dojo/0006_add_sport.py`.

Recommended minimal approach:

- create `Sport`
  - name
  - slug
  - active flag
- seed existing sport as `judo`;
- add nullable `sport` FK to organization-level domain records that are sport-specific:
  - `Group`
  - `Achievement`
  - future belt/rank configs

Then create a data migration, for example `dojo/0007_backfill_judo_sport.py`:

- create or get sport `judo`;
- assign all existing groups and achievements to `judo`.

Only after runtime code uses `sport`, create a follow-up migration to make required fields non-null.

### Phase 8: Extract Belts And Ranks

Current belts and ranks are hard-coded. For multisport, they should become configurable per sport or per organization+sport.

Recommended order:

1. Add nullable belt/rank config models.
2. Seed judo belt/rank configs from existing constants.
3. Add nullable FK from `Student` to belt config while preserving the old `belt` string.
4. Backfill students from current `Student.belt`.
5. Update UI/services to use config records.
6. Keep old `belt` field temporarily for rollback/read compatibility.
7. Remove or deprecate old field in a later migration only after deploy confidence.

Do not remove `Student.belt` in the same release that introduces the new belt model.

### Phase 9: Generalize Judo-Coupled Names

After tenant and sport data are safe:

- change UI copy from `Judo Skill` to a product name or organization/sport-aware title;
- replace `dojo` wording in user-facing text;
- consider app/package rename only if worth the migration cost;
- avoid renaming database tables until necessary.

The `related_name='judo_groups'` can stay internally for a while. It is not user-facing, and changing it does not require a DB migration, but it does require code updates.

### Phase 10: Production Readiness

Before real SaaS production:

- move secrets and debug flags to environment variables;
- split settings by environment;
- add PostgreSQL support and migration rehearsal;
- add backup/restore procedure for production data;
- add CI with tests, `manage.py check`, and `makemigrations --check --dry-run`;
- remove committed database/staticfiles if they should not be versioned;
- add deployment scripts or documented infrastructure.

## Suggested Migration Sequence

Actual migration names may differ, but the order should stay conservative:

1. `0003_add_organization_nullable_fields`
   - create organization structure and nullable links.
2. `0004_backfill_default_organization`
   - create organizations from current coaches and assign existing data.
3. `0005_enforce_organization_constraints`
   - add indexes/constraints and make safe fields non-null after code is tenant-aware.
4. `0006_add_sport`
   - create sport catalog and nullable sport links.
5. `0007_backfill_judo_sport`
   - seed `judo` and assign existing rows.
6. `0008_enforce_sport_constraints`
   - make sport fields required where appropriate.
7. `0009_add_belt_rank_configs_nullable`
   - introduce configurable belts/ranks without removing old fields.
8. `0010_backfill_judo_belt_rank_configs`
   - map current judo constants to config rows and existing students.
9. later cleanup migration
   - remove/deprecate old hard-coded fields only after one or more safe deploy cycles.

## Data Preservation Notes

Existing production data must be backed up before every schema/data migration.

Backfill migrations should be idempotent where possible:

- use stable slugs for default organization/sport records;
- avoid assuming only one coach in production;
- avoid deleting global achievements until copied/linked data has been verified;
- preserve current `Student.total_points` and verify it against `PointEvent` sums.

Before enforcing constraints, run an audit query for:

- students without users;
- users with student profile but no `Student`;
- groups without coach;
- point events whose `coach` does not match `student.group.coach`;
- student achievements awarded by a user outside the student's tenant;
- duplicate achievement titles after tenant copy;
- orphan student users left by group deletion.

## Test Gates For Each Phase

Every phase should pass:

- `python manage.py test`
- `python manage.py check`
- `python manage.py makemigrations --check --dry-run`

Additional gates after tenant fields:

- cross-tenant access tests;
- admin queryset tests;
- data migration test on a copy of real SQLite data;
- point total consistency check before and after migration.

## Open Decisions Before Implementation

- Should one user belong to multiple organizations?
- Can a user have different roles per organization?
- Are usernames global or tenant-local?
- Are achievements global templates, organization-specific records, or both?
- Are belts/ranks sport-level defaults or organization-customizable?
- Should a group belong to one sport only?
- Should a coach be able to manage multiple sports in one organization?
- Should current `dojo` app/table names be kept long-term for migration stability?
