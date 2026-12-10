"""
Sistema Inteligente de Inventario y Mantenimiento de Equipos de Cómputo
-----------------------------------------------------------------------
Backend API REST en Flask con SQLite.
"""

from flask import Flask, jsonify, request, g, send_from_directory, Response
from datetime import datetime, date, timedelta
import sqlite3
import csv
import io
import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "inventory.db")

app = Flask(__name__, static_folder="static", static_url_path="")

# ------------------------------------------------------------------
# Helpers de Base de Datos
# ------------------------------------------------------------------

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SCHEMA = """
CREATE TABLE IF NOT EXISTS assets (
    asset_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_tag       TEXT NOT NULL UNIQUE,
    category        TEXT NOT NULL CHECK(category IN
                        ('Desktop','Laptop','Server','Monitor','Printer',
                         'Networking','Peripheral','Storage','Other')),
    name            TEXT NOT NULL,
    manufacturer    TEXT,
    model           TEXT,
    serial_number   TEXT UNIQUE,
    purchase_date   TEXT,
    purchase_cost   REAL,
    vendor          TEXT,
    location        TEXT,
    assigned_to     TEXT,
    department      TEXT,
    status          TEXT NOT NULL DEFAULT 'Active' CHECK(status IN
                        ('Active','In Repair','In Storage','Retired','Disposed')),
    notes           TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    updated_at      TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS warranties (
    warranty_id     INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id        INTEGER NOT NULL,
    provider        TEXT NOT NULL,
    warranty_type   TEXT NOT NULL DEFAULT 'Manufacturer' CHECK(warranty_type IN
                        ('Manufacturer','Extended','Third-Party','Service Contract')),
    start_date      TEXT NOT NULL,
    end_date        TEXT NOT NULL,
    coverage_details TEXT,
    cost            REAL,
    contact_info    TEXT,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS maintenance_schedules (
    schedule_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id          INTEGER NOT NULL,
    maintenance_type  TEXT NOT NULL,
    frequency_days    INTEGER NOT NULL,
    last_performed    TEXT,
    next_due_date     TEXT NOT NULL,
    assigned_technician TEXT,
    active            INTEGER NOT NULL DEFAULT 1,
    created_at        TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS maintenance_records (
    record_id        INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id         INTEGER NOT NULL,
    schedule_id      INTEGER,
    maintenance_type TEXT NOT NULL,
    status           TEXT NOT NULL DEFAULT 'Scheduled' CHECK(status IN
                        ('Scheduled','In Progress','Completed','Overdue','Cancelled')),
    scheduled_date   TEXT,
    completed_date   TEXT,
    technician       TEXT,
    cost             REAL,
    description      TEXT,
    created_at       TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE,
    FOREIGN KEY (schedule_id) REFERENCES maintenance_schedules(schedule_id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS configurations (
    config_id       INTEGER PRIMARY KEY AUTOINCREMENT,
    asset_id        INTEGER NOT NULL,
    component_type  TEXT NOT NULL,
    component_name  TEXT NOT NULL,
    specification   TEXT,
    quantity        INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (asset_id) REFERENCES assets(asset_id) ON DELETE CASCADE
);
"""


def init_db():
    fresh = not os.path.exists(DB_PATH)
    conn = sqlite3.connect(DB_PATH)
    conn.executescript(SCHEMA)
    conn.commit()
    if fresh:
        seed(conn)
    conn.close()


def seed(conn):
    cur = conn.cursor()
    today = date.today()

    assets = [
        ("TM001", "Laptop", "Lenovo IdeaPad 3 14ALC6", "Lenovo", "IdeaPad 3", "8CC3230YKQ",
         "2024-02-10", 2800000.00, "Luoka", "Archivo", "Nancy Palacio", "Archivo",
         "Active", "Equipo asignado al área de archivo."),
        ("TM002", "Desktop", "Lenovo Todo en Uno", "Lenovo", "10UL001JLS", "N7NXCV04K729278",
         "2023-06-15", 2400000.00, "Planeta IP", "Gerencia", "Paola Sánchez", "Gerencia",
         "Active", "Garantía vigente de 1 año."),
        ("TM003", "Desktop", "HP All-in-One 205 G4", "HP", "F0FX009CLD", "MP2AFE6B",
         "2023-08-01", 2200000.00, "Luoka", "Ventanilla 1", "Atención al Usuario", "Ventanilla",
         "Active", None),
    ]

    cur.executemany(
        """INSERT INTO assets
           (asset_tag, category, name, manufacturer, model, serial_number, purchase_date,
            purchase_cost, vendor, location, assigned_to, department, status, notes)
           VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
        assets,
    )

    asset_ids = {row[0]: i + 1 for i, row in enumerate(assets)}

    def d(days_offset):
        return (today + timedelta(days=days_offset)).isoformat()

    warranties = [
        (asset_ids["TM001"], "Garantía Lenovo", "Manufacturer", "2024-02-10", "2027-02-10",
         "Soporte en sitio siguiente día hábil", 0.00, "soporte@lenovo.com"),
        (asset_ids["TM002"], "Planeta IP", "Extended", "2023-06-15", d(20),
         "Cobertura en partes y mano de obra", 150000.00, "soporte@planetaip.com"),
    ]
    cur.executemany(
        """INSERT INTO warranties
           (asset_id, provider, warranty_type, start_date, end_date, coverage_details, cost, contact_info)
           VALUES (?,?,?,?,?,?,?,?)""",
        warranties,
    )

    schedules = [
        (asset_ids["TM001"], "Mantenimiento Preventivo", 180, d(-170), d(10), "Gestión de Sistemas", 1),
        (asset_ids["TM002"], "Limpieza Interna y Diagnóstico", 180, d(-190), d(-10), "Gestión de Sistemas", 1),
    ]
    cur.executemany(
        """INSERT INTO maintenance_schedules
           (asset_id, maintenance_type, frequency_days, last_performed, next_due_date, assigned_technician, active)
           VALUES (?,?,?,?,?,?,?)""",
        schedules,
    )

    records = [
        (asset_ids["TM001"], 1, "Mantenimiento Preventivo", "Completed", d(-170), d(-170),
         "Gestión de Sistemas", 0.00, "Limpieza física, revisión de disco y actualización de sistema."),
    ]
    cur.executemany(
        """INSERT INTO maintenance_records
           (asset_id, schedule_id, maintenance_type, status, scheduled_date, completed_date,
            technician, cost, description)
           VALUES (?,?,?,?,?,?,?,?,?)""",
        records,
    )

    configs = [
        (asset_ids["TM001"], "CPU", "AMD Ryzen 7 5700U", "1.8 GHz", 1),
        (asset_ids["TM001"], "RAM", "DDR4", "8 GB", 1),
        (asset_ids["TM001"], "Storage", "SSD NVMe", "2 TB", 1),
        (asset_ids["TM001"], "OS", "Windows 11 Pro", "64-bit", 1),
    ]
    cur.executemany(
        """INSERT INTO configurations (asset_id, component_type, component_name, specification, quantity)
           VALUES (?,?,?,?,?)""",
        configs,
    )

    conn.commit()


# ------------------------------------------------------------------
# Helpers de serialización y traducción / limpieza
# ------------------------------------------------------------------

def row_to_dict(row):
    return {k: row[k] for k in row.keys()} if row else None


def rows_to_list(rows):
    return [row_to_dict(r) for r in rows]


CATEGORY_MAP = {
    "DESKTOP": "Desktop",
    "ESCRITORIO": "Desktop",
    "TODO EN UNO": "Desktop",
    "ALL IN ONE": "Desktop",
    "MINI PC": "Desktop",
    "LAPTOP": "Laptop",
    "PORTATIL": "Laptop",
    "PORTÁTIL": "Laptop",
    "TABLET": "Laptop",
    "SERVER": "Server",
    "SERVIDOR": "Server",
    "MONITOR": "Monitor",
    "PANTALLA": "Monitor",
    "PRINTER": "Printer",
    "IMPRESORA": "Printer",
    "SCANER": "Peripheral",
    "ESCÁNER": "Peripheral",
    "ESCANER": "Peripheral",
    "NETWORKING": "Networking",
    "RED": "Networking",
    "SWITCH": "Networking",
    "ROUTER": "Networking",
    "PERIPHERAL": "Peripheral",
    "PERIFERICO": "Peripheral",
    "PERIFÉRICO": "Peripheral",
    "STORAGE": "Storage",
    "ALMACENAMIENTO": "Storage",
    "OTHER": "Other",
    "OTRO": "Other",
}

CATEGORY_TO_ES = {
    "Desktop": "Escritorio / Todo en Uno",
    "Laptop": "Portátil",
    "Server": "Servidor",
    "Monitor": "Monitor",
    "Printer": "Impresora",
    "Networking": "Red / Comunicaciones",
    "Peripheral": "Periférico / Escáner",
    "Storage": "Almacenamiento",
    "Other": "Otro",
}

STATUS_MAP = {
    "ACTIVE": "Active",
    "ACTIVO": "Active",
    "IN REPAIR": "In Repair",
    "EN REPARACION": "In Repair",
    "EN REPARACIÓN": "In Repair",
    "MANTENIMIENTO": "In Repair",
    "IN STORAGE": "In Storage",
    "EN BODEGA": "In Storage",
    "ALMACENADO": "In Storage",
    "RETIRED": "Retired",
    "RETIRADO": "Retired",
    "DISPOSED": "Disposed",
    "DADO DE BAJA": "Disposed",
}

STATUS_TO_ES = {
    "Active": "Activo",
    "In Repair": "En Reparación",
    "In Storage": "En Bodega",
    "Retired": "Retirado",
    "Disposed": "Dado de Baja",
}

WARRANTY_TYPE_MAP = {
    "MANUFACTURER": "Manufacturer",
    "FABRICANTE": "Manufacturer",
    "EXTENDED": "Extended",
    "EXTENDIDA": "Extended",
    "THIRD-PARTY": "Third-Party",
    "TERCEROS": "Third-Party",
    "SERVICE CONTRACT": "Service Contract",
    "CONTRATO DE SERVICIO": "Service Contract",
}

RECORD_STATUS_MAP = {
    "SCHEDULED": "Scheduled",
    "PROGRAMADO": "Scheduled",
    "IN PROGRESS": "In Progress",
    "EN PROGRESO": "In Progress",
    "EN PROCESO": "In Progress",
    "COMPLETED": "Completed",
    "COMPLETADO": "Completed",
    "FINALIZADO": "Completed",
    "OVERDUE": "Overdue",
    "VENCIDO": "Overdue",
    "ATRASADO": "Overdue",
    "CANCELLED": "Cancelled",
    "CANCELADO": "Cancelled",
}

RECORD_STATUS_TO_ES = {
    "Scheduled": "Programado",
    "In Progress": "En Progreso",
    "Completed": "Completado",
    "Overdue": "Vencido",
    "Cancelled": "Cancelado",
}

ASSET_FIELDS = [
    "asset_tag", "category", "name", "manufacturer", "model", "serial_number",
    "purchase_date", "purchase_cost", "vendor", "location", "assigned_to",
    "department", "status", "notes"
]


def clean_asset_data(data, is_update=False):
    cleaned = {}
    for f in ASSET_FIELDS:
        if is_update and f not in data:
            continue
        val = data.get(f)

        if isinstance(val, str):
            val = val.strip()

        if f == "category":
            val = CATEGORY_MAP.get(str(val or "").upper(), "Other")

        elif f == "status":
            val = STATUS_MAP.get(str(val or "").upper(), "Active")

        elif f == "serial_number":
            if not val or str(val).upper() in ("N/A", "NO APLICA", "NA"):
                val = None

        elif f == "purchase_cost":
            if val in ("", None):
                val = None
            else:
                try:
                    val = float(val)
                except ValueError:
                    val = None

        elif f not in ("asset_tag", "category", "name") and val == "":
            val = None

        cleaned[f] = val
    return cleaned


def traducir_error_integridad(err_str):
    texto = str(err_str)
    if "assets.asset_tag" in texto:
        return "La placa de inventario ya existe en otro equipo."
    if "assets.serial_number" in texto:
        return "El número de serial ya está registrado en otro equipo."
    if "CHECK constraint failed" in texto:
        return "Uno de los valores seleccionados (categoría o estado) no es válido."
    return f"Error de conflicto de datos: {texto}"


# ------------------------------------------------------------------
# Frontend
# ------------------------------------------------------------------

@app.route("/")
def index():
    return send_from_directory(app.static_folder, "index.html")


# ------------------------------------------------------------------
# Tablero / Estadísticas y Alertas
# ------------------------------------------------------------------

@app.route("/api/dashboard/stats")
def dashboard_stats():
    db = get_db()
    total_assets = db.execute("SELECT COUNT(*) c FROM assets").fetchone()["c"]
    active_assets = db.execute("SELECT COUNT(*) c FROM assets WHERE status='Active'").fetchone()["c"]
    in_repair = db.execute("SELECT COUNT(*) c FROM assets WHERE status='In Repair'").fetchone()["c"]
    retired = db.execute("SELECT COUNT(*) c FROM assets WHERE status IN ('Retired','Disposed')").fetchone()["c"]

    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=30)).isoformat()

    warranty_expiring = db.execute(
        "SELECT COUNT(*) c FROM warranties WHERE end_date BETWEEN ? AND ?", (today, soon)
    ).fetchone()["c"]
    warranty_expired = db.execute(
        "SELECT COUNT(*) c FROM warranties WHERE end_date < ?", (today,)
    ).fetchone()["c"]

    maint_due_soon = db.execute(
        "SELECT COUNT(*) c FROM maintenance_schedules WHERE active=1 AND next_due_date BETWEEN ? AND ?",
        (today, (date.today() + timedelta(days=14)).isoformat()),
    ).fetchone()["c"]
    maint_overdue = db.execute(
        "SELECT COUNT(*) c FROM maintenance_schedules WHERE active=1 AND next_due_date < ?", (today,)
    ).fetchone()["c"]

    by_category = rows_to_list(db.execute(
        "SELECT category, COUNT(*) count FROM assets GROUP BY category ORDER BY count DESC"
    ).fetchall())

    total_value = db.execute("SELECT COALESCE(SUM(purchase_cost),0) v FROM assets").fetchone()["v"]

    return jsonify({
        "total_assets": total_assets,
        "active_assets": active_assets,
        "in_repair": in_repair,
        "retired": retired,
        "warranty_expiring_soon": warranty_expiring,
        "warranty_expired": warranty_expired,
        "maintenance_due_soon": maint_due_soon,
        "maintenance_overdue": maint_overdue,
        "by_category": by_category,
        "total_value": round(total_value, 2),
    })


@app.route("/api/alerts")
def alerts():
    db = get_db()
    today = date.today().isoformat()
    soon = (date.today() + timedelta(days=30)).isoformat()
    maint_soon = (date.today() + timedelta(days=14)).isoformat()

    warranty_alerts = rows_to_list(db.execute(
        """SELECT w.warranty_id, a.asset_id, a.asset_tag, a.name, w.provider, w.end_date,
                  CASE WHEN w.end_date < ? THEN 'Vencida' ELSE 'Por Vencer' END AS alert_type
           FROM warranties w JOIN assets a ON a.asset_id = w.asset_id
           WHERE w.end_date <= ?
           ORDER BY w.end_date ASC""",
        (today, soon),
    ).fetchall())

    maintenance_alerts = rows_to_list(db.execute(
        """SELECT s.schedule_id, a.asset_id, a.asset_tag, a.name, s.maintenance_type, s.next_due_date,
                  CASE WHEN s.next_due_date < ? THEN 'Atrasado' ELSE 'Próximo' END AS alert_type
           FROM maintenance_schedules s JOIN assets a ON a.asset_id = s.asset_id
           WHERE s.active = 1 AND s.next_due_date <= ?
           ORDER BY s.next_due_date ASC""",
        (today, maint_soon),
    ).fetchall())

    return jsonify({"warranty_alerts": warranty_alerts, "maintenance_alerts": maintenance_alerts})


# ------------------------------------------------------------------
# CRUD de Equipos (Assets)
# ------------------------------------------------------------------

@app.route("/api/assets", methods=["GET"])
def list_assets():
    db = get_db()
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()

    sql = "SELECT * FROM assets WHERE 1=1"
    params = []
    if q:
        sql += """ AND (asset_tag LIKE ? OR name LIKE ? OR manufacturer LIKE ?
                        OR model LIKE ? OR serial_number LIKE ? OR assigned_to LIKE ? OR department LIKE ?)"""
        like = f"%{q}%"
        params += [like] * 7
    if category:
        cat_mapped = CATEGORY_MAP.get(category.upper(), category)
        sql += " AND category = ?"
        params.append(cat_mapped)
    if status:
        st_mapped = STATUS_MAP.get(status.upper(), status)
        sql += " AND status = ?"
        params.append(st_mapped)
    sql += " ORDER BY asset_id DESC"

    rows = db.execute(sql, params).fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/assets/<int:asset_id>", methods=["GET"])
def get_asset(asset_id):
    db = get_db()
    asset = db.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
    if not asset:
        return jsonify({"error": "Equipo no encontrado"}), 404
    result = row_to_dict(asset)
    result["warranties"] = rows_to_list(db.execute(
        "SELECT * FROM warranties WHERE asset_id=? ORDER BY end_date DESC", (asset_id,)).fetchall())
    result["maintenance_schedules"] = rows_to_list(db.execute(
        "SELECT * FROM maintenance_schedules WHERE asset_id=? ORDER BY next_due_date ASC", (asset_id,)).fetchall())
    result["maintenance_records"] = rows_to_list(db.execute(
        "SELECT * FROM maintenance_records WHERE asset_id=? ORDER BY created_at DESC", (asset_id,)).fetchall())
    result["configurations"] = rows_to_list(db.execute(
        "SELECT * FROM configurations WHERE asset_id=? ORDER BY component_type", (asset_id,)).fetchall())
    return jsonify(result)


@app.route("/api/assets", methods=["POST"])
def create_asset():
    data = request.get_json(force=True)
    missing = [f for f in ["asset_tag", "category", "name"] if not str(data.get(f, "")).strip()]
    if missing:
        return jsonify({"error": f"Faltan campos obligatorios: {', '.join(missing)}"}), 400

    cleaned = clean_asset_data(data, is_update=False)
    db = get_db()
    values = [cleaned.get(f) for f in ASSET_FIELDS]
    try:
        cur = db.execute(
            f"""INSERT INTO assets ({', '.join(ASSET_FIELDS)})
                VALUES ({', '.join(['?'] * len(ASSET_FIELDS))})""",
            values,
        )
        db.commit()
    except sqlite3.IntegrityError as e:
        print(">>> ERROR 409 EN POST /api/assets:", e)
        return jsonify({"error": traducir_error_integridad(e)}), 409
    return jsonify({"asset_id": cur.lastrowid, "message": "Equipo creado correctamente"}), 201


@app.route("/api/assets/<int:asset_id>", methods=["PUT"])
def update_asset(asset_id):
    db = get_db()
    existing = db.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Equipo no encontrado"}), 404

    data = request.get_json(force=True)
    updates = clean_asset_data(data, is_update=True)
    if not updates:
        return jsonify({"error": "No hay campos válidos para actualizar"}), 400

    set_clause = ", ".join(f"{k}=?" for k in updates)
    values = list(updates.values()) + [asset_id]
    try:
        db.execute(f"UPDATE assets SET {set_clause}, updated_at=CURRENT_TIMESTAMP WHERE asset_id=?", values)
        db.commit()
    except sqlite3.IntegrityError as e:
        print(f">>> ERROR 409 EN PUT /api/assets/{asset_id}:", e)
        return jsonify({"error": traducir_error_integridad(e)}), 409
    return jsonify({"message": "Equipo actualizado correctamente"})


@app.route("/api/assets/<int:asset_id>", methods=["DELETE"])
def delete_asset(asset_id):
    db = get_db()
    existing = db.execute("SELECT * FROM assets WHERE asset_id=?", (asset_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Equipo no encontrado"}), 404
    db.execute("DELETE FROM assets WHERE asset_id=?", (asset_id,))
    db.commit()
    return jsonify({"message": "Equipo eliminado correctamente"})


# ------------------------------------------------------------------
# CRUD de Garantías (Warranties)
# ------------------------------------------------------------------

WARRANTY_FIELDS = [
    "asset_id", "provider", "warranty_type", "start_date", "end_date",
    "coverage_details", "cost", "contact_info"
]


@app.route("/api/warranties", methods=["GET"])
def list_warranties():
    db = get_db()
    rows = db.execute(
        """SELECT w.*, a.asset_tag, a.name AS asset_name
           FROM warranties w JOIN assets a ON a.asset_id = w.asset_id
           ORDER BY w.end_date ASC"""
    ).fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/warranties", methods=["POST"])
def create_warranty():
    data = request.get_json(force=True)
    missing = [f for f in ["asset_id", "provider", "start_date", "end_date"] if not data.get(f)]
    if missing:
        return jsonify({"error": f"Faltan campos obligatorios: {', '.join(missing)}"}), 400
    db = get_db()
    w_type = str(data.get("warranty_type") or "Manufacturer").strip().upper()
    data["warranty_type"] = WARRANTY_TYPE_MAP.get(w_type, "Manufacturer")
    if data.get("cost") == "":
        data["cost"] = None
    values = [data.get(f) for f in WARRANTY_FIELDS]
    cur = db.execute(
        f"INSERT INTO warranties ({', '.join(WARRANTY_FIELDS)}) VALUES ({', '.join(['?'] * len(WARRANTY_FIELDS))})",
        values,
    )
    db.commit()
    return jsonify({"warranty_id": cur.lastrowid, "message": "Garantía registrada correctamente"}), 201


@app.route("/api/warranties/<int:warranty_id>", methods=["DELETE"])
def delete_warranty(warranty_id):
    db = get_db()
    db.execute("DELETE FROM warranties WHERE warranty_id=?", (warranty_id,))
    db.commit()
    return jsonify({"message": "Garantía eliminada correctamente"})


# ------------------------------------------------------------------
# Programación y Registros de Mantenimiento
# ------------------------------------------------------------------

SCHEDULE_FIELDS = [
    "asset_id", "maintenance_type", "frequency_days", "last_performed",
    "next_due_date", "assigned_technician", "active"
]

RECORD_FIELDS = [
    "asset_id", "schedule_id", "maintenance_type", "status", "scheduled_date",
    "completed_date", "technician", "cost", "description"
]


@app.route("/api/maintenance/schedules", methods=["GET"])
def list_schedules():
    db = get_db()
    rows = db.execute(
        """SELECT s.*, a.asset_tag, a.name AS asset_name
           FROM maintenance_schedules s JOIN assets a ON a.asset_id = s.asset_id
           WHERE s.active = 1
           ORDER BY s.next_due_date ASC"""
    ).fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/maintenance/schedules", methods=["POST"])
def create_schedule():
    data = request.get_json(force=True)
    missing = [f for f in ["asset_id", "maintenance_type", "frequency_days", "next_due_date"] if not data.get(f)]
    if missing:
        return jsonify({"error": f"Faltan campos obligatorios: {', '.join(missing)}"}), 400
    db = get_db()
    data.setdefault("active", 1)
    values = [data.get(f) for f in SCHEDULE_FIELDS]
    cur = db.execute(
        f"INSERT INTO maintenance_schedules ({', '.join(SCHEDULE_FIELDS)}) "
        f"VALUES ({', '.join(['?'] * len(SCHEDULE_FIELDS))})",
        values,
    )
    db.commit()
    return jsonify({"schedule_id": cur.lastrowid, "message": "Programación creada correctamente"}), 201


@app.route("/api/maintenance/records", methods=["GET"])
def list_records():
    db = get_db()
    status = request.args.get("status", "").strip()
    sql = """SELECT r.*, a.asset_tag, a.name AS asset_name
             FROM maintenance_records r JOIN assets a ON a.asset_id = r.asset_id
             WHERE 1=1"""
    params = []
    if status:
        st_mapped = RECORD_STATUS_MAP.get(status.upper(), status)
        sql += " AND r.status = ?"
        params.append(st_mapped)
    sql += " ORDER BY r.created_at DESC"
    rows = db.execute(sql, params).fetchall()
    return jsonify(rows_to_list(rows))


@app.route("/api/maintenance/records", methods=["POST"])
def create_record():
    data = request.get_json(force=True)
    missing = [f for f in ["asset_id", "maintenance_type"] if not data.get(f)]
    if missing:
        return jsonify({"error": f"Faltan campos obligatorios: {', '.join(missing)}"}), 400
    db = get_db()
    r_status = str(data.get("status") or "Scheduled").strip().upper()
    data["status"] = RECORD_STATUS_MAP.get(r_status, "Scheduled")
    if data.get("cost") == "":
        data["cost"] = None
    values = [data.get(f) for f in RECORD_FIELDS]
    cur = db.execute(
        f"INSERT INTO maintenance_records ({', '.join(RECORD_FIELDS)}) "
        f"VALUES ({', '.join(['?'] * len(RECORD_FIELDS))})",
        values,
    )
    db.commit()

    if data.get("schedule_id") and data.get("status") == "Completed":
        sched = db.execute("SELECT * FROM maintenance_schedules WHERE schedule_id=?",
                           (data["schedule_id"],)).fetchone()
        if sched:
            completed = data.get("completed_date") or date.today().isoformat()
            next_due = (datetime.strptime(completed, "%Y-%m-%d").date() +
                        timedelta(days=sched["frequency_days"])).isoformat()
            db.execute(
                "UPDATE maintenance_schedules SET last_performed=?, next_due_date=? WHERE schedule_id=?",
                (completed, next_due, data["schedule_id"]),
            )
            db.commit()

    return jsonify({"record_id": cur.lastrowid, "message": "Registro de mantenimiento creado correctamente"}), 201


@app.route("/api/maintenance/records/<int:record_id>", methods=["PUT"])
def update_record(record_id):
    db = get_db()
    existing = db.execute("SELECT * FROM maintenance_records WHERE record_id=?", (record_id,)).fetchone()
    if not existing:
        return jsonify({"error": "Registro de mantenimiento no encontrado"}), 404
    data = request.get_json(force=True)
    if "status" in data:
        r_status = str(data["status"] or "Scheduled").strip().upper()
        data["status"] = RECORD_STATUS_MAP.get(r_status, "Scheduled")
    if data.get("cost") == "":
        data["cost"] = None
    updates = {f: data[f] for f in RECORD_FIELDS if f in data}
    if not updates:
        return jsonify({"error": "No hay campos válidos para actualizar"}), 400
    set_clause = ", ".join(f"{k}=?" for k in updates)
    values = list(updates.values()) + [record_id]
    db.execute(f"UPDATE maintenance_records SET {set_clause} WHERE record_id=?", values)
    db.commit()
    return jsonify({"message": "Registro de mantenimiento actualizado correctamente"})


# ------------------------------------------------------------------
# CRUD de Configuraciones de Hardware
# ------------------------------------------------------------------

CONFIG_FIELDS = ["asset_id", "component_type", "component_name", "specification", "quantity"]


@app.route("/api/configurations", methods=["POST"])
def create_config():
    data = request.get_json(force=True)
    missing = [f for f in ["asset_id", "component_type", "component_name"] if not data.get(f)]
    if missing:
        return jsonify({"error": f"Faltan campos obligatorios: {', '.join(missing)}"}), 400
    db = get_db()
    data.setdefault("quantity", 1)
    values = [data.get(f) for f in CONFIG_FIELDS]
    cur = db.execute(
        f"INSERT INTO configurations ({', '.join(CONFIG_FIELDS)}) VALUES ({', '.join(['?'] * len(CONFIG_FIELDS))})",
        values,
    )
    db.commit()
    return jsonify({"config_id": cur.lastrowid, "message": "Componente agregado correctamente"}), 201


@app.route("/api/configurations/<int:config_id>", methods=["DELETE"])
def delete_config(config_id):
    db = get_db()
    db.execute("DELETE FROM configurations WHERE config_id=?", (config_id,))
    db.commit()
    return jsonify({"message": "Componente eliminado correctamente"})


# ------------------------------------------------------------------
# Reportes Descargables en Español (Excel / CSV)
# ------------------------------------------------------------------

@app.route("/api/reports/assets", methods=["GET"])
def export_assets_report():
    db = get_db()
    category = request.args.get("category", "").strip()
    status = request.args.get("status", "").strip()

    sql = "SELECT * FROM assets WHERE 1=1"
    params = []
    if category:
        sql += " AND category = ?"
        params.append(CATEGORY_MAP.get(category.upper(), category))
    if status:
        sql += " AND status = ?"
        params.append(STATUS_MAP.get(status.upper(), status))
    sql += " ORDER BY asset_tag ASC"

    rows = db.execute(sql, params).fetchall()

    output = io.StringIO()
    output.write("\ufeff")  # BOM UTF-8 para tildes y ñ en Excel
    writer = csv.writer(output, delimiter=";")

    writer.writerow([
        "ID", "Placa", "Categoría", "Nombre del Equipo", "Marca", "Modelo",
        "Serial", "Fecha de Compra", "Costo", "Proveedor", "Ubicación",
        "Responsable", "Área / Departamento", "Estado", "Observaciones"
    ])

    for r in rows:
        writer.writerow([
            r["asset_id"],
            r["asset_tag"],
            CATEGORY_TO_ES.get(r["category"], r["category"]),
            r["name"],
            r["manufacturer"] or "",
            r["model"] or "",
            r["serial_number"] or "",
            r["purchase_date"] or "",
            r["purchase_cost"] if r["purchase_cost"] is not None else "",
            r["vendor"] or "",
            r["location"] or "",
            r["assigned_to"] or "",
            r["department"] or "",
            STATUS_TO_ES.get(r["status"], r["status"]),
            r["notes"] or ""
        ])

    filename = f"reporte_inventario_{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


@app.route("/api/reports/maintenance", methods=["GET"])
def export_maintenance_report():
    db = get_db()
    rows = db.execute(
        """SELECT r.*, a.asset_tag, a.name AS asset_name, a.department
           FROM maintenance_records r
           JOIN assets a ON a.asset_id = r.asset_id
           ORDER BY r.created_at DESC"""
    ).fetchall()

    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output, delimiter=";")

    writer.writerow([
        "ID Registro", "Placa", "Equipo", "Área", "Tipo de Mantenimiento",
        "Estado", "Fecha Programada", "Fecha Realizada", "Técnico",
        "Costo", "Descripción"
    ])

    for r in rows:
        writer.writerow([
            r["record_id"],
            r["asset_tag"],
            r["asset_name"],
            r["department"] or "",
            r["maintenance_type"],
            RECORD_STATUS_TO_ES.get(r["status"], r["status"]),
            r["scheduled_date"] or "",
            r["completed_date"] or "",
            r["technician"] or "",
            r["cost"] if r["cost"] is not None else "",
            r["description"] or ""
        ])

    filename = f"reporte_mantenimientos_{date.today().isoformat()}.csv"
    return Response(
        output.getvalue(),
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)