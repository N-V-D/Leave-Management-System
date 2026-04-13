from datetime import date, datetime
import os
import sqlite3

from flask import (
    Flask,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "secret123")

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
DATABASE = os.path.join(os.path.abspath(os.path.join(BASE_DIR, "..")), "leave.db")


def get_db():
    conn = sqlite3.connect(DATABASE)
    conn.row_factory = sqlite3.Row
    return conn


def query_db(query, args=(), one=False):
    conn = get_db()
    cursor = conn.execute(query, args)
    result = cursor.fetchall()
    conn.commit()
    conn.close()
    return (result[0] if result else None) if one else result


def get_leave_duration(start_date, end_date):
    start = datetime.strptime(start_date, "%Y-%m-%d").date()
    end = datetime.strptime(end_date, "%Y-%m-%d").date()
    return (end - start).days + 1


def format_leave(record):
    leave = dict(record)
    leave["duration"] = get_leave_duration(leave["start_date"], leave["end_date"])
    return leave


def login_required(view_func):
    def wrapped_view(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.", "warning")
            return redirect(url_for("login"))
        return view_func(*args, **kwargs)

    wrapped_view.__name__ = view_func.__name__
    return wrapped_view


def admin_required(view_func):
    def wrapped_view(*args, **kwargs):
        if session.get("role") != "admin":
            flash("Admin access required.", "danger")
            return redirect(url_for("admin_login"))
        return view_func(*args, **kwargs)

    wrapped_view.__name__ = view_func.__name__
    return wrapped_view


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
    conn = get_db()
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


@app.route("/")
def home():
    if session.get("user_id"):
        if session.get("role") == "admin":
            return redirect(url_for("admin"))
        return redirect(url_for("dashboard"))
    return render_template("login.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        full_name = request.form.get("full_name", "").strip()
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        if not full_name or not username or not password:
            flash("All fields are required.", "danger")
            return redirect(url_for("register"))

        if query_db("SELECT 1 FROM users WHERE username = ?", (username,), one=True):
            flash("Username already exists. Please choose another.", "danger")
            return redirect(url_for("register"))

        query_db(
            "INSERT INTO users (username, password, full_name, role) VALUES (?, ?, ?, 'employee')",
            (username, generate_password_hash(password), full_name),
        )
        flash("Registration successful. You can now log in.", "success")
        return redirect(url_for("login"))

    return render_template("user_register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "").strip()

        user = query_db("SELECT * FROM users WHERE username = ?", (username,), one=True)
        if not user or not check_password_hash(user["password"], password):
            flash("Invalid username or password.", "danger")
            return redirect(url_for("login"))

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        session["full_name"] = user["full_name"]
        session["role"] = user["role"]

        if user["role"] == "admin":
            return redirect(url_for("admin"))
        return redirect(url_for("dashboard"))

    return render_template("user_login.html")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("home"))


@app.route("/dashboard")
@login_required
def dashboard():
    if session.get("role") == "admin":
        return redirect(url_for("admin"))

    leaves = query_db(
        "SELECT * FROM leaves WHERE user_id = ? ORDER BY created_at DESC",
        (session["user_id"],),
    )
    leaves = [format_leave(item) for item in leaves]

    summary = {
        "pending": sum(1 for row in leaves if row["status"] == "Pending"),
        "approved": sum(1 for row in leaves if row["status"] == "Approved"),
        "rejected": sum(1 for row in leaves if row["status"] == "Rejected"),
        "total": len(leaves),
    }

    return render_template(
        "dashboard.html",
        leaves=leaves,
        summary=summary,
        full_name=session.get("full_name"),
    )


@app.route("/apply")
@login_required
def apply():
    if session.get("role") == "admin":
        flash("Admin users should use the admin dashboard.", "warning")
        return redirect(url_for("admin"))
    return render_template("apply_leave.html", full_name=session.get("full_name"))


@app.route("/apply_leave", methods=["POST"])
@login_required
def apply_leave():
    if session.get("role") == "admin":
        flash("Admin users cannot submit leave requests.", "danger")
        return redirect(url_for("admin"))

    leave_type = request.form.get("leave_type", "Vacation")
    start_date = request.form.get("start_date", "")
    end_date = request.form.get("end_date", "")
    reason = request.form.get("reason", "").strip()

    if not start_date or not end_date or not reason:
        flash("Please complete all required fields.", "danger")
        return redirect(url_for("apply"))

    try:
        start = datetime.strptime(start_date, "%Y-%m-%d").date()
        end = datetime.strptime(end_date, "%Y-%m-%d").date()
    except ValueError:
        flash("Please provide valid dates.", "danger")
        return redirect(url_for("apply"))

    if start > end:
        flash("End date must be the same or after the start date.", "danger")
        return redirect(url_for("apply"))

    if start < date.today():
        flash("Start date cannot be in the past.", "danger")
        return redirect(url_for("apply"))

    overlap = query_db(
        "SELECT 1 FROM leaves WHERE user_id = ? AND status != 'Rejected' AND NOT (end_date < ? OR start_date > ?) LIMIT 1",
        (session["user_id"], start_date, end_date),
        one=True,
    )
    if overlap:
        flash(
            "You already have a pending or approved leave that overlaps these dates.",
            "danger",
        )
        return redirect(url_for("apply"))

    query_db(
        "INSERT INTO leaves (user_id, name, leave_type, start_date, end_date, reason) VALUES (?, ?, ?, ?, ?, ?)",
        (session["user_id"], session.get("full_name"), leave_type, start_date, end_date, reason),
    )
    flash("Leave application submitted successfully.", "success")
    return redirect(url_for("dashboard"))


@app.route("/admin_login")
def admin_login():
    return render_template("admin_login.html")


@app.route("/admin_register")
def admin_register():
    return render_template("admin_register.html")


@app.route("/create_admin", methods=["POST"])
def create_admin():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()
    full_name = request.form.get("full_name", "").strip()

    if not username or not password or not full_name:
        flash("All fields are required.", "danger")
        return redirect(url_for("admin_register"))

    if query_db("SELECT 1 FROM users WHERE username = ?", (username,), one=True):
        flash("Username already exists. Please choose another.", "danger")
        return redirect(url_for("admin_register"))

    query_db(
        "INSERT INTO users (username, password, full_name, role) VALUES (?, ?, ?, 'admin')",
        (username, generate_password_hash(password), full_name),
    )
    flash("Admin account created successfully. Please log in.", "success")
    return redirect(url_for("admin_login"))


@app.route("/login_admin", methods=["POST"])
def login_admin():
    username = request.form.get("username", "").strip()
    password = request.form.get("password", "").strip()

    admin = query_db(
        "SELECT * FROM users WHERE username = ? AND role = 'admin'", (username,), one=True
    )
    if not admin or not check_password_hash(admin["password"], password):
        flash("Invalid admin credentials.", "danger")
        return redirect(url_for("admin_login"))

    session["user_id"] = admin["id"]
    session["username"] = admin["username"]
    session["full_name"] = admin["full_name"]
    session["role"] = "admin"

    return redirect(url_for("admin"))


@app.route("/admin")
@admin_required
def admin():
    status_filter = request.args.get("status", "")
    search_query = request.args.get("search", "").strip()

    query = (
        "SELECT l.*, u.full_name AS employee_name, u.username AS employee_username "
        "FROM leaves l JOIN users u ON l.user_id = u.id"
    )
    conditions = []
    values = []

    if status_filter:
        conditions.append("l.status = ?")
        values.append(status_filter)

    if search_query:
        conditions.append(
            "(u.full_name LIKE ? OR u.username LIKE ? OR l.reason LIKE ? OR l.leave_type LIKE ?)"
        )
        values.extend([f"%{search_query}%"] * 4)

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY l.created_at DESC"

    leaves = query_db(query, tuple(values))
    leaves = [format_leave(row) for row in leaves]

    summary = {
        "pending": sum(1 for row in leaves if row["status"] == "Pending"),
        "approved": sum(1 for row in leaves if row["status"] == "Approved"),
        "rejected": sum(1 for row in leaves if row["status"] == "Rejected"),
        "total": len(leaves),
    }

    return render_template(
        "admin.html",
        leaves=leaves,
        summary=summary,
        status_filter=status_filter,
        search_query=search_query,
        full_name=session.get("full_name"),
    )


@app.route("/review/<int:leave_id>", methods=["POST"])
@admin_required
def review_leave(leave_id):
    action = request.form.get("action")
    admin_comment = request.form.get("admin_comment", "").strip()

    if action not in ("approve", "reject"):
        flash("Invalid action.", "danger")
        return redirect(url_for("admin"))

    status = "Approved" if action == "approve" else "Rejected"
    query_db(
        "UPDATE leaves SET status = ?, admin_comment = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (status, admin_comment or None, leave_id),
    )
    flash(f"Leave request {status.lower()} successfully.", "success")
    return redirect(url_for("admin"))


if __name__ == "__main__":
    init_db()
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() in ("1", "true", "yes")
    app.run(host="0.0.0.0", debug=debug_mode)
