import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "batterytrace.db"

def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn

def init_db():
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS batteries (
                battery_id TEXT PRIMARY KEY,
                model TEXT NOT NULL,
                manufacturer TEXT NOT NULL,
                capacity_kwh REAL NOT NULL,
                soh REAL NOT NULL CHECK (soh >= 0 AND soh <= 100),
                cycles INTEGER NOT NULL DEFAULT 0 CHECK (cycles >= 0),
                status TEXT NOT NULL CHECK (status IN ('Active', 'In Repair', 'Reused', 'Recycled')),
                location TEXT NOT NULL,
                manufacture_date TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS lifecycle_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                battery_id TEXT NOT NULL,
                event_type TEXT NOT NULL,
                new_status TEXT NOT NULL,
                location TEXT NOT NULL,
                notes TEXT,
                recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (battery_id) REFERENCES batteries(battery_id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS health_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                battery_id TEXT NOT NULL,
                soh REAL NOT NULL CHECK (soh >= 0 AND soh <= 100),
                cycles INTEGER NOT NULL CHECK (cycles >= 0),
                notes TEXT,
                recorded_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (battery_id) REFERENCES batteries(battery_id) ON DELETE CASCADE
            );
        """)
        if conn.execute("SELECT COUNT(*) FROM batteries").fetchone()[0] == 0:
            conn.executemany(
                "INSERT INTO batteries (battery_id, model, manufacturer, capacity_kwh, soh, cycles, status, location, manufacture_date) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                [
                    ("BT-1001", "LFP-72", "VoltCell", 72.0, 96.5, 110, "Active", "Bengaluru Hub", "2025-02-10"),
                    ("BT-1002", "NMC-60", "AetherPower", 60.0, 84.0, 420, "Active", "Chennai Depot", "2024-06-15"),
                    ("BT-1003", "LFP-48", "VoltCell", 48.0, 78.2, 690, "Reused", "Pune Solar Grid", "2023-03-20"),
                    ("BT-1004", "NMC-55", "GreenCore", 55.0, 61.5, 1120, "Recycled", "Nashik Recycling Unit", "2021-11-05"),
                ],
            )
            conn.executemany(
                "INSERT INTO lifecycle_events (battery_id, event_type, new_status, location, notes) VALUES (?, ?, ?, ?, ?)",
                [
                    ("BT-1001", "Registered", "Active", "Bengaluru Hub", "Initial registration"),
                    ("BT-1002", "Inspection", "Active", "Chennai Depot", "Routine check passed"),
                    ("BT-1003", "Repurposed", "Reused", "Pune Solar Grid", "Moved to solar storage"),
                    ("BT-1004", "Recycled", "Recycled", "Nashik Recycling Unit", "Material recovery completed"),
                ],
            )
            conn.executemany(
                "INSERT INTO health_logs (battery_id, soh, cycles, notes) VALUES (?, ?, ?, ?)",
                [
                    ("BT-1001", 96.5, 110, "Baseline test"),
                    ("BT-1002", 84.0, 420, "Quarterly check"),
                    ("BT-1003", 78.2, 690, "Second-life check"),
                    ("BT-1004", 61.5, 1120, "End-of-life test"),
                ],
            )

if __name__ == "__main__":
    init_db()
    print(f"Database ready at {DB_PATH}")
