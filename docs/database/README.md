# Database

PostgreSQL 17 with 18 tables. The models are in [backend/app/models](../../backend/app/models).

```mermaid
erDiagram
    users ||--o{ devices : owns
    devices ||--o{ device_specifications : has
    devices ||--o{ device_usage_history : has
    devices ||--o{ device_images : has
    device_images ||--o{ image_analyses : "analysed in"
    devices ||--o{ problems : has
    problems ||--|| diagnostic_sessions : "checked in"
    diagnostic_sessions ||--o{ diagnostic_questions : asks
    diagnostic_questions ||--o| user_answers : "answered by"
    diagnostic_sessions ||--o{ possible_faults : weighs
    possible_faults ||--o{ diagnostic_evidence : "rests on"
    diagnostic_rules ||--o{ diagnostic_evidence : "comes from"
    devices ||--o{ safety_alerts : has
    diagnostic_sessions ||--o{ repair_assessments : has
    repair_estimates |o--o{ repair_assessments : "used in"
    replacement_estimates |o--o{ repair_assessments : "used in"
    diagnostic_sessions ||--o{ repair_reports : has
```

| Table | Holds |
| --- | --- |
| `users` | the local profile: name and currency |
| `devices` | brand, model, age, condition, warranty, use, weight |
| `device_specifications` | one row per field, so each category can define its own |
| `device_usage_history` | what really happened: repaired, in use, replaced, recycled |
| `device_images` | view, size and storage key of each photo |
| `image_analyses` | status, model, findings with the user's review, limits. The newest one counts. |
| `problems` | the description, the recognised problem, symptoms and early answers |
| `diagnostic_sessions` | one check: in progress, completed or stopped for safety |
| `diagnostic_questions` | each question exactly as it was shown |
| `user_answers` | the answer, and whether it came from the user, the description or the device's data |
| `possible_faults` | each cause with status, uncertainties and next steps |
| `diagnostic_evidence` | direction, strength and sentence, with links to its question or photo and to its rule |
| `diagnostic_rules` | every version of every rule |
| `safety_alerts` | danger, severity, instructions, and how the alert was closed |
| `repair_estimates`, `replacement_estimates` | amount, currency and source |
| `repair_assessments` | the inputs and the full result of a cost comparison |
| `repair_reports` | a frozen copy of the report, and the storage key of its PDF |

## Good to know

- **Rules are versioned.** The YAML files are the source. At start-up the API adds a new row for each changed rule and marks the old one as inactive. Old evidence keeps pointing at the version it came from.
- **Deleting is complete.** Removing a device removes everything that belongs to it. The API then deletes the photos and PDFs from storage.
- **Impact comes from facts.** Confirmed figures are counted only from `device_usage_history`, never from recommendations.
- **Allowed values are checked twice,** by the API and by the database.
- **Reports are copies.** Later answers or prices do not change them.
- **JSON columns** hold lists that are always read as a whole, such as findings, options and report contents.
- **Times are in UTC.**

## Migrations

The tables are created and changed with Alembic. In `backend`:

```sh
alembic upgrade head
```

With Docker this happens at every start. After changing a model:

```sh
alembic revision --autogenerate -m "what changed"
alembic upgrade head
```

Read the generated file before you run it. `alembic check` reports whether models and migrations match, and [a test](../../backend/tests/test_migrations.py) does the same.
