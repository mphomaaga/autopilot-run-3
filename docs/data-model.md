# Data model

SQLite, through SQLAlchemy 2.0 models in `backend/app/models/` and one Alembic migration. "Rule" means a business rule in section 5 of `docs/spec.md`.

## Conventions

- Every `id` is an integer primary key.
- Every column is NOT NULL unless it says "nullable".
- **Date-times** use a custom column type, `UTCDateTime`. It refuses a value without a time zone, converts to UTC before saving, and always returns a UTC value with its time zone set. (SQLite drops time zones, so plain `DateTime` would break comparisons.) Rule: store all times in UTC.
- **Amounts in mg** are `Float` and never rounded. Rule: the 50 mg and 400 mg checks use the unrounded value.
- **Foreign keys** only work in SQLite when `PRAGMA foreign_keys=ON` is run on every connection. `app/db.py` does that.
- Check constraints and indexes have explicit names, so the migration and the models match.

## Tables

### users

| Column | Type | Constraints | Enforces |
|---|---|---|---|
| id | Integer | PK | |
| username | String(30) | check: length 3 to 30 | Account rules. Kept as typed, for display |
| username_key | String(30) | unique | `username` in lower case. Makes usernames unique and not case-sensitive. Look users up by this |
| password_hash | String(255) | | Password stored hashed (argon2id). Never the password itself |
| bedtime | String(5) | default and server default `23:00` | Default bedtime 23:00, set per user. `HH:MM`, a clock time in Africa/Johannesburg, so it's the one time not stored in UTC |

### sessions

| Column | Type | Constraints | Enforces |
|---|---|---|---|
| id | Integer | PK | |
| user_id | Integer | FK users.id, on delete cascade, index | |
| token_hash | String(64) | unique | SHA-256 hex of the cookie's token. The token itself is never stored |
| expires_at | UTCDateTime | index | A sign-in lasts 30 days. Set once at sign-in, never extended. The session is valid while now is before it |

Signing out deletes the row.

### drinks

Catalogue drinks and custom drinks share this table.

| Column | Type | Constraints | Enforces |
|---|---|---|---|
| id | Integer | PK | |
| owner_id | Integer | nullable, FK users.id, on delete cascade, index | Null for a catalogue drink, a user for a custom drink. A custom drink is saved to that user only |
| name | String(60) | check: length 1 to 60 | Custom drink name 1 to 60 characters |
| caffeine_mg_per_100ml | Float | check: above 0 | Caffeine is stored as mg per 100 ml, for custom drinks too |
| preset_sizes_ml | JSON | | List of whole numbers from 1 to 2000, at least one, default size first. A custom drink has one: its serving size |

Unique index `uq_drinks_catalogue_name` on `name` where `owner_id IS NULL`, so seeding twice can't make duplicates. Custom drinks can share a name.

### log_entries

| Column | Type | Constraints | Enforces |
|---|---|---|---|
| id | Integer | PK | |
| user_id | Integer | FK users.id, on delete cascade | |
| drink_id | Integer | FK drinks.id, on delete restrict, index | |
| size_ml | Integer | check: 1 to 2000 | Sizes are whole numbers from 1 to 2000 ml |
| consumed_at | UTCDateTime | index `ix_log_entries_consumed_at` | When the drink was had. Every day, estimate and 90-day rule uses this |
| caffeine_mg | Float | check: above 0 | `drink.caffeine_mg_per_100ml * size_ml / 100`, saved when the entry is logged or edited. A later change to the catalogue doesn't change old entries |
| stars | Integer | nullable, check: null or 1 to 5 | The rating. Null means not rated |

Index `ix_log_entries_user_consumed` on (`user_id`, `consumed_at`).

**Why ratings aren't their own table:** the spec says an entry has at most one rating, which stays when the entry is edited and goes when the entry is deleted. A nullable column does all three with no extra code.

### friendships

| Column | Type | Constraints | Enforces |
|---|---|---|---|
| id | Integer | PK | |
| requester_id | Integer | FK users.id, on delete cascade, index | Who sent the request |
| receiver_id | Integer | FK users.id, on delete cascade, index | Who must accept it |
| status | String(8) | default `pending`, check: `pending` or `accepted` | Requests must be accepted before anyone sees anything |

- Check `ck_friendships_not_self`: `requester_id <> receiver_id`.
- Unique index `uq_friendships_pair` on the expressions `min(requester_id, receiver_id)`, `max(requester_id, receiver_id)`. Two people have at most one record between them, whoever asked first. In the model: `Index("uq_friendships_pair", text("min(requester_id, receiver_id)"), text("max(requester_id, receiver_id)"), unique=True)`.

Declining, cancelling and removing all delete the row.

## Rules the database can't enforce

The backend enforces these:

| Rule | Where |
|---|---|
| Log only for today, at now or earlier; edit, delete and rate only today's and yesterday's entries; an edit keeps the entry's day | `services/entries.py` |
| A user can log only catalogue drinks and their own custom drinks | `services/entries.py` |
| Username characters, password length, whole-number inputs | request schemas |
| Log history is deleted after 90 days | `services/retention.py`: deletes entries with `consumed_at` before now minus 90 days. Ratings go with them |

## Seed data: the catalogue

`python -m app.seed` adds these 20 drinks. It can be run again safely: it finds catalogue drinks by name, adds missing ones, and updates the caffeine and sizes of existing ones. It never touches custom drinks or log entries, and creates no user accounts.

**These caffeine figures aren't verified.** They're commonly published figures written down from general knowledge during the design, not looked up. The spec says a human checks them against labels before launch.

| Name | mg per 100 ml | Preset sizes in ml (default first) | Basis to check |
|---|---|---|---|
| Red Bull | 32 | 250, 355, 473 | can label |
| Monster Energy | 32 | 500 | can label |
| Monster Ultra | 30 | 500 | can label |
| Score Energy | 32 | 500 | can label |
| Dragon Energy | 32 | 500 | can label |
| Play Energy | 32 | 500 | can label |
| Switch Energy | 32 | 500 | can label |
| Coke | 9.6 | 300, 440, 500 | manufacturer's figure |
| Coke Zero | 9.6 | 300, 440, 500 | manufacturer's figure |
| Pepsi | 10.7 | 330, 440, 500 | manufacturer's figure |
| Filter coffee | 40 | 250, 350 | published average |
| Instant coffee | 26 | 250, 350 | published average |
| Espresso | 212 | 30, 60 | published average, 30 ml a shot |
| Americano | 25 | 250, 350 | one espresso shot in 250 ml |
| Cappuccino | 25 | 250, 350 | one espresso shot in 250 ml |
| Latte | 18 | 350, 250 | one espresso shot in 350 ml |
| Flat white | 64 | 200 | two espresso shots in 200 ml |
| Cold brew coffee | 43 | 350, 250 | published average |
| Black tea | 20 | 250, 350 | published average |
| Green tea | 12 | 250, 350 | published average |
