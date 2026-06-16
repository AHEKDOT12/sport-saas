# Multisport Architecture

The project keeps one set of core business models:

- `Group`
- `Student`
- `PointEvent`
- `Achievement`

Sports are configured through:

- `organizations.Sport`: global sport catalog.
- `organizations.OrganizationSport`: sport enabled for a specific organization.
- `dojo.Group.organization_sport`: group sport direction.
- `dojo.Student.sport_data`: generic JSON data for sport-specific athlete fields.

This avoids creating separate group or athlete models for each sport.

## Current Sport Data

Sport-specific fields are defined in `dojo/sport_services.py`.

Supported initial sports:

- `judo`: belt.
- `swimming`: style, distance, time.
- `gymnastics`: element, difficulty, score.
- `football`: position, goals, assists, minutes.

For judo, the existing `Student.belt` field remains the canonical legacy field and is mirrored into `Student.sport_data`.

For other sports, the sport-specific values are stored only in `Student.sport_data`.

## Adding A New Sport

Add a new `Sport` row and enable it for an organization through `OrganizationSport`.

Then extend `dojo/sport_services.py` with:

- field definitions for the form;
- JSON serialization in `build_student_sport_data`;
- display rows in `get_student_sport_summary`.

No new `Group` or `Student` model is required.
