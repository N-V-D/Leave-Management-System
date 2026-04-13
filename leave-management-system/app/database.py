import os
import sqlite3
from werkzeug.security import generate_password_hash

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(os.path.abspath(os.path.join(BASE_DIR, "..")), "leave.db")


def get_table_columns(cursor, table_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return [row[1] for row in cursor.fetchall()]


def create_leaves_table(cursor):
    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS leaves(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            leave_type TEXT NOT NULL,
            start_date TEXT NOT NULL,
            end_date TEXT NOT NULL,
            reason TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Pending',
            admin_comment TEXT,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
        )
        """
    )


def ensure_admin(cursor):
    admin = cursor.execute(
        "SELECT id FROM users WHERE role = 'admin' LIMIT 1"
    ).fetchone()
    if admin:
        return admin[0]

    cursor.execute(
        "INSERT INTO users (username, password, full_name, role) VALUES (?, ?, ?, 'admin')",
        ("admin", generate_password_hash("admin123"), "System Administrator"),
    )
    print("Default admin account created: admin / admin123")
    return cursor.lastrowid


def migrate_old_leaves(cursor, admin_id):
    columns = get_table_columns(cursor, "leaves")
    if "user_id" not in columns:
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS leaves_new(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                name TEXT NOT NULL,
                leave_type TEXT NOT NULL,
                start_date TEXT NOT NULL,
                end_date TEXT NOT NULL,
                reason TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Pending',
                admin_comment TEXT,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY(user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        cursor.execute(
            "INSERT INTO leaves_new (user_id, name, leave_type, start_date, end_date, reason, status, created_at, updated_at) "
            "SELECT ?, name, 'Vacation', start_date, end_date, reason, COALESCE(status, 'Pending'), CURRENT_TIMESTAMP, CURRENT_TIMESTAMP "
            "FROM leaves",
            (admin_id,),
        )
        cursor.execute("DROP TABLE leaves")
        cursor.execute("ALTER TABLE leaves_new RENAME TO leaves")


def init_db():
    conn = sqlite3.connect(DATABASE)
    cursor = conn.cursor()
    cursor.execute("PRAGMA foreign_keys = ON")

    cursor.execute(
        """
        CREATE TABLE IF NOT EXISTS users(
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            full_name TEXT NOT NULL,
            role TEXT NOT NULL DEFAULT 'employee'
        )
        """
    )

    admin_id = ensure_admin(cursor)

    if cursor.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='leaves'").fetchone():
        migrate_old_leaves(cursor, admin_id)
    else:
        create_leaves_table(cursor)

    conn.commit()
    conn.close()


if __name__ == "__main__":
    init_db()
    print("Database initialized at:", DATABASE)
