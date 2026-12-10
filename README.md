# ASSETRACK — Smart Computer Hardware Inventory & Maintenance System

A full-stack asset management system for tracking computer hardware, warranty
records, maintenance schedules, and configurations.

**Stack:** HTML5 · CSS3 · JavaScript (vanilla, no framework) · Python (Flask) · SQL (MySQL schema included, SQLite used for the zero-setup demo)

---

## Features

- **Dashboard** — fleet-wide stats, warranty/maintenance alerts, assets-by-category breakdown
- **Assets** — register, search, filter, edit, and delete hardware; each asset carries manufacturer, model, serial number, purchase info, location, owner, department, and status
- **Warranty tracking** — coverage records per asset, with automatic "Expiring Soon" / "Expired" flags (30-day window)
- **Maintenance** — recurring schedules (with due-date rollover on completion) and a full service history log
- **Configurations** — per-asset hardware component specs (CPU, RAM, storage, OS, etc.)

## Project structure

```
hw-inventory/
├── app.py                 Flask app + REST API (SQLite engine, MySQL-compatible schema)
├── schema_mysql.sql       Production MySQL schema (tables, indexes, views)
├── requirements.txt
├── inventory.db           SQLite database (auto-created & seeded on first run)
└── static/
    ├── index.html
    ├── css/style.css
    └── js/app.js
```

## Running it (SQLite, zero setup)

```bash
pip install -r requirements.txt
python3 app.py
```

Open **http://localhost:5000** — the database is created and seeded with sample
assets, warranties, schedules, and maintenance history automatically on first run.

To reset the demo data, delete `inventory.db` and restart the app.

## Switching to MySQL

The schema in `schema_mysql.sql` is a straight port of the SQLite schema used in
`app.py` (same tables, columns, and relationships — MySQL just uses `ENUM`,
`AUTO_INCREMENT`, and proper `DATE`/`DECIMAL` types instead of SQLite's looser typing).

1. `mysql -u root -p < schema_mysql.sql`
2. `pip install mysql-connector-python`
3. In `app.py`, replace the `get_db()` / `sqlite3` calls with a
   `mysql.connector.connect(host=..., user=..., password=..., database="hw_inventory")`
   connection, and swap `?` placeholders for `%s`. The SQL statements and route
   logic otherwise stay the same, since the queries were written to be
   dialect-portable.

## API reference

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/dashboard/stats` | Summary counts, category breakdown, fleet value |
| GET | `/api/alerts` | Warranty and maintenance alerts (due/expired) |
| GET/POST | `/api/assets` | List (with `q`, `category`, `status` filters) / create |
| GET/PUT/DELETE | `/api/assets/<id>` | Full asset detail (incl. nested warranty, maintenance, config) / update / delete |
| GET/POST | `/api/warranties` | List all / add |
| DELETE | `/api/warranties/<id>` | Remove |
| GET/POST | `/api/maintenance/schedules` | List active / create |
| GET/POST | `/api/maintenance/records` | List (filter by `status`) / log |
| PUT | `/api/maintenance/records/<id>` | Update a record |
| POST/DELETE | `/api/configurations` | Add / remove a component |

## Notes

- Completing a maintenance record tied to a schedule (`status: "Completed"`)
  automatically rolls that schedule's `next_due_date` forward by its
  `frequency_days`.
- Warranty and maintenance "due soon" windows are 30 days and 14 days
  respectively — adjust the `timedelta` values in `app.py` if you want
  different thresholds.
- This is a development-grade app (Flask's built-in server). For production,
  run it behind `gunicorn`/`uwsgi` and add authentication — there is none
  currently.
