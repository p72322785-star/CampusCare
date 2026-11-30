
from pathlib import Path
import sqlite3

DATABASE_NAME = Path(__file__).resolve().parent / "campuscare.db"


def get_connection():
    connection = sqlite3.connect(DATABASE_NAME)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def initialize_database():
    connection = get_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                roll_number TEXT UNIQUE,
                email TEXT UNIQUE NOT NULL,
                department TEXT,
                year INTEGER,
                hashed_password TEXT NOT NULL,
                role TEXT NOT NULL
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                student_name TEXT NOT NULL,
                department TEXT NOT NULL,
                description TEXT NOT NULL,
                category TEXT,
                priority TEXT,
                status TEXT DEFAULT 'Pending',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_id INTEGER NOT NULL,
                old_status TEXT,
                new_status TEXT NOT NULL,
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(complaints)"
            ).fetchall()
        }

        if "escalated" not in columns:
            connection.execute(
                "ALTER TABLE complaints ADD COLUMN escalated INTEGER DEFAULT 0"
            )

        if "escalated_at" not in columns:
            connection.execute(
                "ALTER TABLE complaints ADD COLUMN escalated_at TIMESTAMP"
            )

        if "student_id" not in columns:
            connection.execute(
                "ALTER TABLE complaints ADD COLUMN student_id INTEGER REFERENCES users(id)"
            )

        audit_columns = {
            row["name"]
            for row in connection.execute(
                "PRAGMA table_info(audit_logs)"
            ).fetchall()
        }

        if "changed_by" not in audit_columns:
            connection.execute(
                "ALTER TABLE audit_logs ADD COLUMN changed_by INTEGER"
            )

        connection.commit()

    finally:
        connection.close()
