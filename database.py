
import sqlite3
import os
from werkzeug.security import generate_password_hash


def get_db_connection():
    conn = sqlite3.connect("careertrack.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_tables():
    conn = get_db_connection()

    # STUDENTS TABLE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS students (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            phone TEXT,
            course TEXT,
            skills TEXT,
            resume TEXT
        )
    """)

    columns = conn.execute(
        "PRAGMA table_info(students)"
    ).fetchall()

    column_names = [column["name"] for column in columns]

    if "resume" not in column_names:
        conn.execute(
            "ALTER TABLE students ADD COLUMN resume TEXT"
        )

    # ADMINS TABLE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    # OPPORTUNITIES TABLE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS opportunities (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            company TEXT NOT NULL,
            description TEXT,
            opportunity_type TEXT,
            location TEXT,
            eligibility TEXT,
            last_date TEXT
        )
    """)

    # APPLICATIONS TABLE
    conn.execute("""
        CREATE TABLE IF NOT EXISTS applications (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id INTEGER NOT NULL,
            opportunity_id INTEGER NOT NULL,
            status TEXT DEFAULT 'Applied',
            applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(student_id, opportunity_id),
            FOREIGN KEY(student_id) REFERENCES students(id),
            FOREIGN KEY(opportunity_id) REFERENCES opportunities(id)
        )
    """)

    # CREATE ADMIN FROM ENVIRONMENT VARIABLES
    admin_email = os.environ.get("ADMIN_EMAIL")
    admin_password = os.environ.get("ADMIN_PASSWORD")

    if admin_email and admin_password:
        existing_admin = conn.execute(
            "SELECT id FROM admins WHERE email = ?",
            (admin_email,)
        ).fetchone()

        if not existing_admin:
            conn.execute("""
                INSERT INTO admins (name, email, password)
                VALUES (?, ?, ?)
            """, (
                "CareerTrack Admin",
                admin_email,
                generate_password_hash(admin_password)
            ))

    conn.commit()
    conn.close()

    print("CareerTrack database initialized successfully!")


if __name__ == "__main__":
    create_tables()
