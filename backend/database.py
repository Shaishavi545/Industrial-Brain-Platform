import os
import sqlite3

STORAGE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), "../storage"))
DB_PATH = os.path.join(STORAGE_DIR, "industrial_brain.db")

def get_db_connection():
    os.makedirs(STORAGE_DIR, exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db_connection()
    cursor = conn.cursor()

    # 1. Assets Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS assets (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            location TEXT NOT NULL,
            status TEXT NOT NULL,
            health_score INTEGER NOT NULL,
            last_serviced TEXT NOT NULL,
            next_due TEXT NOT NULL
        )
    """)

    # 2. Tickets Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS tickets (
            id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            priority TEXT DEFAULT 'medium',
            status TEXT DEFAULT 'open',
            assigned_to TEXT DEFAULT 'Unassigned',
            created_at TEXT NOT NULL,
            FOREIGN KEY (asset_id) REFERENCES assets (id)
        )
    """)

    # 3. Reminders Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reminders (
            id TEXT PRIMARY KEY,
            asset_id TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT,
            due_date TEXT NOT NULL,
            status TEXT DEFAULT 'pending',
            FOREIGN KEY (asset_id) REFERENCES assets (id)
        )
    """)

    # 4. Reports Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS reports (
            id TEXT PRIMARY KEY,
            title TEXT NOT NULL,
            report_type TEXT NOT NULL,
            content TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)

    # Seed initial assets if empty
    cursor.execute("SELECT COUNT(*) FROM assets")
    if cursor.fetchone()[0] == 0:
        seed_assets = [
            ("ASSET-101", "Compressor AC-101", "Compressor", "Building A", "Needs Maintenance", 62, "2026-04-15", "2026-08-01"),
            ("ASSET-102", "Gas Turbine GT-303", "Turbine", "Building B", "Operational", 94, "2026-06-20", "2026-11-15"),
            ("ASSET-103", "Cooling Pump CP-50", "Pump", "Plant 2", "Critical Fault", 38, "2026-02-10", "2026-07-25"),
            ("ASSET-104", "Hydraulic Valve HV-12", "Valve", "Building A", "Operational", 88, "2026-05-11", "2026-09-30"),
            ("ASSET-105", "Vibration Sensor VS-9", "Sensor", "Plant 2", "Operational", 97, "2026-07-01", "2027-01-10"),
        ]
        cursor.executemany(
            "INSERT INTO assets (id, name, category, location, status, health_score, last_serviced, next_due) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            seed_assets
        )

    # Seed initial tickets if empty
    cursor.execute("SELECT COUNT(*) FROM tickets")
    if cursor.fetchone()[0] == 0:
        seed_tickets = [
            ("TICK-101", "ASSET-101", "High Vibration on Compressor Bearing", "Vibration exceeds 4.5 mm/s limit during load peaks.", "high", "open", "Alex Rivera", "2026-08-02 09:15"),
            ("TICK-102", "ASSET-103", "Cooling Pump Pressure Loss", "Output pressure dropped below 2.1 bar. Seal inspection required.", "critical", "in_progress", "Sarah Chen", "2026-08-03 14:00"),
            ("TICK-103", "ASSET-104", "Routine Valve Calibration", "Annual calibration and seal lubrication check.", "low", "open", "Unassigned", "2026-08-04 11:30"),
        ]
        cursor.executemany(
            "INSERT INTO tickets (id, asset_id, title, description, priority, status, assigned_to, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            seed_tickets
        )

    # Seed initial reminders if empty
    cursor.execute("SELECT COUNT(*) FROM reminders")
    if cursor.fetchone()[0] == 0:
        seed_reminders = [
            ("REM-101", "ASSET-101", "Compressor Oil Replacement", "Flush reservoir and replace synthetic lubricant filter.", "2026-08-08", "pending"),
            ("REM-102", "ASSET-103", "Cooling Pump Impeller Clearance Check", "Verify 0.5mm tolerance on secondary impeller.", "2026-08-12", "pending")
        ]
        cursor.executemany(
            "INSERT INTO reminders (id, asset_id, title, description, due_date, status) VALUES (?, ?, ?, ?, ?, ?)",
            seed_reminders
        )

    # Seed initial reports if empty
    cursor.execute("SELECT COUNT(*) FROM reports")
    if cursor.fetchone()[0] == 0:
        seed_reports = [
            ("REP-101", "Night Shift Operations & Equipment Handover", "shift_handover", "### Shift Summary (2026-08-04)\n\n- **Compressor AC-101**: Monitored elevated temperature (84C). Opened TICK-101.\n- **Cooling Pump CP-50**: Flow rate stabilized post throttle adjustment.\n- **All Safety Interlocks**: Nominal.", "2026-08-04 22:00")
        ]
        cursor.executemany(
            "INSERT INTO reports (id, title, report_type, content, created_at) VALUES (?, ?, ?, ?, ?)",
            seed_reports
        )

    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    print("Database initialized successfully.")
