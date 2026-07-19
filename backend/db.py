"""
db.py
-----
SQLite database persistence layer for ArenaOS.
Logs all snapshots, incidents, and recommendations to a local SQLite database,
and provides utility functions for historical reports and metrics.
"""

import sqlite3
import json
import time
from pathlib import Path

DB_PATH = Path(__file__).parent / "stadium_ops.db"

def get_db_connection():
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes SQLite database and creates tables if they don't exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    # 1. Snapshots Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS snapshots (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL,
            overall_occupancy REAL,
            zones TEXT,
            gates TEXT,
            parking TEXT,
            weather TEXT
        )
    """)
    
    # 2. Incidents Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS incidents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL,
            time_str TEXT,
            severity TEXT,
            text TEXT,
            location TEXT,
            action TEXT
        )
    """)
    
    # 3. Recommendations Table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS recommendations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp REAL,
            rec_id TEXT UNIQUE,
            agent TEXT,
            title TEXT,
            text TEXT,
            severity TEXT,
            status TEXT,
            action_label TEXT,
            sop TEXT
        )
    """)
    
    conn.commit()
    conn.close()

def log_snapshot(overall_occ, zones, gates, parking, weather):
    """Logs a state snapshot to the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO snapshots (timestamp, overall_occupancy, zones, gates, parking, weather)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        time.time(),
        overall_occ,
        json.dumps(zones),
        json.dumps(gates),
        json.dumps(parking),
        json.dumps(weather)
    ))
    conn.commit()
    conn.close()

def log_incident(severity, text, location, action="Logged"):
    """Logs an incident to the database."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        INSERT INTO incidents (timestamp, time_str, severity, text, location, action)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (
        time.time(),
        time.strftime("%H:%M"),
        severity,
        text,
        location,
        action
    ))
    conn.commit()
    conn.close()

def log_recommendation(rec_id, agent, title, text, severity, status, action_label, sop):
    """Inserts a new recommendation if it does not already exist."""
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        cursor.execute("""
            INSERT OR IGNORE INTO recommendations (timestamp, rec_id, agent, title, text, severity, status, action_label, sop)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            time.time(),
            rec_id,
            agent,
            title,
            text,
            severity,
            status,
            action_label,
            sop
        ))
        conn.commit()
    except Exception as e:
        print(f"[DB Error] log_recommendation: {e}")
    finally:
        conn.close()

def update_recommendation_status(rec_id, status):
    """Updates the status (e.g. executed, dismissed) of a recommendation."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        UPDATE recommendations
        SET status = ?
        WHERE rec_id = ?
    """, (status, rec_id))
    conn.commit()
    conn.close()

def get_recent_snapshots(limit=30):
    """Fetches the most recent snapshots for graphing."""
    conn = get_db_connection()
    cursor = conn.cursor()
    cursor.execute("""
        SELECT timestamp, overall_occupancy FROM snapshots
        ORDER BY id DESC LIMIT ?
    """, (limit,))
    rows = cursor.fetchall()
    conn.close()
    
    # Return chronologically ordered
    return [{"time": time.strftime("%H:%M:%S", time.localtime(r["timestamp"])), "occupancy": r["overall_occupancy"]} for r in reversed(rows)]

def get_history_metrics():
    """Aggregates metrics over history for generating reports."""
    conn = get_db_connection()
    cursor = conn.cursor()
    
    metrics = {
        "avg_occupancy": 0.0,
        "peak_gate_load": 0,
        "peak_gate_name": "N/A",
        "incidents_count": 0,
        "critical_incidents": 0,
        "executed_sops": 0,
        "total_snapshots": 0
    }
    
    # Total count
    cursor.execute("SELECT COUNT(*) FROM snapshots")
    metrics["total_snapshots"] = cursor.fetchone()[0]
    
    if metrics["total_snapshots"] > 0:
        # Avg occupancy
        cursor.execute("SELECT AVG(overall_occupancy) FROM snapshots")
        metrics["avg_occupancy"] = round(cursor.fetchone()[0], 3)
        
        # Peak gate wait/load
        cursor.execute("SELECT gates FROM snapshots")
        max_pct = 0
        max_gate_name = "N/A"
        for row in cursor.fetchall():
            gates = json.loads(row[0])
            for g in gates:
                pct = g.get("pct", 0)
                if pct > max_pct:
                    max_pct = pct
                    max_gate_name = g.get("name", "N/A")
        metrics["peak_gate_load"] = max_pct
        metrics["peak_gate_name"] = max_gate_name

    # Incidents metrics
    cursor.execute("SELECT COUNT(*) FROM incidents")
    metrics["incidents_count"] = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(*) FROM incidents WHERE severity = 'high' OR severity = 'critical'")
    metrics["critical_incidents"] = cursor.fetchone()[0]
    
    # Active/Executed SOPs from recommendations
    cursor.execute("SELECT COUNT(*) FROM recommendations WHERE status = 'executed'")
    metrics["executed_sops"] = cursor.fetchone()[0]
    
    conn.close()
    return metrics
