# -------------------- app.py (START - CLEAN & FIXED) --------------------
import os
import sys
import io
import base64
import uuid
import sqlite3
import shutil
import webbrowser
import logging
import socket
import threading
import re
import csv
from pathlib import Path
from functools import wraps
from datetime import date, datetime, timedelta

# -------------------- Flask & Security --------------------
from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, g, session, abort, make_response, jsonify, Response, send_from_directory
)
from flask_wtf.csrf import CSRFProtect, generate_csrf
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from jinja2 import TemplateNotFound

# -------------------- Optional Libraries --------------------
try:
    import pdfkit
    WKHTMLTOPDF_PATH = r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe"
    config = pdfkit.configuration(wkhtmltopdf=WKHTMLTOPDF_PATH)
except Exception:
    pdfkit = None
    config = None

try:
    import qrcode
except Exception:
    qrcode = None

try:
    import bcrypt
except Exception:
    bcrypt = None

try:
    import barcode
    from barcode.writer import ImageWriter
except Exception:
    barcode = None

# -------------------- Flask App Setup --------------------
app = Flask(__name__, template_folder="templates", static_folder="static")

# Secret key for session & CSRF (change this in production)
app.secret_key = os.environ.get("APP_SECRET_KEY", "super_secret_key_here")

# Enable CSRF protection
csrf = CSRFProtect(app)

# -------------------- Paths & File Config --------------------
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_PATH = Path(BASE_DIR)
RUNTIME_DB = os.path.join(BASE_DIR, "database.db")

UPLOAD_FOLDER = os.path.join(app.static_folder, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

ALLOWED_IMAGE_EXT = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
MAX_LOGO_SIZE = 2 * 1024 * 1024  # 2 MB

# -------------------- Logging Configuration --------------------
logging.basicConfig(
    filename=os.path.join(os.getcwd(), "error.log"),
    level=logging.DEBUG,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
logger = logging.getLogger(__name__)

# -------------------- Database Helper --------------------
def is_frozen():
    """Detect if running as PyInstaller EXE."""
    return getattr(sys, "frozen", False)

def app_base_dir():
    """Folder of the EXE when frozen, else folder of this script."""
    return os.path.dirname(sys.executable) if is_frozen() else os.path.dirname(os.path.abspath(__file__))

def bundled_db_path():
    """Return bundled DB path (used when app is frozen with PyInstaller)."""
    try:
        return os.path.join(sys._MEIPASS, "database.db") if is_frozen() else os.path.join(BASE_DIR, "database.db")
    except Exception:
        return os.path.join(BASE_DIR, "database.db")

def ensure_db_present():
    """Ensure database.db exists next to the exe/script."""
    if os.path.exists(RUNTIME_DB):
        return
    src = bundled_db_path()
    if os.path.exists(src):
        try:
            shutil.copy2(src, RUNTIME_DB)
        except Exception as e:
            logger.exception("Copy bundled DB failed: %s", e)
    else:
        try:
            open(RUNTIME_DB, "a").close()
        except Exception as e:
            logger.exception("Create runtime DB file failed: %s", e)

# Make sure DB exists before starting Flask
ensure_db_present()

# =====================================================================
#                       DATABASE INITIALIZATION
# =====================================================================

def get_db_connection():
    """Open a new SQLite connection with Row factory for dict-like access."""
    conn = sqlite3.connect(RUNTIME_DB)
    conn.row_factory = sqlite3.Row
    return conn


# =====================================================================
#                       TEMPLATE HELPERS
# =====================================================================

@app.context_processor
def inject_csrf_token():
    """Provide csrf_token() callable in templates."""
    try:
        return dict(csrf_token=generate_csrf)
    except Exception:
        return dict(csrf_token=lambda: '')

from flask import url_for, current_app

@app.context_processor
def inject_view_helpers():
    """Safe URL helper to avoid BuildError in templates."""
    def safe_url_for(endpoint, **values):
        try:
            return url_for(endpoint, **values)
        except Exception:
            return '#'
    return dict(safe_url_for=safe_url_for, view_functions=current_app.view_functions)


# -------------------- Global School Info for Templates --------------------
@app.context_processor
def inject_school_info():
    """
    Makes school_info available to all templates globally.
    You can later fetch this data from DB if needed.
    """
    return dict(
        school_info={
            'name': 'Inaam EasyFiber School',
            'phone': '+923337008402',
            'email': 'inaamfirst@gmail.com',
            'logo_filename': 'logo.png',  # should exist at static/uploads/logo.png
        }
    )

# -------------------- END: CLEAN SETUP --------------------












    # Insert sample data only if empty
    cur.execute("SELECT COUNT(*) as c FROM classes")
    if cur.fetchone()['c'] == 0:
        sample_classes = ['Prep A', 'Prep B', 'Class 1', 'Class 2', 'Class 3']
        for c in sample_classes:
            cur.execute("INSERT INTO classes (name) VALUES (?)", (c,))
    cur.execute("SELECT COUNT(*) as c FROM teachers")
    if cur.fetchone()['c'] == 0:
        sample_teachers = [
            ('Ali Khan', '+92-300-1111111'),
            ('Ayesha R', '+92-300-2222222'),
            ('Bilal M', '+92-300-3333333'),
            ('Sara P', '+92-300-4444444'),
        ]
        for t in sample_teachers:
            cur.execute("INSERT INTO teachers (name, phone) VALUES (?, ?)", t)
    cur.execute("SELECT COUNT(*) as c FROM periods")
    if cur.fetchone()['c'] == 0:
        # default school periods (editable via DB manual changes)
        default_periods = [
            ('Period 1', '08:00', '08:40', 1),
            ('Period 2', '08:45', '09:25', 2),
            ('Period 3', '09:30', '10:10', 3),
            ('Break', '10:10', '10:30', 4),
            ('Period 4', '10:35', '11:15', 5),
            ('Period 5', '11:20', '12:00', 6),
        ]
        for p in default_periods:
            cur.execute("INSERT INTO periods (name, start_time, end_time, sort_order) VALUES (?, ?, ?, ?)", p)
    conn.commit()
    conn.close()

# Initialize DB (safe to call multiple times)
try:
    init_timetable_db()
except Exception as e:
    # If your app has a different DB path or restricted environment,
    # initialization may fail — that's okay; inform via logs.
    print("Timetable DB init error:", e)

# ---- helper data fetchers ----
def get_classes():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, name FROM classes ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_teachers():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, name FROM teachers ORDER BY name").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_periods():
    conn = get_db_connection()
    rows = conn.execute("SELECT id, name, start_time, end_time FROM periods ORDER BY sort_order, id").fetchall()
    conn.close()
    return [dict(r) for r in rows]

def get_timetable_for_class(class_id):
    """Return timetable rows keyed by day_of_week -> period_id -> entry."""
    conn = get_db_connection()
    rows = conn.execute("""
       SELECT t.day_of_week, t.period_id, t.subject, t.teacher_id, teachers.name as teacher_name
       FROM timetable t
       LEFT JOIN teachers ON teachers.id = t.teacher_id
       WHERE t.class_id = ?
    """, (class_id,)).fetchall()
    conn.close()
    # build dict
    grid = {}
    for r in rows:
        d = r['day_of_week']
        p = r['period_id']
        grid.setdefault(d, {})[p] = {'subject': r['subject'], 'teacher_id': r['teacher_id'], 'teacher_name': r['teacher_name']}
    return grid


    # ----------------- Setting helper ----------------------

    def upgrade_db_settings():
        conn = get_db_connection()
        cur = conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS school_info (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT,
            address TEXT,
            phone TEXT,
            email TEXT,
            website TEXT,
            principal TEXT,
            timezone TEXT,
            currency_symbol TEXT DEFAULT 'Rs.',
            logo_filename TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
        """)
        # Ensure a single row exists (id=1) for easier updates
        cur.execute("SELECT id FROM school_info LIMIT 1")
        row = cur.fetchone()
        if not row:
            cur.execute("""
            INSERT INTO school_info (name, address, phone, email, website, principal, timezone, currency_symbol)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, ("Inaam Schooling System", "Nawabshah, Sindh, Pakistan", "", "", "", "Principal", "Asia/Karachi", "Rs."))
        conn.commit()
        conn.close()



# ----------------- Settings helpers -----------------
def get_school_info():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM school_info LIMIT 1")
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def save_school_info(data):
    # data: dict with fields name,address,phone,email,website,principal,timezone,currency_symbol
    conn = get_db_connection()
    cur = conn.cursor()
    now = datetime.datetime.utcnow().isoformat(sep=' ', timespec='seconds')
    cur.execute("""
       UPDATE school_info
       SET name=?, address=?, phone=?, email=?, website=?, principal=?, timezone=?, currency_symbol=?, updated_at=?
       WHERE id = (SELECT id FROM school_info LIMIT 1)
    """, (data.get('name'), data.get('address'), data.get('phone'),
          data.get('email'), data.get('website'), data.get('principal'),
          data.get('timezone'), data.get('currency_symbol'), now))
    conn.commit()
    conn.close()

# Add near app initialization
@app.context_processor
def inject_school_info():
    """
    Global template helper providing school information.
    Update values or replace with DB/config lookup if you have settings stored.
    """
    return dict(
        school_info={
            'name': 'Inaam EasyFiber School',
            'phone': '+923337008402',
            'email': 'inaamfirst@gmail.com',
            'logo_filename': 'logo.png'   # file must exist at static/uploads/logo.png
        }
    )




# ---- safe url_for helper (prevents BuildError in templates) ----
from werkzeug.routing import BuildError

def safe_url_for(endpoint, **values):
    """Return url_for(endpoint, **values) or '#' if the endpoint is not registered."""
    try:
        return url_for(endpoint, **values)
    except BuildError:
        return '#'

# make it available inside templates
@app.context_processor
def _inject_helpers():
    return dict(safe_url_for=safe_url_for)






# --- Routes to view and edit timetable ---
# Ensure these endpoints match your base.html: 'timetable' is used in nav.
@app.route('/timetable', methods=['GET'])
def timetable():
    classes = get_classes()
    periods = get_periods()
    # default class = first one if not specified
    class_id = request.args.get('class_id', type=int)
    if not class_id and classes:
        class_id = classes[0]['id']
    timetable_grid = {}
    if class_id:
        timetable_grid = get_timetable_for_class(class_id)
    # days mapping: 0..6 (Monday..Sunday). Many schools use Monday-Saturday; show Monday..Saturday by default
    days = [
        {'id': 0, 'name': 'Mon'},
        {'id': 1, 'name': 'Tue'},
        {'id': 2, 'name': 'Wed'},
        {'id': 3, 'name': 'Thu'},
        {'id': 4, 'name': 'Fri'},
        {'id': 5, 'name': 'Sat'},
        # {'id': 6, 'name': 'Sun'}
    ]
    return render_template('timetable.html', classes=classes, class_id=class_id, periods=periods, grid=timetable_grid, days=days, teachers=get_teachers())

@app.route('/timetable/edit/<int:class_id>', methods=['GET', 'POST'])
def timetable_edit(class_id):
    """
    GET: show edit form for class_id.
    POST: accept form data and save each cell.
    Form fields: cell_{day}_{period} -> value: subject||teacher_id (teacher_id may be empty)
    """
    classes = get_classes()
    periods = get_periods()
    teachers = get_teachers()

    # Validate class exists
    if not any(c['id'] == class_id for c in classes):
        flash("Class not found", 'danger')
        return redirect(url_for('timetable'))

    if request.method == 'POST':
        # Parse all posted cells and upsert into timetable table
        conn = get_db_connection()
        cur = conn.cursor()
        # We'll delete all entries for this class and insert new ones for simplicity
        cur.execute("DELETE FROM timetable WHERE class_id = ?", (class_id,))
        # iterate days and periods
        days = request.form.getlist('days[]') or [str(i) for i in range(0,6)]
        # But simpler: iterate over all form keys that match pattern cell_{day}_{period}
        for key, val in request.form.items():
            if not key.startswith('cell_'):
                continue
            # key = cell_{day}_{period_id}
            try:
                parts = key.split('_')
                # parts example: ['cell', '0', '3']
                day = int(parts[1])
                period_id = int(parts[2])
            except Exception:
                continue
            if not val:
                # empty cell -> skip (we already deleted earlier)
                continue
            # value format: subject||teacher_id   (teacher_id may be blank)
            if '||' in val:
                subject, teacher_part = val.split('||', 1)
                subject = subject.strip()
                teacher_id = int(teacher_part) if teacher_part.isdigit() else None
            else:
                subject = val.strip()
                teacher_id = None
            cur.execute("""
                INSERT INTO timetable (class_id, day_of_week, period_id, subject, teacher_id)
                VALUES (?, ?, ?, ?, ?)
            """, (class_id, day, period_id, subject or None, teacher_id))
        conn.commit()
        conn.close()
        flash("Timetable saved.", "success")
        return redirect(url_for('timetable', class_id=class_id))

    # GET: show the edit form
    grid = get_timetable_for_class(class_id)
    days = [
        {'id': 0, 'name': 'Mon'},
        {'id': 1, 'name': 'Tue'},
        {'id': 2, 'name': 'Wed'},
        {'id': 3, 'name': 'Thu'},
        {'id': 4, 'name': 'Fri'},
        {'id': 5, 'name': 'Sat'},
    ]
    return render_template('timetable_edit.html', classes=classes, class_id=class_id, periods=periods, grid=grid, days=days, teachers=teachers)

# Optional small API to get timetable as JSON (handy for AJAX)
@app.route('/timetable/api/<int:class_id>')
def timetable_api(class_id):
    grid = get_timetable_for_class(class_id)
    return jsonify(grid)
# ====== End of Timetable module ======




# ------------------Exame Routes ----------------------
# ============================================================
# EXAMS MANAGEMENT ROUTES
# ============================================================
import io, csv
from functools import wraps
from flask import Response

# ---------- Role Checker ----------
def role_required(roles):
    """Allow only selected roles like ['admin','teacher','principal']"""
    def decorator(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            user_role = session.get('user_role')
            if user_role in roles or session.get('is_admin'):
                return f(*args, **kwargs)
            flash('You do not have permission to access this page.', 'danger')
            return redirect(url_for('index'))
        return wrapped
    return decorator


# ---------- DB Helper Functions ----------
def get_exams():
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT e.*, c.name AS class_name
        FROM exams e
        LEFT JOIN classes c ON c.id = e.class_id
        ORDER BY e.exam_date DESC, e.id DESC
    """)
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return rows

def get_exam_by_id(exam_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT * FROM exams WHERE id = ?", (exam_id,))
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None

def get_exam_marks(exam_id):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT em.*, s.name AS student_name, s.roll_no, s.class_id
        FROM exam_marks em
        LEFT JOIN students s ON s.id = em.student_id
        WHERE em.exam_id = ?
    """, (exam_id,))
    rows = [dict(r) for r in cur.fetchall()]
    conn.close()
    return {r['student_id']: r for r in rows}

def save_exam(data, exam_id=None):
    conn = get_db_connection()
    cur = conn.cursor()
    if exam_id:
        cur.execute("""
            UPDATE exams SET name=?, class_id=?, exam_date=?, duration=?,
                total_marks=?, passing_marks=?, notes=?, locked=? WHERE id=?
        """, (data['name'], data['class_id'], data.get('exam_date'),
              data.get('duration'), data.get('total_marks'),
              data.get('passing_marks'), data.get('notes'),
              int(data.get('locked', 0)), exam_id))
    else:
        cur.execute("""
            INSERT INTO exams (name, class_id, exam_date, duration, total_marks,
                passing_marks, notes, locked)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (data['name'], data['class_id'], data.get('exam_date'),
              data.get('duration'), data.get('total_marks'),
              data.get('passing_marks'), data.get('notes'),
              int(data.get('locked', 0))))
        exam_id = cur.lastrowid
    conn.commit()
    conn.close()
    return exam_id

def save_exam_mark(exam_id, student_id, marks, remarks):
    conn = get_db_connection()
    cur = conn.cursor()
    cur.execute("SELECT id FROM exam_marks WHERE exam_id=? AND student_id=?", (exam_id, student_id))
    row = cur.fetchone()
    if row:
        cur.execute("UPDATE exam_marks SET marks=?, remarks=? WHERE id=?", (marks, remarks, row['id']))
    else:
        cur.execute("INSERT INTO exam_marks (exam_id, student_id, marks, remarks) VALUES (?, ?, ?, ?)",
                    (exam_id, student_id, marks, remarks))
    conn.commit()
    conn.close()





# ----------------- Flask-Login Setup -----------------
from flask_login import LoginManager, UserMixin, current_user, login_user, logout_user, login_required

login_manager = LoginManager()
login_manager.login_view = 'login'
login_manager.init_app(app)
login_manager.login_message = "Please log in to access this page."
login_manager.session_protection = "strong"

class SimpleUser(UserMixin):
    def __init__(self, id, name=None):
        self.id = str(id)
        self.name = name

@login_manager.user_loader
def load_user(user_id):
    db = get_db()
    row = db.execute('SELECT id, username FROM users WHERE id = ?', (user_id,)).fetchone()
    if not row:
        return None
    uid = row['id']
    uname = row['username']
    return SimpleUser(uid, name=uname)

def get_conn():
    """
    Return (conn, close_conn_flag).
    - If app exposes get_db() -> (conn, False)  (shared g.db)  -> DO NOT close.
    - If app exposes get_db_connection() -> (conn, True)  (new connection) -> caller MUST close.
    - If g.db exists -> (g.db, False).
    Raises RuntimeError if none found.
    """
    # try shared per-request helper
    try:
        conn = get_db()
        return conn, False
    except Exception:
        pass

    # try factory that returns a new connection
    try:
        conn = get_db_connection()
        return conn, True
    except Exception:
        pass

    # try flask.g.db
    try:
        from flask import g
        if hasattr(g, 'db') and g.db is not None:
            return g.db, False
    except Exception:
        pass

    # safety: if there is some older get_conn defined (unlikely), normalize its return
    try:
        maybe = globals().get('get_conn')
        if callable(maybe):
            res = maybe()
            import sqlite3
            if isinstance(res, sqlite3.Connection):
                return res, False
            if isinstance(res, tuple) and len(res) == 2:
                return res
    except Exception:
        pass

    raise RuntimeError(
        "No DB helper found. Define get_db() or get_db_connection(), or set g.db."
    )





# ----------------- Database helpers (single canonical) -----------------
import sqlite3
from flask import g

def get_db_connection():
    """
    Return a new sqlite3 connection using app.config['DATABASE'] if set,
    otherwise fall back to RUNTIME_DB.
    check_same_thread=False helps avoid sqlite threading errors when using global connections.
    """
    db_path = app.config.get('DATABASE') if app.config.get('DATABASE') else RUNTIME_DB
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute('PRAGMA foreign_keys = ON;')
    return conn

def get_db():
    """
    Return a per-request connection stored in flask.g.
    Use this in request-handling code when you want a connection tied to the request lifecycle.
    """
    if 'db' not in g:
        g.db = get_db_connection()
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    """Close the per-request DB connection if present."""
    db = g.pop('db', None)
    if db is not None:
        try:
            db.close()
        except Exception:
            pass



# Make sure DB exists before starting Flask
ensure_db_present()

# ----------------- Flask App -----------------
app = Flask(__name__, template_folder="templates", static_folder="static")

# --- Flask-Login setup (paste after app = Flask(__name__) and after app.secret_key) ---
from flask_login import LoginManager, UserMixin, current_user, login_user, logout_user, login_required

# Create and initialize the LoginManager
login_manager = LoginManager()
login_manager.login_view = 'login'   # change to your login route endpoint name if different
login_manager.init_app(app)         # attaches login manager to app (fixes your error)

# Optional: customize messages or session protection
login_manager.login_message = "Please log in to access this page."
login_manager.session_protection = "strong"

# Minimal User class wrapper (UserMixin provides is_authenticated, is_active, get_id(), etc.)
class SimpleUser(UserMixin):
    def __init__(self, id, name=None):
        self.id = str(id)
        self.name = name

# Provide a loader that returns a user object given a user_id (from session)
# Adjust the SQL to match your users table (or admin table) schema.
@login_manager.user_loader
def load_user(user_id):
    db = get_db()
    row = db.execute('SELECT id, username FROM users WHERE id = ?', (user_id,)).fetchone()
    if not row:
        return None
    # row may be sqlite3.Row (dict-like) or tuple
    uid = row['id'] if isinstance(row, dict) else row[0]
    uname = row.get('username') if isinstance(row, dict) else (row[1] if len(row) > 1 else None)
    user = SimpleUser(uid, name=uname)
    return user

# Optional: helper login route example (if you need one)
# @app.route('/login', methods=['GET','POST'])
# def login():
#     # implement your login form handling here and call login_user(user) after validating credentials
#     pass




# Add these imports near top of file if not already present:
from flask import url_for, current_app

# Place this after app = Flask(__name__) and after blueprint registration
@app.context_processor
def inject_view_helpers():
    """
    Provide safe_url_for and view_functions (list) to templates.
    safe_url_for returns '#' when endpoint is missing to avoid BuildError.
    """
    def safe_url_for(endpoint, **values):
        try:
            return url_for(endpoint, **values)
        except Exception:
            return '#'
    try:
        endpoints_list = list(current_app.view_functions.keys())
    except Exception:
        endpoints_list = []
    return dict(safe_url_for=safe_url_for, view_functions=endpoints_list)




@app.context_processor
def inject_school_info():
    return dict(
        school_info={
            "name": "Inaam EasyFiber",
            "logo_filename": "logo.png"
        }
    )


# ----------------- Database Helpers -----------------
def get_db():
    if 'db' not in g:
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON;')
        g.db = conn
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()


import sqlite3

def get_db_connection():
    conn = sqlite3.connect('database.db')
    conn.row_factory = sqlite3.Row
    return conn






# ----------------- Database Helpers -----------------
def get_db():
    if 'db' not in g:
        conn = sqlite3.connect(app.config['DATABASE'])
        conn.row_factory = sqlite3.Row
        conn.execute('PRAGMA foreign_keys = ON;')
        g.db = conn
    return g.db

@app.teardown_appcontext
def close_db(exception=None):
    db = g.pop('db', None)
    if db is not None:
        db.close()

# --- Column auto-checker ---
def ensure_column(cursor, table, column, definition):
    """Ensure a column exists in a table, add if missing."""
    cursor.execute(f"PRAGMA table_info({table})")
    cols = [row[1] for row in cursor.fetchall()]
    if column not in cols:
        cursor.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        print(f"✅ Added missing column: {table}.{column}")


# ----------------- Ensure Classes Table -----------------
def ensure_classes_table():
    conn = sqlite3.connect("database.db")
    cur = conn.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS classes (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        )
    """)
    conn.commit()
    conn.close()
    print("✅ Classes table ready.")

ensure_classes_table()


# ----------------- Ensure Exam Table -----------------


# ----------------- DB Initialization -----------------
def init_db():
    db = get_db()
    cursor = db.cursor()
    cursor.execute("PRAGMA foreign_keys = ON;")

    # --- Base Tables ---
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS customers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS suppliers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_number TEXT UNIQUE NOT NULL,
            customer_id INTEGER,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            total REAL DEFAULT 0,
            FOREIGN KEY (customer_id) REFERENCES customers (id) ON DELETE SET NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS invoice_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER,
            product_id INTEGER,
            quantity INTEGER DEFAULT 1,
            price REAL DEFAULT 0,
            FOREIGN KEY (invoice_id) REFERENCES invoices (id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products (id) ON DELETE CASCADE
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS payments (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER,                 -- ✅ allow NULL
            invoice_id INTEGER,
            amount REAL NOT NULL,
            method TEXT DEFAULT 'cash',
            date TEXT DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE SET NULL,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE SET NULL
        )
    """)


    cursor.execute("""
    CREATE TABLE IF NOT EXISTS students (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    phone TEXT,
    address TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)



    # Ensure returns table (create simple version if missing)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS returns (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            invoice_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL,
            reason TEXT,
            date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_by INTEGER,
            FOREIGN KEY (invoice_id) REFERENCES invoices(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
            FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE SET NULL
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            supplier_id INTEGER,
            notes TEXT,
            created_by INTEGER,
            created_at TEXT,
            FOREIGN KEY (supplier_id) REFERENCES suppliers(id) ON DELETE SET NULL
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS purchase_order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            purchase_order_id INTEGER NOT NULL,
            product_id INTEGER,
            quantity REAL NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (purchase_order_id) REFERENCES purchase_orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE SET NULL
        )
    """)


    # create customer_fees table (one copy only)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS customer_fees (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        customer_id INTEGER NOT NULL,
        year INTEGER NOT NULL,
        month INTEGER NOT NULL,
        amount REAL NOT NULL DEFAULT 0,
        paid INTEGER NOT NULL DEFAULT 0,
        paid_at TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE(customer_id, year, month),
        FOREIGN KEY(customer_id) REFERENCES customers(id) ON DELETE CASCADE
    )
    """)
    
    # --- Add this near other CREATE TABLE IF NOT EXISTS ... statements (DB init) ---

    cursor.execute("""
    CREATE TABLE IF NOT EXISTS teachers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        phone TEXT,
        address TEXT,
        subject TEXT,
        salary REAL DEFAULT 0,
        hire_date TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """)


    # --- Teacher Salaries ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS teacher_salaries (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher_id INTEGER NOT NULL,
        month TEXT NOT NULL,
        year INTEGER NOT NULL,
        amount REAL DEFAULT 0,
        paid_date TEXT,
        remarks TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (teacher_id) REFERENCES teachers(id)
    )
    """)

    # --- Teacher Attendance ---
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS teacher_attendance (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        teacher_id INTEGER NOT NULL,
        date TEXT NOT NULL,
        status TEXT CHECK(status IN ('Present','Absent','Leave')) DEFAULT 'Present',
        remarks TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (teacher_id) REFERENCES teachers(id)
    )
    """)


def create_settings_table():
    conn = get_db_connection()
    conn.execute('''
        CREATE TABLE IF NOT EXISTS settings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            school_name TEXT,
            school_logo TEXT,
            contact_number TEXT,
            address TEXT,
            current_session TEXT,
            grading_scale TEXT,
            periods_per_day INTEGER,
            term_names TEXT
        )
    ''')
    conn.commit()
    conn.close()

# ----------------------------- SETTINGS HELPER FUNCTIONS -----------------------------

def get_settings():
    """Return school info as a dict."""
    conn = get_db_connection()
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("SELECT * FROM school_info LIMIT 1")
    row = cur.fetchone()
    conn.close()

    if not row:
        return {}

    return dict(row)


def save_school_info(data):
    """Update school_info fields for name, address, phone, etc."""
    conn = get_db_connection()
    cur = conn.cursor()

    now = datetime.utcnow().isoformat(sep=' ', timespec='seconds')
    cur.execute('''
        UPDATE school_info SET
            name = ?,
            address = ?,
            phone = ?,
            email = ?,
            website = ?,
            principal = ?,
            timezone = ?,
            currency_symbol = ?,
            updated_at = ?
        WHERE id = (SELECT id FROM school_info LIMIT 1)
    ''', (
        data.get('name'),
        data.get('address'),
        data.get('phone'),
        data.get('email'),
        data.get('website'),
        data.get('principal'),
        data.get('timezone'),
        data.get('currency_symbol'),
        now
    ))
    conn.commit()
    conn.close()


def save_settings(data):
    """Save other settings such as sessions, grading scale, etc."""
    conn = get_db_connection()
    cur = conn.cursor()
    now = datetime.utcnow().isoformat(sep=' ', timespec='seconds')

    cur.execute('''
        UPDATE school_info SET
            current_session = ?,
            grading_scale = ?,
            periods_per_day = ?,
            term_names = ?,
            updated_at = ?
        WHERE id = (SELECT id FROM school_info LIMIT 1)
    ''', (
        data.get('current_session'),
        data.get('grading_scale'),
        data.get('periods_per_day'),
        data.get('term_names'),
        now
    ))

    conn.commit()
    conn.close()





    # --- Stock Movements Migration (handle old `qty` column -> new schema) ---
    cursor.execute("PRAGMA table_info(stock_movements)")
    sm_cols = [row[1] for row in cursor.fetchall()]

    if sm_cols:
        # table exists; if old 'qty' column present, migrate to change_amount
        if "qty" in sm_cols:
            print("⚠️ Migrating stock_movements (qty → change_amount)...")
            cursor.execute("ALTER TABLE stock_movements RENAME TO stock_movements_old")

            cursor.execute("""
                CREATE TABLE stock_movements (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    product_id INTEGER NOT NULL,
                    change_amount REAL DEFAULT 0,
                    reason TEXT,
                    related_invoice INTEGER,
                    user_id INTEGER,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                    FOREIGN KEY (related_invoice) REFERENCES invoices(id) ON DELETE SET NULL,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                )
            """)

            # copy qty -> change_amount (preserve created_at if present)
            # if old table lacked created_at, SELECT will yield NULL (ok)
            cursor.execute("""
                INSERT INTO stock_movements (id, product_id, change_amount, created_at)
                SELECT id, product_id, qty, created_at FROM stock_movements_old
            """)
            cursor.execute("DROP TABLE stock_movements_old")
            print("✅ stock_movements migrated successfully.")
        else:
            # exists and no qty column → ensure new columns also present
            pass
    else:
        # table doesn't exist → create correct new table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS stock_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id INTEGER NOT NULL,
                change_amount REAL DEFAULT 0,
                reason TEXT,
                related_invoice INTEGER,
                user_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                FOREIGN KEY (related_invoice) REFERENCES invoices(id) ON DELETE SET NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            )
        """)

    # Allowed devices + users
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS allowed_devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hwid TEXT UNIQUE NOT NULL,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT DEFAULT 'user',
            is_admin INTEGER DEFAULT 0
        )
    """)

    # --- AUTO MIGRATIONS / Column Ensurer ---
    # (ensure_column(cursor, table, column, definition) must exist above)

    # Products (extend schema if missing)
    ensure_column(cursor, "products", "code", "TEXT")
    ensure_column(cursor, "products", "sku", "TEXT")
    ensure_column(cursor, "products", "company", "TEXT")
    ensure_column(cursor, "products", "category", "TEXT")
    ensure_column(cursor, "products", "price", "REAL NOT NULL DEFAULT 0")
    ensure_column(cursor, "products", "unit", "TEXT DEFAULT 'pcs'")
    ensure_column(cursor, "products", "stock", "INTEGER NOT NULL DEFAULT 0")
    ensure_column(cursor, "products", "percentage", "REAL DEFAULT 0")
    ensure_column(cursor, "products", "pcs_per_pack", "INTEGER DEFAULT 1")
    # ------------------------
    # Add these lines into init_db() in the AUTO MIGRATIONS block
    # (place near the existing ensure_column(...) calls)
    ensure_column(cursor, "returns", "invoice_item_id", "INTEGER")
    ensure_column(cursor, "returns", "unit_price", "REAL DEFAULT 0")
    ensure_column(cursor, "returns", "line_discount", "REAL DEFAULT 0")
    ensure_column(cursor, "returns", "original_line_total", "REAL DEFAULT 0")
    
    # ------------------------


    # Invoices: add fields used by code (notes, subtotal, tax, discount, payment bookkeeping)
    ensure_column(cursor, "invoices", "notes", "TEXT")
    ensure_column(cursor, "invoices", "subtotal", "REAL DEFAULT 0")
    ensure_column(cursor, "invoices", "tax", "REAL DEFAULT 0")
    ensure_column(cursor, "invoices", "discount", "REAL DEFAULT 0")
    ensure_column(cursor, "invoices", "amount_paid", "REAL DEFAULT 0")
    ensure_column(cursor, "invoices", "balance_due", "REAL DEFAULT 0")
    ensure_column(cursor, "invoices", "payment_type", "TEXT")
    ensure_column(cursor, "invoices", "created_by", "INTEGER")


    # Invoice items: line level discount column
    ensure_column(cursor, "invoice_items", "line_discount", "REAL DEFAULT 0")

    # Returns table: ensure expected columns exist (in case older format differs)
    ensure_column(cursor, "returns", "invoice_id", "INTEGER")
    ensure_column(cursor, "returns", "product_id", "INTEGER")
    ensure_column(cursor, "returns", "quantity", "INTEGER DEFAULT 0")
    ensure_column(cursor, "returns", "reason", "TEXT")
    ensure_column(cursor, "returns", "date", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP")
    ensure_column(cursor, "returns", "created_by", "INTEGER")

    # Stock Movements: ensure new columns exist
    ensure_column(cursor, "stock_movements", "change_amount", "REAL DEFAULT 0")
    ensure_column(cursor, "stock_movements", "reason", "TEXT")
    ensure_column(cursor, "stock_movements", "related_invoice", "INTEGER")
    ensure_column(cursor, "stock_movements", "user_id", "INTEGER")
    ensure_column(cursor, "stock_movements", "created_at", "TIMESTAMP DEFAULT CURRENT_TIMESTAMP")

    db.commit()

    # --- Default admin user ---
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] == 0:
        from werkzeug.security import generate_password_hash
        default_pass = generate_password_hash("admin123")
        cursor.execute(
            "INSERT INTO users (username, password, role, is_admin) VALUES (?, ?, ?, ?)",
            ("admin", default_pass, "admin", 1)
        )
        db.commit()
        print("✅ Default admin user created → username: admin | password: admin123")
    else:
        print("ℹ️ Admin user already exists.")








# ----------------- Configuration -----------------
# wkhtmltopdf path (for PDF export)
PDFKIT_PATH = os.environ.get(
    "WKHTMLTOPDF_PATH",
    r"C:\Program Files\wkhtmltopdf\bin\wkhtmltopdf.exe" if os.name == "nt" else "/usr/bin/wkhtmltopdf"
)
PDFKIT_OPTIONS = {"encoding": "UTF-8", "enable-local-file-access": None}

# Flask core config (DATABASE will be set later after get_database_path is defined)
CSRFProtect(app)
app.secret_key = os.environ.get("FLASK_SECRET", "dev-secret-change-me")
app.config["PDFKIT_PATH"] = PDFKIT_PATH
app.config["PDFKIT_OPTIONS"] = PDFKIT_OPTIONS
app.config["COMPANY_NAME"] = os.environ.get("COMPANY_NAME", "Sawera Book Store")
app.config["COMPANY_ADDRESS"] = os.environ.get("COMPANY_ADDRESS", "52 Liaqat Market Nawabshah")
app.config["COMPANY_PHONE"] = os.environ.get("COMPANY_PHONE", "0308-3227082")

# Setup pdfkit configuration (safe try)
pdfkit_config = None
if pdfkit:
    try:
        pdfkit_config = pdfkit.configuration(wkhtmltopdf=app.config["PDFKIT_PATH"])
    except Exception:
        try:
            pdfkit_config = pdfkit.configuration()
        except Exception:
            pdfkit_config = None
            logger.warning("wkhtmltopdf not configured or not found at %s", app.config["PDFKIT_PATH"])

# -------------------- Utility functions available to routes --------------------
def record_stock_movement(
    product_id: int,
    qty_change: float,
    reason: str,
    related_invoice=None,
    user_id=None,
    do_commit: bool = False,
):
    """
    Insert a stock movement entry.
    - qty_change: +ve for stock in, -ve for stock out
    - do_commit: set True if you want this function to commit immediately;
      otherwise commit once outside (faster for bulk inserts)
    """
    if qty_change is None or float(qty_change) == 0:
        return  # nothing to record

    db = get_db()
    db.execute(
        """
        INSERT INTO stock_movements 
            (product_id, change_amount, reason, related_invoice, user_id, created_at)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            int(product_id),
            float(qty_change),
            reason,
            related_invoice,
            user_id or session.get("user_id"),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        ),
    )
    if do_commit:
        db.commit()
        
def current_user():
    if session.get('user_id'):
        db = get_db()
        return db.execute(
            'SELECT * FROM users WHERE id = ?', 
            (session['user_id'],)
        ).fetchone()
    return None

# Authentication & roles decorators
def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            flash('Please log in first.', 'warning')
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

def role_required(role):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session.get('role') != role:
                flash('Access denied: insufficient permissions.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

def roles_required(*roles):
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if 'role' not in session or session.get('role') not in roles:
                flash('Access denied: insufficient permissions.', 'danger')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return decorated_function
    return decorator

# Create 'verifications' dir now so activation routes can use it later
VERIF_DIR = BASE_PATH / "verifications"
VERIF_DIR.mkdir(parents=True, exist_ok=True)








# ----------------- Database Handling (fixed external path for EXE) -----------------
def get_database_path():
    """
    Use local path near the app file (portable for cloud or local).
    """
    fixed_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(fixed_dir, exist_ok=True)

    db_path = os.path.join(fixed_dir, "database.db")

    if not os.path.exists(db_path):
        try:
            import sqlite3
            conn = sqlite3.connect(db_path)
            conn.close()
            print(f"📦 New database created at {db_path}")
        except Exception as e:
            print(f"⚠️ Could not initialize database: {e}")

    return db_path


# Use everywhere
DATABASE_PATH = get_database_path()
app.config['DATABASE'] = DATABASE_PATH












# ----------------- Helper Functions -----------------
def format_currency(value):
    try:
        return f"{float(value):.2f}"
    except Exception:
        return value

app.jinja_env.filters['money'] = format_currency

def __verify_password(stored_password_value, provided_plain_password):
    if stored_password_value is None:
        return False
    try:
        if stored_password_value.strip().startswith("$2") or stored_password_value.strip().startswith("$2b$"):
            try:
                return bcrypt.checkpw(provided_plain_password.encode("utf-8"), stored_password_value.encode("utf-8"))
            except Exception:
                pass
        try:
            if check_password_hash(stored_password_value, provided_plain_password):
                return True
        except Exception:
            pass
        return stored_password_value == provided_plain_password
    except Exception:
        return False

def make_qr_base64(data_text: str) -> str:
    if not qrcode:
        return ""
    qr = qrcode.QRCode(box_size=4, border=2)
    qr.add_data(data_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def render_pdf_from_template(template_name: str, context: dict):
    html = render_template(template_name, **context)
    if not pdfkit:
        return None, html
    try:
        config = pdfkit_config
        pdf = pdfkit.from_string(html, False, configuration=config, options=app.config['PDFKIT_OPTIONS'])
        return pdf, None
    except Exception as e:
        app.logger.error("PDF generation failed: %s", e)
        return None, html
    
MOBILE_UA_RE = re.compile(r"mobile|iphone|android|iemobile|opera mini", re.I)

def is_mobile_request():
    ua = request.headers.get('User-Agent', '') or ''
    return bool(MOBILE_UA_RE.search(ua))


def render_for_device(template_name, **context):
    """Try mobile template (foo_mobile.html) when UA looks like mobile; fall back to desktop."""
    if is_mobile_request():
        mobile_template = template_name.replace('.html', '_mobile.html')
        try:
            return render_template(mobile_template, **context)
        except TemplateNotFound:
            # fall back to desktop template if mobile one doesn't exist
            pass
    return render_template(template_name, **context)


# ----------------- Helper Functions -----------------
def format_currency(value):
    try:
        return f"{float(value):.2f}"
    except Exception:
        return value

app.jinja_env.filters['money'] = format_currency

def __verify_password(stored_password_value, provided_plain_password):
    if stored_password_value is None:
        return False
    try:
        if stored_password_value.strip().startswith("$2") or stored_password_value.strip().startswith("$2b$"):
            try:
                return bcrypt.checkpw(provided_plain_password.encode("utf-8"), stored_password_value.encode("utf-8"))
            except Exception:
                pass
        try:
            if check_password_hash(stored_password_value, provided_plain_password):
                return True
        except Exception:
            pass
        return stored_password_value == provided_plain_password
    except Exception:
        return False

def make_qr_base64(data_text: str) -> str:
    if not qrcode:
        return ""
    qr = qrcode.QRCode(box_size=4, border=2)
    qr.add_data(data_text)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

def render_pdf_from_template(template_name: str, context: dict):
    html = render_template(template_name, **context)
    if not pdfkit:
        return None, html
    try:
        config = pdfkit_config
        pdf = pdfkit.from_string(html, False, configuration=config, options=app.config['PDFKIT_OPTIONS'])
        return pdf, None
    except Exception as e:
        app.logger.error("PDF generation failed: %s", e)
        return None, html




from jinja2 import TemplateNotFound

def render_mobile_first(template_name, **context):
    """
    Try in this order:
      1) templates/mobile/<template_name>
      2) templates/<basename>_mobile.html  (legacy)
      3) templates/<template_name> (desktop fallback)
    Example: render_mobile_first('index.html', stats=..., current_year=...)
    """
    # template_name e.g. 'index.html'
    mobile_in_folder = f"mobile/{template_name}"
    alt_mobile = template_name.replace('.html', '_mobile.html')

    try:
        return render_template(mobile_in_folder, **context)
    except TemplateNotFound:
        pass

    try:
        return render_template(alt_mobile, **context)
    except TemplateNotFound:
        pass

    # fallback to normal desktop template
    return render_template(template_name, **context)

# ----------------- Auth Routes & small utilities -----------------
@app.route('/init')
def init():
    with app.app_context():
        init_db()
    flash('Database initialized (admin/admin).', 'success')
    return redirect(url_for('login'))


@app.route("/init-admin")
def init_admin():
    db = get_db()
    existing = db.execute("SELECT * FROM users WHERE username = ?", ("admin",)).fetchone()
    if existing:
        return "✅ Admin user already exists."
    hashed_pw = generate_password_hash("admin")
    db.execute("INSERT INTO users (username, password, role) VALUES (?, ?, ?)",
               ("admin", hashed_pw, "admin"))
    db.commit()
    return "✅ Admin user created with username=admin, password=admin"

from flask_login import login_user, logout_user

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '')
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE username = ?", (username,)).fetchone()
        if user and check_password_hash(user['password'], password):
            # Create a SimpleUser object (the one used in load_user)
            user_obj = SimpleUser(user['id'], name=user['username'])
            # Tell Flask-Login the user is logged in
            login_user(user_obj)
            # Keep your existing session values (optional, but keep for backward compatibility)
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['role'] = user['role']
            flash('Logged in successfully.', 'success')
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'danger')
    # GET request (or failed login) — render the login page
    return render_template('login.html', user=current_user)



@app.route('/logout')
def logout():
    logout_user()
    session.clear()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))


@app.cli.command("check-db")
def check_db():
    """Check database tables and columns."""
    db = get_db()
    for row in db.execute("SELECT name, sql FROM sqlite_master WHERE type='table'"):
        print(f"\n📌 Table: {row['name']}\n{row['sql']}")

# ----------------- Activation / Verification Endpoints -----------------
@app.route("/activate")
def activate_page():
    # expects a ?token= UUID param (launcher will open this URL)
    token = request.args.get("token", "")
    if not token:
        return "Missing token", 400
    token_path = VERIF_DIR / token
    status = "pending"
    if token_path.exists():
        status = token_path.read_text().strip()
    return f"""
      <h2>Device Activation</h2>
      <p>Token: <b>{token}</b></p>
      <p>Status: <b>{status}</b></p>
      <p>To activate: send this token to the developer OR run <code>ngrok http 5000</code> and give the developer your public URL so they can visit <code>/verify/{token}</code>.</p>
    """

@app.route("/verify/<token>", methods=["GET"])
def verify_token(token):
    token_path = VERIF_DIR / token
    if not token_path.exists():
        return "Token not found", 404
    token_path.write_text("verified")
    return "Device verified. You can close this page."


# ----------------- Device registration helpers -----------------
import sqlite3, uuid
from flask import abort
from werkzeug.exceptions import HTTPException

def get_device_hwid():
    """Get current machine's hardware ID (basic: MAC address)."""
    return str(uuid.getnode())

def ensure_table_exists(db):
    cur = db.cursor()
    cur.execute("""
        CREATE TABLE IF NOT EXISTS allowed_devices (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            hwid TEXT UNIQUE NOT NULL,
            added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)
    db.commit()

def is_device_registered(db):
    """Return True if this device is in allowed_devices."""
    ensure_table_exists(db)
    hwid = get_device_hwid()
    cur = db.cursor()
    cur.execute("SELECT 1 FROM allowed_devices WHERE hwid=? LIMIT 1", (hwid,))
    return cur.fetchone() is not None

def register_device(db):
    """Add this device to allowed_devices."""
    ensure_table_exists(db)
    hwid = get_device_hwid()
    cur = db.cursor()
    cur.execute("INSERT OR IGNORE INTO allowed_devices (hwid) VALUES (?)", (hwid,))
    db.commit()
    return cur.rowcount > 0

def unregister_device(db):
    """Remove this device from allowed_devices."""
    ensure_table_exists(db)
    hwid = get_device_hwid()
    cur = db.cursor()
    cur.execute("DELETE FROM allowed_devices WHERE hwid=?", (hwid,))
    db.commit()
    return cur.rowcount > 0

# Optional: check on every request
if os.getenv("ONLINE_MODE") != "true":
    @app.before_request
    def check_device_registration():
        db = get_db()
        if not is_device_registered(db):
            abort(403, description="❌ Device not authorized")


# Keep your error handler
@app.errorhandler(Exception)
def handle_exception(e):
    if isinstance(e, HTTPException):
        return e
    logger.exception("Unhandled Exception: %s", e)
    return "An unexpected error occurred. Please check error.log", 500



# End of merged app.py


# Corrected index route (ensure products_count key matches the template)
from datetime import datetime
from flask_login import login_required, current_user

@app.route('/')
@login_required
def index():
    db = get_db()
    # protect against empty tables by defaulting to 0 if None
    stock_count = db.execute('SELECT COUNT(*) FROM products').fetchone()[0] or 0
    customers_count = db.execute('SELECT COUNT(*) FROM customers').fetchone()[0] or 0
    invoices_count = db.execute('SELECT COUNT(*) FROM invoices').fetchone()[0] or 0

    stats = {
        'total_products': stock_count,
        'customers_count': customers_count,
        'invoices_count': invoices_count
    }

    ctx = dict(
        products_count=stock_count,      # <- matches template's {{ products_count }}
        customers_count=customers_count,
        invoices_count=invoices_count,
        recent_invoices=[],   # keep as you had or query latest rows
        stats=stats,
        user=current_user,
        current_year=datetime.now().year
    )

    # Force mobile for testing with ?mobile=1
    if request.args.get('mobile') == '1' or is_mobile_request():
        return render_mobile_first('index.html', **ctx)
        print("SCHOOL INFO:", school_info)
    return render_template('index.html', **ctx)



from datetime import datetime
from flask import render_template
from flask_login import login_required

@app.route('/mobile')
@login_required
def mobile_dashboard():
    # Example: replace with real counts from your database
    db = get_db()
    total_products = db.execute('SELECT COUNT(*) FROM products').fetchone()[0]
    customers_count = db.execute('SELECT COUNT(*) FROM customers').fetchone()[0]
    invoices_count = db.execute('SELECT COUNT(*) FROM invoices').fetchone()[0]

    stats = {
        'total_products': total_products,
        'customers_count': customers_count,
        'invoices_count': invoices_count
    }

    return render_template(
        'index_mobile.html',
        stats=stats,
        current_year=datetime.now().year
    )


# ----------------- Products Routes -----------------
@app.route('/products')
@login_required
def products():
    db = get_db()
    products_list = db.execute('SELECT * FROM products ORDER BY id DESC').fetchall()
    return render_template('products.html', products=products_list, user=current_user)

@app.route('/products/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def add_product():
    db = get_db()
    if request.method == 'POST':
        name = request.form.get('name')
        company = request.form.get('company') or ""
        price = float(request.form.get('price') or 0)
        unit = request.form.get('unit') or 'pcs'
        stock = int(request.form.get('stock') or 0)
        # NEW: pieces per pack (only relevant if unit == 'pack', but we save anyway)
        pcs_per_pack = int(request.form.get('pcs_per_pack') or 1)
        if pcs_per_pack < 1:
            pcs_per_pack = 1

        # SKU: first letter of company + first 3 letters of name
        prefix = (company[:1].upper() if company else '') + name[:3].upper()

        # Find last SKU with this prefix
        last_sku_row = db.execute(
            'SELECT sku FROM products WHERE sku LIKE ? ORDER BY id DESC LIMIT 1',
            (prefix + '%',)
        ).fetchone()
        if last_sku_row and last_sku_row['sku']:
            try:
                last_number = int(last_sku_row['sku'][-3:])
                new_number = last_number + 1
            except Exception:
                new_number = 1
        else:
            new_number = 1

        sku = f"{prefix}{new_number:03d}"

        # Save product (include pcs_per_pack)
        db.execute(
            'INSERT INTO products (sku, code, name, company, price, unit, stock, pcs_per_pack) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
            (sku, sku, name, company, price, unit, stock, pcs_per_pack)
        )
        db.commit()
        flash(f'Product added with SKU {sku}.', 'success')
        return redirect(url_for('products'))

    return render_template('add-product.html', user=current_user, sku="Auto-generated")



@app.route('/products/<int:id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_product(id):
    db = get_db()
    product = db.execute('SELECT * FROM products WHERE id = ?', (id,)).fetchone()
    if not product:
        flash('Product not found', 'danger')
        return redirect(url_for('products'))

    if request.method == 'POST':
        name = request.form.get('name')
        company = request.form.get('company') or ""
        price = float(request.form.get('price', 0))
        unit = request.form.get('unit', 'pcs')
        stock = int(request.form.get('stock') or 0)
        pcs_per_pack = int(request.form.get('pcs_per_pack') or 1)
        if pcs_per_pack < 1:
            pcs_per_pack = 1

        # SKU Prefix logic (company + first 3 letters of name)
        prefix = (company[:1].upper() if company else '') + name[:3].upper()
        last_sku_row = db.execute(
            'SELECT sku FROM products WHERE sku LIKE ? AND id != ? ORDER BY id DESC LIMIT 1',
            (prefix + '%', id)
        ).fetchone()
        if last_sku_row and last_sku_row['sku']:
            try:
                last_number = int(last_sku_row['sku'][-3:])
                new_number = last_number + 1
            except Exception:
                new_number = 1
        else:
            new_number = 1

        sku = f"{prefix}{new_number:03d}"

        db.execute('''
            UPDATE products 
            SET name=?, company=?, sku=?, code=?, price=?, unit=?, stock=?, pcs_per_pack=? 
            WHERE id=?
        ''', (name, company, sku, sku, price, unit, stock, pcs_per_pack, id))
        db.commit()

        flash(f'Product updated successfully with SKU {sku}', 'success')
        return redirect(url_for('products'))

    # Ensure product provides pcs_per_pack default for template
    product = dict(product)
    product.setdefault('pcs_per_pack', 1)
    return render_template('edit-product.html', product=product, user=current_user)

@app.route('/customers/<int:cid>/return', methods=['POST'])
@login_required
def return_product(cid):
    db = get_db()
    product_id = request.form.get('product_id')
    qty        = request.form.get('qty')
    invoice_id = request.form.get('invoice_id')

    try:
        qty = int(qty)
        if qty <= 0:
            flash("Return qty must be greater than 0.", "danger")
            return redirect(url_for('view_customer', cid=cid))

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # Try to find a matching invoice_item to capture unit_price and line_discount
        invoice_item_id = None
        unit_price = 0.0
        line_discount = 0.0
        if invoice_id:
            try:
                ii = db.execute(
                    "SELECT id, price, COALESCE(line_discount,0) AS line_discount FROM invoice_items WHERE invoice_id = ? AND product_id = ? LIMIT 1",
                    (int(invoice_id), int(product_id))
                ).fetchone()
                if ii:
                    invoice_item_id = ii['id']
                    unit_price = float(ii['price'] or 0.0)
                    line_discount = float(ii['line_discount'] or 0.0)
            except Exception:
                pass

        original_line_total = round((unit_price or 0.0) * qty * (1.0 - (line_discount or 0.0)/100.0), 2)

        db.execute(
            "INSERT INTO returns (invoice_id, invoice_item_id, product_id, quantity, date, customer_id, created_by, unit_price, line_discount, original_line_total) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (invoice_id, invoice_item_id, product_id, qty, now_str, cid, session.get('user_id'), unit_price, line_discount, original_line_total)
        )

        db.execute("UPDATE products SET stock = stock + ? WHERE id = ?", (qty, product_id))

        # log stock movement
        record_stock_movement(
            product_id=product_id,
            qty_change=qty,
            reason=f"Customer Return (from customer {cid})",
            related_invoice=invoice_id,
            user_id=session.get('user_id'),
            do_commit=False
        )

        db.commit()
        flash("Return recorded successfully!", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error processing return: {e}", "danger")

    return redirect(url_for('view_customer', cid=cid))




# ----------------- Imports -----------------
from flask import Flask, render_template, request, redirect, url_for, flash, abort
from werkzeug.security import generate_password_hash
import base64, qrcode
from io import BytesIO
import barcode
from barcode.writer import ImageWriter

# ----------------- Products -----------------
@app.route('/products/<int:id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete_product(id):
    db = get_db()
    db.execute('DELETE FROM products WHERE id=?', (id,))
    db.commit()
    flash('Product deleted.', 'info')
    return redirect(url_for('products'))







# --------- Customers helpers & routes (safe version) ---------
from datetime import datetime

def _normalize_phone(phone_raw: str) -> str:
    """Normalize phone number: keep digits and leading + — simple normalization."""
    if not phone_raw:
        return ""
    p = phone_raw.strip()
    normalized = "".join(ch for ch in p if ch.isdigit() or ch == '+')
    return normalized

def _fetch_count_row(row):
    """Normalize fetchone return to int count (works with row-like dict or tuple)."""
    if row is None:
        return 0
    try:
        return int(row['cnt'])
    except Exception:
        try:
            return int(row[0])
        except Exception:
            return 0

def ensure_customer_columns():
    """
    Ensure optional columns exist in the customers table:
      - company_name TEXT
      - created_at TEXT
      - updated_at TEXT
    Runs safely: checks PRAGMA table_info and only adds missing columns.
    Call once at app startup (inside try/except so missing get_db won't break import).
    """
    try:
        db = get_db()
    except Exception:
        # If get_db isn't available at import time, caller can call this later.
        return

    try:
        rows = db.execute("PRAGMA table_info(customers)").fetchall()
        existing = {r['name'] if isinstance(r, dict) else r[1] for r in rows}
    except Exception:
        existing = set()

    def add_column(col_sql):
        try:
            db.execute(f"ALTER TABLE customers ADD COLUMN {col_sql}")
            db.commit()
        except Exception:
            # If ALTER fails (e.g., unsupported engine), just ignore — app will still run.
            pass

    if 'company_name' not in existing:
        add_column("company_name TEXT DEFAULT ''")
    if 'created_at' not in existing:
        add_column("created_at TEXT DEFAULT ''")
    if 'updated_at' not in existing:
        add_column("updated_at TEXT DEFAULT ''")

# Try to ensure at import/startup. If get_db not ready, it's OK.
try:
    ensure_customer_columns()
except Exception:
    pass


@app.route('/customers')
@login_required
def customers():
    db = get_db()
    q = (request.args.get('q') or "").strip()

    if q:
        q_like = f"%{q}%"
        rows = db.execute(
            "SELECT * FROM customers "
            "WHERE name LIKE ? OR company_name LIKE ? OR phone LIKE ? OR address LIKE ? "
            "ORDER BY id DESC",
            (q_like, q_like, q_like, q_like)
        ).fetchall()
    else:
        rows = db.execute("SELECT * FROM customers ORDER BY id DESC").fetchall()

    ctx = dict(
        customers=rows,
        user=current_user,
        current_year=datetime.now().year,
        q=q,
    )

    if request.args.get('mobile') == '1' or is_mobile_request():
        return render_mobile_first('customers.html', **ctx)
    return render_template('customers.html', **ctx)



@app.route('/customers/add', methods=['GET', 'POST'])
@login_required
def add_customer():
    """
    Add a customer. Form fields expected:
      - name (required)
      - company_name (optional)
      - phone (optional)
      - address (optional)
    """
    if request.method == 'POST':
        name = (request.form.get('name') or "").strip()
        company_name = (request.form.get('company_name') or "").strip()
        phone = _normalize_phone(request.form.get('phone') or "")
        address = (request.form.get('address') or "").strip()

        if not name:
            flash('Name is required.', 'warning')
            return redirect(url_for('add_customer'))

        db = get_db()
        dup = db.execute(
            "SELECT id FROM customers WHERE name = ? AND phone = ? LIMIT 1",
            (name, phone)
        ).fetchone()
        if dup:
            flash('A customer with the same name and phone already exists.', 'warning')
            return redirect(url_for('add_customer'))

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            "INSERT INTO customers (name, company_name, phone, address, created_at) VALUES (?, ?, ?, ?, ?)",
            (name, company_name, phone, address, now_str)
        )
        db.commit()
        flash('Customer added.', 'success')
        return redirect(url_for('customers'))

    return render_template('add-customer.html', user=current_user)


@app.route('/customers/<int:cid>/edit', methods=['GET', 'POST'])
@login_required
def edit_customer(cid):
    """
    Edit a customer (name, company_name, phone, address).
    """
    db = get_db()
    cust = db.execute('SELECT * FROM customers WHERE id = ?', (cid,)).fetchone()
    if not cust:
        flash('Customer not found', 'danger')
        return redirect(url_for('customers'))

    if request.method == 'POST':
        name = (request.form.get('name') or "").strip()
        company_name = (request.form.get('company_name') or "").strip()
        phone = _normalize_phone(request.form.get('phone') or "")
        address = (request.form.get('address') or "").strip()

        if not name:
            flash('Name is required.', 'warning')
            return redirect(url_for('edit_customer', cid=cid))

        other = db.execute(
            "SELECT id FROM customers WHERE name = ? AND phone = ? AND id != ? LIMIT 1",
            (name, phone, cid)
        ).fetchone()
        if other:
            flash('Another customer with same name and phone already exists.', 'warning')
            return redirect(url_for('edit_customer', cid=cid))

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        # Update fields and set updated_at (column ensured at startup)
        db.execute(
            "UPDATE customers SET name = ?, company_name = ?, phone = ?, address = ?, updated_at = ? WHERE id = ?",
            (name, company_name, phone, address, now_str, cid)
        )

        db.commit()
        flash('Customer updated.', 'success')
        return redirect(url_for('customers'))

    return render_template('edit-customer.html', customer=cust, user=current_user)


@app.route('/customers/delete/<int:cid>', methods=['POST'])
@login_required
def delete_customer(cid):
    """
    Delete a customer if there are no related invoice/payment/return records.
    """
    db = get_db()
    cust = db.execute('SELECT * FROM customers WHERE id = ?', (cid,)).fetchone()
    if not cust:
        flash('Customer not found', 'danger')
        return redirect(url_for('customers'))

    inv_count_row = db.execute('SELECT COUNT(*) AS cnt FROM invoices WHERE customer_id = ?', (cid,)).fetchone()
    pay_count_row = db.execute('SELECT COUNT(*) AS cnt FROM payments WHERE customer_id = ?', (cid,)).fetchone()
    ret_count_row = db.execute('SELECT COUNT(*) AS cnt FROM returns WHERE customer_id = ?', (cid,)).fetchone()

    inv_count = _fetch_count_row(inv_count_row)
    pay_count = _fetch_count_row(pay_count_row)
    ret_count = _fetch_count_row(ret_count_row)

    if inv_count > 0 or pay_count > 0 or ret_count > 0:
        msg = "Cannot delete customer: related records exist."
        details = []
        if inv_count: details.append(f"{inv_count} invoice(s)")
        if pay_count: details.append(f"{pay_count} payment(s)")
        if ret_count: details.append(f"{ret_count} return(s)")
        flash(f"{msg} ({', '.join(details)}) — remove or reassign these first.", "warning")
        return redirect(url_for('customers'))

    db.execute('DELETE FROM customers WHERE id = ?', (cid,))
    db.commit()
    flash('Customer deleted.', 'success')
    return redirect(url_for('customers'))


@app.route('/customers/<int:cid>', methods=['GET', 'POST'])
@login_required
def view_customer(cid):
    """
    View a single customer with invoices, payments, products bought, and ability to record a payment.
    """
    db = get_db()
    cust = db.execute('SELECT * FROM customers WHERE id = ?', (cid,)).fetchone()
    if not cust:
        flash('Customer not found', 'danger')
        return redirect(url_for('customers'))

    # POST to record payment (keeps original logic)
    if request.method == 'POST':
        amount_raw = request.form.get('amount')
        invoice_id = request.form.get('invoice_id')
        try:
            amount = float(amount_raw)
            if amount <= 0:
                flash('Payment amount must be greater than 0.', 'danger')
            else:
                now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                if invoice_id == "cash" or not invoice_id:
                    db.execute(
                        'INSERT INTO payments (invoice_id, customer_id, amount, date) VALUES (?, ?, ?, ?)',
                        (None, cid, amount, now_str)
                    )
                else:
                    inv_row = db.execute('SELECT id, total FROM invoices WHERE id = ? AND customer_id = ?', (invoice_id, cid)).fetchone()
                    if not inv_row:
                        flash('Invoice not found for this customer.', 'danger')
                        return redirect(url_for('view_customer', cid=cid))

                    db.execute(
                        'INSERT INTO payments (invoice_id, customer_id, amount, date) VALUES (?, ?, ?, ?)',
                        (invoice_id, cid, amount, now_str)
                    )

                    paid_row = db.execute(
                        'SELECT IFNULL(SUM(amount), 0) as paid_sum FROM payments WHERE invoice_id = ?',
                        (invoice_id,)
                    ).fetchone()
                    paid_sum = paid_row['paid_sum'] if isinstance(paid_row, dict) else paid_row[0]

                    inv_total = float(inv_row['total'] if isinstance(inv_row, dict) else inv_row[1] or 0)
                    new_balance = inv_total - (paid_sum or 0)
                    db.execute(
                        'UPDATE invoices SET amount_paid = ?, balance_due = ? WHERE id = ?',
                        (paid_sum or 0.0, new_balance, invoice_id)
                    )

                db.commit()
                flash(f'Payment of {amount:.2f} recorded successfully!', 'success')
        except ValueError:
            flash('Invalid payment amount — must be a number.', 'danger')
        except Exception as e:
            current_app.logger.exception("Error recording payment")
            flash(f'Error recording payment: {e}', 'danger')

        return redirect(url_for('view_customer', cid=cid))

    # Invoice filter and totals (keeps original logic)
    payment_filter = request.args.get('payment_type', 'all').lower()
    if payment_filter == 'cash':
        invoices = db.execute(
            "SELECT * FROM invoices WHERE customer_id = ? AND LOWER(payment_type) = 'cash' ORDER BY date DESC",
            (cid,)
        ).fetchall()
    elif payment_filter == 'credit':
        invoices = db.execute(
            "SELECT * FROM invoices WHERE customer_id = ? AND LOWER(payment_type) = 'credit' ORDER BY date DESC",
            (cid,)
        ).fetchall()
    else:
        invoices = db.execute(
            "SELECT * FROM invoices WHERE customer_id = ? ORDER BY date DESC",
            (cid,)
        ).fetchall()

    total_invoices_row = db.execute(
        "SELECT IFNULL(SUM(total), 0) as total FROM invoices WHERE customer_id = ?",
        (cid,)
    ).fetchone()
    total_invoices = total_invoices_row['total'] if isinstance(total_invoices_row, dict) else total_invoices_row[0]

    paid_from_invoices_row = db.execute(
        "SELECT IFNULL(SUM(amount_paid),0) as paid_sum FROM invoices WHERE customer_id = ?",
        (cid,)
    ).fetchone()
    paid_from_invoices = paid_from_invoices_row['paid_sum'] if isinstance(paid_from_invoices_row, dict) else paid_from_invoices_row[0]

    cash_payments_row = db.execute(
        "SELECT IFNULL(SUM(amount),0) as total FROM payments WHERE invoice_id IS NULL AND customer_id = ?",
        (cid,)
    ).fetchone()
    cash_payments_for_customer = cash_payments_row['total'] if isinstance(cash_payments_row, dict) else cash_payments_row[0]

    total_paid = (paid_from_invoices or 0) + (cash_payments_for_customer or 0)
    remaining_balance = (total_invoices or 0) - total_paid

    payments = db.execute("""
        SELECT 
            i.invoice_number AS label,
            i.amount_paid AS total_paid,
            (
                SELECT MAX(p.date) FROM payments p WHERE p.invoice_id = i.id
            ) AS last_payment_date
        FROM invoices i
        WHERE i.customer_id = ?

        UNION ALL

        SELECT 
            'Cash Payment' AS label,
            SUM(p.amount) AS total_paid,
            MAX(p.date) AS last_payment_date
        FROM payments p
        WHERE p.invoice_id IS NULL AND p.customer_id = ?
        GROUP BY p.customer_id
        ORDER BY last_payment_date DESC
    """, (cid, cid)).fetchall()

    products_bought = db.execute("""
        SELECT 
            p.id,
            p.name,
            IFNULL(SUM(ii.quantity), 0) AS total_qty,
            IFNULL(SUM(r.quantity), 0) AS returned_qty,
            (IFNULL(SUM(ii.quantity), 0) - IFNULL(SUM(r.quantity), 0)) AS net_qty
        FROM products p
        JOIN invoice_items ii ON ii.product_id = p.id
        JOIN invoices i ON ii.invoice_id = i.id
        LEFT JOIN returns r 
            ON r.product_id = p.id 
           AND (
                r.invoice_id = ii.invoice_id
                OR r.customer_id = i.customer_id
           )
        WHERE i.customer_id = ?
        GROUP BY p.id, p.name
        HAVING net_qty > 0
        ORDER BY p.name
    """, (cid,)).fetchall()

    return render_template(
        "view_customer.html",
        customer=cust,
        invoices=invoices,
        payments=payments,
        products_bought=products_bought,
        total_invoices=total_invoices,
        total_paid=total_paid,
        remaining_balance=remaining_balance,
        user=current_user
    )
# --------- end customers block ----------










# ----------------- Invoices -----------------
from flask import request, abort
import base64, qrcode
from io import BytesIO

# ----------------- Helper: QR code generator -----------------
def make_qr_base64(data: str) -> str:
    """Generate a base64-encoded PNG QR code from a string."""
    img = qrcode.make(data)
    buf = BytesIO()
    img.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")

# ---------- Invoice Number Helper ----------
from datetime import datetime

def next_invoice_number():
    """
    Returns the next invoice number for the current year in the form: INV-YYYY-N
    Starts at 1001 each year. Robust to malformed historical invoice numbers.
    """
    db = get_db()
    year = datetime.now().year

    # Only look at this year's invoices
    rows = db.execute(
        "SELECT invoice_number FROM invoices WHERE invoice_number LIKE ?",
        (f"INV-{year}-%",)
    ).fetchall()

    max_num = 1000  # so next will be 1001
    for r in rows:
        inv = r["invoice_number"] if isinstance(r, dict) else r[0]
        # Expected: INV-YYYY-N
        parts = str(inv).strip().split('-')
        if len(parts) != 3:
            continue
        if parts[0] != "INV":
            continue
        try:
            y = int(parts[1])
            n = int(parts[2])
        except Exception:
            continue
        if y == year and n > max_num:
            max_num = n

    return f"INV-{year}-{max_num + 1}"




from flask import request, make_response, flash, redirect, url_for, render_template, session
from datetime import datetime

# ----------------- Create Invoice -----------------
@app.route('/invoices/create', methods=['GET', 'POST'])
@login_required
def create_invoice():
    db = get_db()
    customers = db.execute('SELECT * FROM customers ORDER BY name').fetchall()
    products  = db.execute('SELECT * FROM products ORDER BY name').fetchall()
    companies = [r[0] for r in db.execute('SELECT DISTINCT company FROM products WHERE company IS NOT NULL ORDER BY company').fetchall()]
    next_invoice_no = next_invoice_number()

    # --- Default customer ---
    default_customer_id = request.cookies.get('last_customer_id')
    if default_customer_id:
        default_customer_id = int(default_customer_id)
    elif customers:
        default_customer_id = customers[0]['id']
    else:
        default_customer_id = None

    if request.method == 'POST':
        raw_customer = request.form.get('customer_id')
        customer_id = int(raw_customer) if raw_customer else None

        date_str      = request.form.get('date') or datetime.now().strftime('%Y-%m-%d')
        notes         = request.form.get('notes', '').strip()
        action        = request.form.get('action')
        payment_type  = request.form.get('payment_type') or "Cash"
        tax_pct       = float(request.form.get('tax') or 0)

        # --- Prepare invoice items ---
        items, subtotal = [], 0.0
        idx = 0
        while True:
            pid = request.form.get(f'items-{idx}-product_id')
            company = request.form.get(f'items-{idx}-company')  # 👈 new field
            if pid is None:
                break
            try:
                qty          = float(request.form.get(f'items-{idx}-qty') or 0)
                unit         = request.form.get(f'items-{idx}-unit') or 'pcs'
                price        = float(request.form.get(f'items-{idx}-price') or 0)
                discount_pct = float(request.form.get(f'items-{idx}-discount') or 0)
                pid_i        = int(pid)
            except Exception:
                idx += 1
                continue

            prod_row = db.execute('SELECT pcs_per_pack FROM products WHERE id=?', (pid_i,)).fetchone()
            pcs_per_pack = prod_row['pcs_per_pack'] if prod_row else 1
            if unit == 'dozens':
                qty *= 12
            elif unit == 'pack':
                qty *= pcs_per_pack

            discount_pct = max(0, min(discount_pct, 100))
            if qty > 0:
                line_total = round(qty * price * (1 - discount_pct / 100), 2)
                items.append({
                    'product_id': pid_i,
                    'company': company,      # 👈 save company too
                    'quantity': qty,
                    'price': price,
                    'discount_pct': discount_pct,
                    'line_total': line_total,
                    'unit': unit
                })
                subtotal += line_total
            idx += 1

        if not items:
            flash('Add at least one line item.', 'warning')
            return render_template('create-invoice.html', customers=customers,
                                   products=products, companies=companies,
                                   next_invoice_no=next_invoice_no,
                                   now=datetime.now(), user=current_user,
                                   default_customer_id=default_customer_id)

        # --- Totals ---
        tax_amount = round(subtotal * tax_pct / 100, 2)
        discount_amount = float(request.form.get('discount') or 0)
        total = round(subtotal + tax_amount - discount_amount, 2)
        amount_paid = float(request.form.get('amount_paid') or 0)
        balance_due = round(total - amount_paid, 2)

        # --- Validate payment/customer ---
        if amount_paid > 0 and not customer_id:
            flash("❌ Cannot record payment without selecting a customer.", "danger")
            return render_template('create-invoice.html', customers=customers,
                                   products=products, companies=companies,
                                   next_invoice_no=next_invoice_no,
                                   now=datetime.now(), user=current_user,
                                   default_customer_id=default_customer_id)

        # --- Insert invoice ---
        cur = db.cursor()
        cur.execute('''
            INSERT INTO invoices
            (invoice_number, date, customer_id, notes, subtotal, tax, discount, total, amount_paid, balance_due, payment_type, created_by)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (next_invoice_no, date_str,
            customer_id,
            notes, subtotal, tax_amount, discount_amount, total,
            amount_paid, balance_due, payment_type, session.get("user_id")))

        invoice_id = cur.lastrowid

        # --- Insert invoice items & deduct stock ---
        deduct_stock_for_invoice(invoice_id, items)
        for item in items:
            cur.execute('''
                INSERT INTO invoice_items (invoice_id, product_id, quantity, price, line_discount)
                VALUES (?, ?, ?, ?, ?)
            ''', (invoice_id, item['product_id'], item['quantity'], item['price'], item['discount_pct']))
            # 👆 if you want to also save company, add a `company` column in invoice_items

        # --- Record payment if any ---
        if amount_paid > 0:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO payments (customer_id, invoice_id, amount, method, date) VALUES (?, ?, ?, ?, ?)",
                (customer_id, invoice_id, amount_paid, payment_type, now_str)
            )

        db.commit()
        flash(f'Invoice {next_invoice_no} created.', 'success')

        response = make_response(
            redirect(
                url_for('invoice_print', invoice_id=invoice_id, layout='thermal') if action=="save_print"
                else url_for('view_invoice', invoice_id=invoice_id)
            )
        )
        if customer_id is not None:
            response.set_cookie('last_customer_id', str(customer_id), max_age=30*24*60*60)
        return response

    return render_template('create-invoice.html', customers=customers,
                           products=products, companies=companies,
                           next_invoice_no=next_invoice_no,
                           now=datetime.now(), user=current_user,
                           default_customer_id=default_customer_id)



# ----------------- Edit Invoice -----------------
@app.route('/invoices/edit/<int:invoice_id>', methods=['GET', 'POST'])
@login_required
def edit_invoice(invoice_id):
    db = get_db()
    customers = db.execute('SELECT * FROM customers ORDER BY name').fetchall()
    products  = db.execute('SELECT * FROM products ORDER BY name').fetchall()

    invoice = db.execute('SELECT * FROM invoices WHERE id=?', (invoice_id,)).fetchone()
    if not invoice:
        flash('Invoice not found.', 'danger')
        return redirect(url_for('invoices'))

    items = db.execute('SELECT * FROM invoice_items WHERE invoice_id=?', (invoice_id,)).fetchall()

    try:
        invoice_date = datetime.strptime(invoice['date'], "%Y-%m-%d").date() if invoice['date'] else datetime.today().date()
    except Exception:
        invoice_date = datetime.today().date()

    if request.method == 'POST':
        raw_customer = request.form.get('customer_id')
        customer_id  = int(raw_customer) if raw_customer else None
        date_str     = request.form.get('date') or datetime.now().strftime('%Y-%m-%d')
        notes        = request.form.get('notes', '').strip()
        action       = request.form.get('action')
        payment_type = request.form.get('payment_type') or 'Cash'

        new_items, subtotal = [], 0.0
        idx = 0
        while True:
            pid = request.form.get(f'items-{idx}-product_id')
            if pid is None:
                break
            try:
                qty      = float(request.form.get(f'items-{idx}-qty') or 0)
                unit     = request.form.get(f'items-{idx}-unit') or 'pcs'
                price    = float(request.form.get(f'items-{idx}-price') or 0)
                discount_pct = float(request.form.get(f'items-{idx}-discount') or 0)
                pid_i    = int(pid)
            except Exception:
                idx += 1
                continue

            prod_row = db.execute('SELECT pcs_per_pack FROM products WHERE id=?', (pid_i,)).fetchone()
            pcs_per_pack = prod_row['pcs_per_pack'] if prod_row and 'pcs_per_pack' in prod_row.keys() else 1

            if unit == 'dozens':
                qty *= 12
            elif unit == 'pack':
                qty *= pcs_per_pack

            discount_pct = max(0, min(discount_pct, 100))
            if qty > 0:
                line_total = round(qty * price * (1 - discount_pct / 100), 2)
                new_items.append((pid_i, qty, price, discount_pct, line_total))
                subtotal += line_total
            idx += 1

        if not new_items:
            flash('Add at least one line item.', 'warning')
            return render_template('edit-invoice.html',
                                   customers=customers, products=products,
                                   invoice=invoice, items=items,
                                   invoice_date=invoice_date,
                                   user=current_user)

        tax_pct = float(request.form.get('tax') or 0)
        tax_amount = round(subtotal * tax_pct / 100, 2)
        total = round(subtotal + tax_amount, 2)
        amount_paid = float(request.form.get('amount_paid') or 0)
        balance_due = total - amount_paid

        # --- Validate payment/customer ---
        if amount_paid > 0 and not customer_id:
            flash("❌ Cannot record payment without selecting a customer.", "danger")
            return render_template('edit-invoice.html',
                                   customers=customers, products=products,
                                   invoice=invoice, items=items,
                                   invoice_date=invoice_date,
                                   user=current_user)

        cur = db.cursor()
        # Update invoice header
        cur.execute('''
            UPDATE invoices
            SET date=?, customer_id=?, notes=?, subtotal=?, tax=?, discount=?, total=?, amount_paid=?, balance_due=?, payment_type=?
            WHERE id=?
        ''', (date_str, customer_id, notes, subtotal, tax_pct, 0.0, total, amount_paid, balance_due, payment_type, invoice_id))

        # --- 1) Restore previous invoice items back to stock (undo previous sale) ---
        prev_items = db.execute('SELECT product_id, quantity FROM invoice_items WHERE invoice_id = ?', (invoice_id,)).fetchall()
        for it in prev_items:
            # 'it' could be a Row or tuple depending on sqlite setup
            try:
                pid_prev = it['product_id']
                qty_prev = it['quantity']
            except Exception:
                pid_prev = it[0]
                qty_prev = it[1]

            if qty_prev and qty_prev > 0:
                # add the previously deducted qty back to product stock
                cur.execute('UPDATE products SET stock = stock + ? WHERE id = ?', (qty_prev, pid_prev))
                # record a stock movement (optional but helpful)
                cur.execute("""
                    INSERT INTO stock_movements (product_id, change_amount, reason, related_invoice, user_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    pid_prev,
                    qty_prev,
                    "Invoice Edit - Restore previous items",
                    invoice_id,
                    session.get("user_id"),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))

        # --- 2) Remove old invoice items (safe now that stock restored) ---
        cur.execute('DELETE FROM invoice_items WHERE invoice_id=?', (invoice_id,))

        # --- 3) Insert the new items and deduct stock for the new quantities ---
        for pid_i, qty, price, discount_pct, line_total in new_items:
            cur.execute('''
                INSERT INTO invoice_items (invoice_id, product_id, quantity, price, line_discount)
                VALUES (?, ?, ?, ?, ?)
            ''', (invoice_id, pid_i, qty, price, discount_pct))

            if qty and qty > 0:
                # subtract the newly saved qty from stock
                cur.execute('UPDATE products SET stock = stock - ? WHERE id = ?', (qty, pid_i))
                # log the movement as a negative change
                cur.execute("""
                    INSERT INTO stock_movements (product_id, change_amount, reason, related_invoice, user_id, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                """, (
                    pid_i,
                    -qty,
                    "Invoice Edit - Sale",
                    invoice_id,
                    session.get("user_id"),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))

        # --- 4) Payments: remove old payments, insert new payment if any ---
        cur.execute('DELETE FROM payments WHERE invoice_id=?', (invoice_id,))
        if amount_paid > 0:
            now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            cur.execute(
                "INSERT INTO payments (customer_id, invoice_id, amount, method, date) VALUES (?, ?, ?, ?, ?)",
                (customer_id, invoice_id, amount_paid, payment_type, now_str)
            )

        db.commit()

        flash(f"Invoice {invoice['invoice_number']} updated.", "success")
        if action == "save_print":
            return redirect(url_for("invoice_print", invoice_id=invoice_id, layout='thermal'))
        return redirect(url_for("view_invoice", invoice_id=invoice_id))

    # GET (or fallthrough) - show edit form
    return render_template('edit-invoice.html',
                           customers=customers, products=products,
                           invoice=invoice, items=items,
                           invoice_date=invoice_date,
                           user=current_user)



# ----------------- List Invoices -----------------
@app.route('/invoices')
@login_required
def invoices():
    db = get_db()

    q = request.args.get('q', '').strip()
    date_from = request.args.get('from', '').strip()
    date_to = request.args.get('to', '').strip()
    page = int(request.args.get('page', 1))
    per_page = 20

    sql = """
        SELECT invoices.id, invoices.invoice_number, invoices.date,
               invoices.total, invoices.payment_type,
               invoices.amount_paid, invoices.balance_due,
               customers.name AS customer_name,
               users.username AS created_by_name   -- 👈 alias for username
        FROM invoices
        LEFT JOIN customers ON invoices.customer_id = customers.id
        LEFT JOIN users ON invoices.created_by = users.id
        WHERE 1=1
    """
    params = []

    if q:
        sql += " AND (invoices.invoice_number LIKE ? OR customers.name LIKE ?)"
        params.extend([f"%{q}%", f"%{q}%"])
    if date_from:
        sql += " AND date(invoices.date) >= date(?)"
        params.append(date_from)
    if date_to:
        sql += " AND date(invoices.date) <= date(?)"
        params.append(date_to)

    count_sql = f"SELECT COUNT(*) FROM ({sql})"
    total_count = db.execute(count_sql, params).fetchone()[0]
    pages = (total_count // per_page) + (1 if total_count % per_page else 0)

    offset = (page - 1) * per_page
    # ✅ Sort by invoice ID so the newest invoice shows first
    sql += " ORDER BY invoices.id DESC LIMIT ? OFFSET ?"
    params.extend([per_page, offset])

    rows = db.execute(sql, params).fetchall()
    return render_template(
        'invoices.html',
        invoices=rows,
        page=page,
        pages=pages,
        user=current_user
    )



# ----------------- Print Invoice -----------------
@app.route('/invoice/<int:invoice_id>/print/<string:layout>')
@login_required
def invoice_print(invoice_id, layout):
    db = get_db()
    invoice = db.execute("""
        SELECT i.*, 
               c.name AS customer_name, 
               c.phone AS customer_phone, 
               u.username AS created_by_name   -- 👈 alias
        FROM invoices i
        LEFT JOIN customers c ON c.id = i.customer_id
        LEFT JOIN users u ON i.created_by = u.id
        WHERE i.id = ?
    """, (invoice_id,)).fetchone()

    if not invoice:
        flash("Invoice not found.", "danger")
        return redirect(url_for("invoices"))

    items = db.execute("""
        SELECT ii.quantity,
            ii.price AS unit_price,
            COALESCE(ii.line_discount,0) AS discount_pct,
            p.name AS product_name,
            p.company AS company_name,   -- 👈 NEW
            COALESCE(p.unit,'pcs') AS unit,
            (ii.quantity * ii.price * (1.0 - COALESCE(ii.line_discount,0)/100.0)) AS amount
        FROM invoice_items ii
        JOIN products p ON p.id = ii.product_id
        WHERE ii.invoice_id=?
        ORDER BY ii.id
    """, (invoice_id,)).fetchall()


    html = render_template(f"prints/invoice_{layout}.html", invoice=invoice, items=items)

    if not pdfkit:
        return html

    pdf = pdfkit.from_string(html, False, configuration=config)
    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    return response


# ----------------- View Invoice -----------------
@app.route('/invoice/<int:invoice_id>', methods=['GET', 'POST'])
@login_required
def view_invoice(invoice_id):
    db = get_db()

    invoice = db.execute("""
        SELECT i.*, 
               c.name AS customer_name, 
               c.phone AS customer_phone, 
               u.username AS created_by_name   -- 👈 alias
        FROM invoices i
        LEFT JOIN customers c ON c.id = i.customer_id
        LEFT JOIN users u ON i.created_by = u.id
        WHERE i.id = ?
    """, (invoice_id,)).fetchone()

    if not invoice:
        flash("Invoice not found.", "danger")
        return redirect(url_for("invoices"))

    if request.method == 'POST':
        try:
            amount = float(request.form.get('amount') or 0)
        except Exception:
            amount = 0.0

        if amount <= 0:
            flash("Payment amount must be greater than 0.", "danger")
            return redirect(url_for('view_invoice', invoice_id=invoice_id))

        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        db.execute(
            'INSERT INTO payments (invoice_id, amount, date) VALUES (?, ?, ?)',
            (invoice_id, amount, now_str)
        )

        paid_sum_row = db.execute(
            'SELECT IFNULL(SUM(amount),0) as paid_sum FROM payments WHERE invoice_id=?',
            (invoice_id,)
        ).fetchone()
        paid_sum = paid_sum_row['paid_sum'] if paid_sum_row else 0.0
        new_balance = invoice['total'] - paid_sum
        db.execute(
            'UPDATE invoices SET amount_paid=?, balance_due=? WHERE id=?',
            (paid_sum, new_balance, invoice_id)
        )
        db.commit()

        flash(f"Payment of {amount:.2f} recorded.", 'success')
        return redirect(url_for('view_invoice', invoice_id=invoice_id))

    items = db.execute("""
        SELECT ii.quantity,
            ii.price AS unit_price,
            COALESCE(ii.line_discount,0) AS discount_pct,
            p.name AS product_name,
            p.company AS company_name,   -- 👈 new
            COALESCE(p.unit,'pcs') AS unit,
            (ii.quantity * ii.price * (1.0 - COALESCE(ii.line_discount,0)/100.0)) AS amount
        FROM invoice_items ii
        JOIN products p ON p.id = ii.product_id
        WHERE ii.invoice_id=?
        ORDER BY ii.id

    """, (invoice_id,)).fetchall()

    payments = db.execute("""
        SELECT id, amount, date, NULL AS notes
        FROM payments
        WHERE invoice_id=?
        ORDER BY date DESC
    """, (invoice_id,)).fetchall()

    return render_template(
        'view_invoice.html',
        invoice=invoice,
        items=items,
        payments=payments,
        user=current_user
    )



# ----------------- Export Invoice -----------------
@app.route('/invoice/<int:invoice_id>/export/<string:fmt>')
@login_required
def invoice_export(invoice_id, fmt):
    layout = fmt if fmt in ['a4', 'thermal'] else 'thermal'
    response = invoice_print(invoice_id, layout)

    # filename
    db = get_db()
    invoice = db.execute(
        "SELECT invoice_number, date FROM invoices WHERE id=?",
        (invoice_id,)
    ).fetchone()

    if invoice:
        filename = f"Invoice_{invoice['invoice_number']}_{invoice['date']}.pdf"
    else:
        filename = f"invoice_{invoice_id}.pdf"

    response.headers['Content-Disposition'] = f'attachment; filename="{filename}"'
    return response




# ----------------- Delete Invoice -----------------
@app.route('/invoices/<int:invoice_id>/delete', methods=['POST'])
@login_required
@role_required('admin')
def delete_invoice(invoice_id):
    db = get_db()
    cur = db.cursor()

    # Fetch items to restore stock
    items = cur.execute('SELECT product_id, quantity FROM invoice_items WHERE invoice_id = ?', (invoice_id,)).fetchall()
    for item in items:
        pid = item['product_id'] if isinstance(item, dict) else item[0]
        qty = item['quantity'] if isinstance(item, dict) else item[1]
        # Restore stock
        cur.execute('UPDATE products SET stock = stock + ? WHERE id=?', (qty, pid))
        # Optional: record stock movement
        record_stock_movement(product_id=pid, qty_change=qty, reason="Invoice Deleted", related_invoice=invoice_id, do_commit=False)

    # Delete invoice items
    cur.execute('DELETE FROM invoice_items WHERE invoice_id = ?', (invoice_id,))
    # Delete payments
    cur.execute('DELETE FROM payments WHERE invoice_id = ?', (invoice_id,))
    # Delete invoice
    cur.execute('DELETE FROM invoices WHERE id = ?', (invoice_id,))

    db.commit()
    flash('Invoice and all related records deleted. Stock restored.', 'info')
    return redirect(url_for('invoices'))




from datetime import datetime


# ----------------- Stock Movements -----------------
@app.route("/stock_movements")
@login_required
def stock_movements():
    db = get_db()
    product_query = request.args.get("product", "").strip()
    date_from = request.args.get("from", "").strip()
    date_to = request.args.get("to", "").strip()

    sql = """
        SELECT sm.id,
               sm.change_amount,
               sm.reason,
               sm.created_at,
               p.sku AS sku,
               p.code AS product_code,
               p.name AS product_name,
               u.username AS user_name
        FROM stock_movements sm
        LEFT JOIN products p ON sm.product_id = p.id
        LEFT JOIN users u ON sm.user_id = u.id
        WHERE 1=1
    """
    params = []

    if product_query:
        sql += " AND (p.name LIKE ? OR p.sku LIKE ? OR p.code LIKE ?)"
        params.extend([f"%{product_query}%", f"%{product_query}%", f"%{product_query}%"])

    if date_from:
        sql += " AND sm.created_at >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND sm.created_at <= ?"
        params.append(date_to)

    sql += " ORDER BY sm.created_at DESC"

    movements = db.execute(sql, params).fetchall()

    return render_template(
        "stock_movements.html",
        movements=movements,
        product_query=product_query,
        date_from=date_from,
        date_to=date_to,
    )

@app.route('/stock_movements/delete/<int:movement_id>', methods=['POST'])
@login_required
def delete_stock_movement(movement_id):
    db = get_db()
    db.execute('DELETE FROM stock_movements WHERE id = ?', (movement_id,))
    db.commit()
    flash('Stock movement deleted successfully!', 'success')
    return redirect(url_for('stock_movements'))


@app.route("/stock_balance")
@login_required
def stock_balance():
    db = get_db()
    product_query = request.args.get("product", "").strip()
    company_query = request.args.get("company", "").strip()   # 👈 NEW
    period = request.args.get("period", "monthly")
    start_date = request.args.get("start_date", "")
    end_date = request.args.get("end_date", "")

    # --- Helper: resolve date range ---
    def _get_date_range(period, start_s, end_s):
        today = date.today()
        if period == "weekly":
            return (today - timedelta(days=6)).isoformat(), today.isoformat()
        elif period == "monthly":
            return today.replace(day=1).isoformat(), today.isoformat()
        elif period == "6months":
            end_d = today
            month = today.month - 5
            year = today.year
            while month <= 0:
                month += 12
                year -= 1
            return date(year, month, 1).isoformat(), end_d.isoformat()
        elif period == "annual":
            return date(today.year, 1, 1).isoformat(), today.isoformat()
        elif period == "custom" and start_s and end_s:
            try:
                return (
                    datetime.strptime(start_s, "%Y-%m-%d").date().isoformat(),
                    datetime.strptime(end_s, "%Y-%m-%d").date().isoformat(),
                )
            except Exception:
                pass
        # fallback: last 30 days
        return (today - timedelta(days=29)).isoformat(), today.isoformat()

    start_iso, end_iso = _get_date_range(period, start_date, end_date)

    # --- Detect invoice_items + invoices columns dynamically ---
    try:
        invoice_items_cols = [r[1].lower() for r in db.execute("PRAGMA table_info(invoice_items)").fetchall()]
        invoices_cols = [r[1].lower() for r in db.execute("PRAGMA table_info(invoices)").fetchall()]
    except Exception:
        invoice_items_cols, invoices_cols = [], []

    qty_col = next((c for c in ("quantity", "qty", "q", "count") if c in invoice_items_cols), None)
    price_col = next((c for c in ("unit_price", "price", "rate", "amount", "sell_price") if c in invoice_items_cols), None)
    invoice_date_col = next((c for c in ("date", "invoice_date", "created_at", "created", "timestamp") if c in invoices_cols), None)

    # --- Build SQL ---
    if qty_col and invoice_date_col:
        sql = """
        SELECT
            p.id,
            p.sku,
            p.code AS product_code,
            p.name,
            p.company,
            p.price,
            IFNULL(p.stock, 0) AS balance,
            p.unit,
            IFNULL(p.percentage, 0) AS percentage,
            COALESCE(inv_sold.sold_qty, 0) AS total_qty,
            COALESCE(ret_sum.returned_qty, 0) AS returned_qty,
            (COALESCE(inv_sold.sold_qty, 0) - COALESCE(ret_sum.returned_qty, 0)) AS qty_sold,
            (COALESCE(inv_sold.sold_qty, 0) - COALESCE(ret_sum.returned_qty, 0)) * p.price AS total_sales,
            (SELECT sm.change_amount FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_change,
            (SELECT sm.reason FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_reason,
            (SELECT sm.created_at FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_updated
        FROM products p
        LEFT JOIN (
            SELECT ii.product_id,
                   SUM(ii.quantity) AS sold_qty,
                   SUM(ii.quantity * COALESCE(ii.price, 0.0)) AS sold_value
            FROM invoice_items ii
            JOIN invoices i ON i.id = ii.invoice_id
            GROUP BY ii.product_id
        ) inv_sold ON inv_sold.product_id = p.id
        LEFT JOIN (
            SELECT r.product_id,
                   SUM(r.quantity) AS returned_qty,
                   SUM(r.quantity * COALESCE(r.unit_price,0.0)) AS returned_value
            FROM returns r
            GROUP BY r.product_id
        ) ret_sum ON ret_sum.product_id = p.id
        WHERE 1=1
        """
        params = []
    else:
        sql = """
        SELECT 
            p.id,
            p.sku,
            p.code AS product_code,
            p.name,
            p.company,
            p.price,
            IFNULL(p.stock, 0) AS balance,
            p.unit,
            IFNULL(p.percentage,0) AS percentage,
            0 AS total_qty,
            0 AS returned_qty,
            0 AS qty_sold,
            0.0 AS total_sales,
            (SELECT sm.change_amount FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_change,
            (SELECT sm.reason FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_reason,
            (SELECT sm.created_at FROM stock_movements sm WHERE sm.product_id = p.id ORDER BY sm.created_at DESC LIMIT 1) AS last_updated
        FROM products p
        WHERE 1=1
        """
        params = []

    # --- Filters ---
    if product_query:
        sql += " AND (p.name LIKE ? OR p.sku LIKE ? OR p.code LIKE ? OR p.company LIKE ?)"
        params.extend([f"%{product_query}%"] * 4)

    if company_query:
        sql += " AND p.company = ?"
        params.append(company_query)

    # --- Ordering ---
    sql += " ORDER BY p.id DESC"

    # Execute
    rows = db.execute(sql, params).fetchall()
    rows = [dict(r) for r in rows]

    # --- Aggregate balances ---
    balances, grand = [], {"stock": 0, "total_qty": 0, "returned": 0, "qty_sold": 0, "sales": 0.0, "my_share": 0.0}
    for r in rows:
        stock = int(r.get("balance", 0) or 0)
        total_qty = max(0, int(r.get("total_qty", 0) or 0))
        returned_qty = max(0, int(r.get("returned_qty", 0) or 0))
        qty_sold = max(0, int(r.get("qty_sold", 0) or 0))
        price = float(r.get("price", 0.0) or 0.0)

        total_sales = float(r.get("total_sales", 0.0) or 0.0)
        if total_sales == 0 and qty_sold > 0:
            total_sales = price * qty_sold
        if total_sales < 0:
            total_sales = 0.0

        pct = float(r.get("percentage", 0.0) or 0.0)
        my_share = max(0.0, total_sales * (pct / 100.0))

        balances.append({
            "id": r.get("id"),
            "sku": r.get("sku"),
            "product_code": r.get("product_code"),
            "name": r.get("name"),
            "company": r.get("company"),
            "price": price,
            "balance": stock,
            "unit": r.get("unit"),
            "percentage": pct,
            "total_qty": total_qty,
            "returned_qty": returned_qty,
            "qty_sold": qty_sold,
            "total_sales": total_sales,
            "my_share": my_share,
            "last_change": r.get("last_change"),
            "last_reason": r.get("last_reason"),
            "last_updated": r.get("last_updated"),
        })

        grand["stock"] += stock
        grand["total_qty"] += total_qty
        grand["returned"] += returned_qty
        grand["qty_sold"] += qty_sold
        grand["sales"] += total_sales
        grand["my_share"] += my_share

    grand_share_pct = (grand["my_share"] / grand["sales"] * 100.0) if grand["sales"] else 0.0

    # --- Distinct companies for dropdown ---
    companies = [r[0] for r in db.execute("SELECT DISTINCT company FROM products WHERE company IS NOT NULL").fetchall()]

    return render_template(
        "stock_balance.html",
        balances=balances,
        product_query=product_query,
        company_query=company_query,   # 👈 NEW
        companies=companies,           # 👈 NEW
        period=period, start_iso=start_iso, end_iso=end_iso,
        grand=grand, grand_share_pct=grand_share_pct,
        sales_data_available=bool(qty_col and invoice_date_col),
    )







# ----------------- Add Stock -----------------
@app.route("/add_stock", methods=["GET", "POST"])
@login_required
def add_stock():
    conn = get_db()
    cursor = conn.cursor()

    if request.method == "POST":
        product_id = request.form["product_id"]
        try:
            quantity = int(request.form["quantity"])
        except (ValueError, KeyError):
            flash("Invalid quantity.", "danger")
            return redirect(url_for("add_stock"))

        reason = request.form.get("reason", "").strip()
        percentage_raw = request.form.get("percentage", "").strip()
        percentage_val = float(percentage_raw) if percentage_raw else None

        cursor.execute("SELECT stock FROM products WHERE id = ?", (product_id,))
        product = cursor.fetchone()

        if product:
            current_stock = product["stock"] or 0
            new_stock = current_stock + quantity
            if percentage_val is not None:
                cursor.execute(
                    "UPDATE products SET stock = ?, percentage = ? WHERE id = ?",
                    (new_stock, percentage_val, product_id)
                )
            else:
                cursor.execute(
                    "UPDATE products SET stock = ? WHERE id = ?",
                    (new_stock, product_id)
                )

            cursor.execute("""
                INSERT INTO stock_movements 
                    (product_id, change_amount, reason, related_invoice, user_id, created_at)
                VALUES (?, ?, ?, NULL, ?, ?)
            """, (
                product_id,
                quantity,
                reason or "Stock Added",
                session["user_id"],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

            conn.commit()
            flash("Stock updated successfully!", "success")
            return redirect(url_for("stock_balance"))
        else:
            flash("Product not found!", "danger")

    cursor.execute("SELECT id, name, company, unit FROM products ORDER BY name")
    products = cursor.fetchall()
    return render_template("add_stock.html", products=products)


# ----------------- Edit Stock -----------------
@app.route('/stock/edit/<int:id>', methods=['GET', 'POST'])
@login_required
def edit_stock(id):
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM products WHERE id = ?", (id,))
    stock_item = cursor.fetchone()
    if not stock_item:
        flash("Stock item not found!", "danger")
        return redirect(url_for('stock_balance'))

    if request.method == 'POST':
        try:
            balance = int(request.form['balance'])
        except (ValueError, KeyError):
            flash("Invalid stock balance.", "danger")
            return redirect(url_for('edit_stock', id=id))

        unit = request.form.get('unit', '').strip()
        percentage_raw = request.form.get('percentage', '').strip()
        percentage_val = float(percentage_raw) if percentage_raw else 0.0

        cursor.execute("UPDATE products SET stock = ?, unit = ?, percentage = ? WHERE id = ?", 
                       (balance, unit, percentage_val, id))

        cursor.execute("""
            INSERT INTO stock_movements (product_id, change_amount, reason, related_invoice, user_id, created_at)
            VALUES (?, ?, ?, NULL, ?, ?)
        """, (
            id,
            balance - (stock_item["stock"] or 0),
            "Stock Edit",
            session["user_id"],
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        conn.commit()
        flash("Stock updated successfully!", "success")
        return redirect(url_for('stock_balance'))

    return render_template('edit_stock.html', stock=stock_item)


# ----------------- Deduct Stock on Invoice Creation -----------------
def deduct_stock_for_invoice(invoice_id, invoice_items):
    conn = get_db()
    cursor = conn.cursor()

    for item in invoice_items:
        product_id = item['product_id']
        qty_sold = item['quantity']

        # Deduct from product stock
        cursor.execute("SELECT stock FROM products WHERE id = ?", (product_id,))
        product = cursor.fetchone()
        if product:
            new_stock = (product['stock'] or 0) - qty_sold
            cursor.execute("UPDATE products SET stock = ? WHERE id = ?", (new_stock, product_id))

            # Log stock movement
            cursor.execute("""
                INSERT INTO stock_movements (product_id, change_amount, reason, related_invoice, user_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                product_id,
                -qty_sold,
                "Invoice Sale",
                invoice_id,
                session["user_id"],
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))

    conn.commit()


# ----------------- Stock Report (Summary + Export) -----------------
@app.route('/stock_report')
@login_required
def stock_report():
    db = get_db()
    product_query = request.args.get('product', '').strip()
    date_from = request.args.get('from', '').strip()
    date_to = request.args.get('to', '').strip()

    sql = '''
        SELECT 
            p.id,
            p.sku AS sku,                 -- ✅ fetch SKU
            p.code AS product_code,       -- keep old code as fallback if needed
            p.name,
            IFNULL(SUM(sm.change_amount), 0) AS total_movement,
            MIN(sm.created_at) AS first_movement,
            MAX(sm.created_at) AS last_movement
        FROM products p
        LEFT JOIN stock_movements sm ON p.id = sm.product_id
        WHERE 1=1
    '''
    params = []

    if product_query:
        sql += " AND (p.name LIKE ? OR p.sku LIKE ? OR p.code LIKE ?)"  # ✅ search by name, SKU, or code
        params.extend([f"%{product_query}%", f"%{product_query}%", f"%{product_query}%"])
    if date_from:
        sql += " AND sm.created_at >= ?"
        params.append(date_from)
    if date_to:
        sql += " AND sm.created_at <= ?"
        params.append(date_to)

    sql += " GROUP BY p.id, p.sku, p.code, p.name ORDER BY p.name"
    rows = db.execute(sql, params).fetchall()

    return render_template("stock_report.html",
                           rows=rows,
                           product_query=product_query,
                           date_from=date_from,
                           date_to=date_to)

# ----------------- Stock Report → CSV Export -----------------
import csv, io
from flask import Response

@app.route("/stock_report/export/csv")
@login_required
def stock_report_export_csv():
    db = get_db()
    product_query = request.args.get("product", "").strip()
    date_from = request.args.get("from", "").strip()
    date_to = request.args.get("to", "").strip()

    movements_sql = """
        SELECT sm.created_at, 
               p.sku AS sku, 
               p.code AS product_code, 
               p.name AS product_name, 
               sm.change_amount, 
               sm.reason,
               sm.related_invoice, 
               u.username AS changed_by
        FROM stock_movements sm
        LEFT JOIN products p ON sm.product_id = p.id
        LEFT JOIN users u ON sm.user_id = u.id
        WHERE 1=1
    """
    params = []
    if product_query:
        movements_sql += " AND (p.name LIKE ? OR p.sku LIKE ? OR p.code LIKE ?)"
        params.extend([f"%{product_query}%", f"%{product_query}%", f"%{product_query}%"])
    if date_from:
        movements_sql += " AND sm.created_at >= ?"
        params.append(date_from)
    if date_to:
        movements_sql += " AND sm.created_at <= ?"
        params.append(date_to)

    movements_sql += " ORDER BY sm.created_at DESC"
    movements = db.execute(movements_sql, params).fetchall()

    # Create CSV generator
    def generate():
        output = io.StringIO()
        writer = csv.writer(output)
        writer.writerow(["Date", "SKU", "Product Name", "Change", "Reason", "Invoice/PO", "User"])
        yield output.getvalue()
        output.seek(0)
        output.truncate(0)

        for m in movements:
            writer.writerow([
                m["created_at"],
                m["sku"] or m["product_code"],   # ✅ show SKU, fallback to code
                m["product_name"],
                m["change_amount"],
                m["reason"],
                m["related_invoice"] or "",
                m["changed_by"] or ""
            ])
            yield output.getvalue()
            output.seek(0)
            output.truncate(0)

    return Response(generate(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment;filename=stock_report.csv"})


# ----------------- Stock Report → PDF Export -----------------
@app.route("/stock_report/export/pdf")
@login_required
def stock_report_export_pdf():
    db = get_db()
    product_query = request.args.get("product", "").strip()
    date_from = request.args.get("from", "").strip()
    date_to = request.args.get("to", "").strip()

    # Fetch current stock
    products_sql = "SELECT sku, code, name, stock FROM products WHERE 1=1"
    params = []
    if product_query:
        products_sql += " AND (name LIKE ? OR sku LIKE ? OR code LIKE ?)"
        params.extend([f"%{product_query}%", f"%{product_query}%", f"%{product_query}%"])
    products_sql += " ORDER BY name"
    products = db.execute(products_sql, params).fetchall()

    # Fetch stock movements
    movements_sql = """
        SELECT p.sku, p.code, p.name AS product_name, sm.change_amount, sm.reason,
               sm.related_invoice, u.username AS changed_by, sm.created_at
        FROM stock_movements sm
        LEFT JOIN products p ON sm.product_id = p.id
        LEFT JOIN users u ON sm.user_id = u.id
        WHERE 1=1
    """
    mov_params = []
    if product_query:
        movements_sql += " AND (p.name LIKE ? OR p.sku LIKE ? OR p.code LIKE ?)"
        mov_params.extend([f"%{product_query}%", f"%{product_query}%", f"%{product_query}%"])
    if date_from:
        movements_sql += " AND sm.created_at >= ?"
        mov_params.append(date_from)
    if date_to:
        movements_sql += " AND sm.created_at <= ?"
        mov_params.append(date_to)
    movements_sql += " ORDER BY sm.created_at DESC"
    movements = db.execute(movements_sql, mov_params).fetchall()

    # Render HTML template for PDF
    rendered = render_template("stock_report_pdf.html",
                               products=products,
                               movements=movements,
                               product_query=product_query,
                               date_from=date_from,
                               date_to=date_to,
                               company_name=app.config.get("COMPANY_NAME", "My Company"))

    if not pdfkit:
        flash("PDF generation library not installed.", "danger")
        return redirect(url_for("stock_report"))

    pdf = pdfkit.from_string(rendered, False)
    return Response(pdf, mimetype="application/pdf",
                    headers={"Content-Disposition": "attachment;filename=stock_report.pdf"})



@app.route('/current_stock')
@login_required
def current_stock():
    db = get_db()
    product_query = request.args.get('product', '').strip()

    sql = "SELECT id, code, name, stock FROM products WHERE 1=1"
    params = []

    if product_query:
        sql += " AND name LIKE ?"
        params.append(f"%{product_query}%")

    sql += " ORDER BY name ASC"
    products = db.execute(sql, params).fetchall()

    return render_template('current_stock.html',
                           products=products,
                           product_query=product_query,
                           user=current_user)



@app.route("/returns/add", defaults={"invoice_id": None}, methods=["GET", "POST"])
@app.route("/returns/add/<int:invoice_id>", methods=["GET", "POST"])
@login_required
def add_return(invoice_id):
    db = get_db()
    invoice, items, invoices = None, [], []

    customers = db.execute("SELECT id, name FROM customers ORDER BY name").fetchall()
    products  = db.execute("SELECT id, name, code, stock, price FROM products ORDER BY name").fetchall()

    # allow invoice_id from URL or querystring
    invoice_id = request.args.get('invoice_id', invoice_id, type=int)

    if invoice_id:
        invoice = db.execute('''
            SELECT i.id, i.invoice_number, i.date, c.name AS customer_name
            FROM invoices i
            LEFT JOIN customers c ON i.customer_id = c.id
            WHERE i.id = ?
        ''', (invoice_id,)).fetchone()

        if invoice:
            # include unit_price and line_discount in the invoice items query
            items = db.execute('''
                SELECT ii.id, ii.product_id, ii.quantity, ii.price AS unit_price,
                       COALESCE(ii.line_discount, 0) AS line_discount,
                       p.name AS product_name, p.code AS product_code, p.unit
                FROM invoice_items ii
                LEFT JOIN products p ON ii.product_id = p.id
                WHERE ii.invoice_id = ?
            ''', (invoice_id,)).fetchall()

    if not invoice:
        invoices = db.execute('SELECT id, invoice_number FROM invoices ORDER BY date DESC').fetchall()

    if request.method == "POST":
        user_id = current_user['id']
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        # If the Direct Return form includes a hidden value direct_return, prioritise that branch.
        if request.form.get("direct_return"):
            # Direct / customer return
            customer_id = request.form.get("customer_id")
            product_id  = request.form.get("product_id")
            try:
                qty = int(request.form.get("direct_qty") or 0)
            except ValueError:
                qty = 0
            reason_text = request.form.get("direct_reason", "").strip()

            if not customer_id or not product_id or qty <= 0:
                flash("Customer, product, and valid quantity are required for direct returns.", "warning")
                return redirect(request.url)

            # Try to find a recent invoice_item to capture price/discount (optional best-effort)
            invoice_item_id = None
            unit_price = 0.0
            line_discount = 0.0
            try:
                ii = db.execute(
                    "SELECT id, price, COALESCE(line_discount,0) AS line_discount FROM invoice_items WHERE product_id = ? ORDER BY id DESC LIMIT 1",
                    (int(product_id),)
                ).fetchone()
                if ii:
                    invoice_item_id = ii['id']
                    unit_price = float(ii['price'] or 0.0)
                    line_discount = float(ii['line_discount'] or 0.0)
            except Exception:
                pass

            original_line_total = round((unit_price or 0.0) * qty * (1.0 - (line_discount or 0.0)/100.0), 2)

            db.execute('''
                INSERT INTO returns
                  (invoice_id, invoice_item_id, product_id, quantity, reason, date, created_by, customer_id, unit_price, line_discount, original_line_total)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (None, invoice_item_id, product_id, qty, reason_text, now_str, user_id, customer_id, unit_price, line_discount, original_line_total))

            # Update stock and record movement
            db.execute('UPDATE products SET stock = stock + ? WHERE id = ?', (qty, product_id))
            record_stock_movement(
                product_id=product_id,
                qty_change=qty,
                reason="Customer Return (direct)",
                related_invoice=None,
                user_id=user_id,
                do_commit=False
            )

            db.commit()
            flash("Direct customer return recorded successfully.", "success")
            return redirect(url_for("list_returns"))

        # --- Invoice-based return ---
        invoice_id_post = request.form.get('invoice_id') or invoice_id
        if invoice_id_post:
            try:
                invoice_id_post = int(invoice_id_post)
            except (TypeError, ValueError):
                flash("Invalid invoice selected.", "warning")
                return redirect(request.url)

            reason_text = request.form.get("reason", "").strip()
            total_returned = 0

            # iterate over form fields like return_qty_<invoice_item_id>
            for key, value in request.form.items():
                if not key.startswith('return_qty_'):
                    continue
                try:
                    item_id = int(key.replace('return_qty_', ''))
                    qty = int(value or 0)
                except ValueError:
                    continue

                if qty <= 0:
                    continue

                # fetch the specific invoice_item for this invoice
                item_row = db.execute(
                    'SELECT id, product_id, quantity, price, COALESCE(line_discount,0) AS line_discount FROM invoice_items WHERE id = ? AND invoice_id = ?',
                    (item_id, invoice_id_post)
                ).fetchone()

                if not item_row:
                    continue

                product_id = item_row['product_id']
                existing_qty = int(item_row['quantity'] or 0)
                unit_price = float(item_row['price'] or 0.0)
                line_discount = float(item_row['line_discount'] or 0.0)

                if existing_qty <= 0:
                    continue

                # limit the return to the remaining quantity on the invoice line
                return_qty = min(qty, existing_qty)
                if return_qty <= 0:
                    continue

                # compute original line total for this returned qty (snapshot)
                original_line_total = round(unit_price * return_qty * (1.0 - line_discount / 100.0), 2)

                # Insert return row (store snapshot)
                db.execute('''
                    INSERT INTO returns
                      (invoice_id, invoice_item_id, product_id, quantity, reason, date, created_by, unit_price, line_discount, original_line_total)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    invoice_id_post,
                    item_row['id'],
                    product_id,
                    return_qty,
                    reason_text,
                    now_str,
                    user_id,
                    unit_price,
                    line_discount,
                    original_line_total
                ))

                # Increase product stock
                db.execute('UPDATE products SET stock = stock + ? WHERE id = ?', (return_qty, product_id))

                # Reduce invoice item quantity but never go below 0
                db.execute('''
                    UPDATE invoice_items
                    SET quantity = CASE WHEN quantity - ? >= 0 THEN quantity - ? ELSE 0 END
                    WHERE id = ?
                ''', (return_qty, return_qty, item_id))

                # Log stock movement
                record_stock_movement(
                    product_id=product_id,
                    qty_change=return_qty,
                    reason=f"Customer Return for invoice {invoice_id_post}",
                    related_invoice=invoice_id_post,
                    user_id=user_id,
                    do_commit=False
                )

                total_returned += return_qty

            if total_returned > 0:
                db.commit()
                flash(f"{total_returned} item(s) returned successfully.", "success")
            else:
                flash("No valid items were selected for return.", "warning")
            return redirect(url_for("list_returns"))

        # If we reach here, no valid branch found
        flash("No return action detected.", "warning")
        return redirect(request.url)

    # GET - show form
    return render_template(
        "add_return.html",
        invoice=invoice, items=items, invoices=invoices,
        invoice_id=invoice_id, customers=customers, products=products,
        now=datetime.now(), user=current_user
    )

# ----------------- Create Return (invoice dropdown page + POST handling) -----------------
@app.route("/returns/create", methods=["GET", "POST"])
@login_required
def create_return():
    """
    Dedicated page to create invoice-based returns:
    - GET: show invoice dropdown; if invoice_id present, show its invoice_items
    - POST: process return_qty_<invoice_item_id> inputs, insert into returns,
            update products.stock, record stock movement. DOES NOT modify invoice_items.
    """
    db = get_db()

    # Prepare invoices for dropdown
    invoices = db.execute("""
        SELECT i.id, i.invoice_number, i.date, COALESCE(c.name, '') AS customer_name
        FROM invoices i
        LEFT JOIN customers c ON i.customer_id = c.id
        ORDER BY i.date DESC, i.id DESC
    """).fetchall()

    invoice_id = request.args.get("invoice_id", type=int)

    if request.method == "POST":
        invoice_id_post = request.form.get("invoice_id") or invoice_id
        if not invoice_id_post:
            flash("Please select an invoice to return from.", "warning")
            return redirect(url_for("create_return"))

        try:
            invoice_id_post = int(invoice_id_post)
        except Exception:
            flash("Invalid invoice selected.", "warning")
            return redirect(url_for("create_return"))

        user = current_user
        user_id = user["id"] if user else session.get("user_id")
        now_str = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        total_returned = 0

        try:
            # iterate over POSTed return_qty_<invoice_item_id> fields
            for key, value in request.form.items():
                if not key.startswith("return_qty_"):
                    continue
                try:
                    ii_id = int(key.replace("return_qty_", ""))
                    qty_req = int(float(value or 0))
                except Exception:
                    continue

                if qty_req <= 0:
                    continue

                # Load invoice_item snapshot
                ii = db.execute(
                    "SELECT id, product_id, quantity, price, COALESCE(line_discount,0) AS line_discount "
                    "FROM invoice_items WHERE id = ? AND invoice_id = ?",
                    (ii_id, invoice_id_post)
                ).fetchone()
                if not ii:
                    continue

                existing_qty = int(ii["quantity"] or 0)
                if existing_qty <= 0:
                    # nothing left on that invoice line to return
                    continue

                # Limit return to the remaining quantity on the invoice line
                return_qty = min(qty_req, existing_qty)
                if return_qty <= 0:
                    continue

                # Snapshot pricing info for the return record
                unit_price = float(ii["price"] or 0.0)
                line_discount = float(ii["line_discount"] or 0.0)
                original_line_total = round(unit_price * return_qty * (1.0 - line_discount / 100.0), 2)

                # Insert return row (store snapshot). NOTE: we do NOT alter invoice_items here.
                db.execute('''
                    INSERT INTO returns
                      (invoice_id, invoice_item_id, product_id, quantity, reason, date, created_by, unit_price, line_discount, original_line_total)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    invoice_id_post,
                    ii["id"],
                    ii["product_id"],
                    return_qty,
                    request.form.get("reason", "").strip(),
                    now_str,
                    user_id,
                    unit_price,
                    line_discount,
                    original_line_total
                ))

                # Increase product stock for returned qty
                db.execute("UPDATE products SET stock = COALESCE(stock,0) + ? WHERE id = ?",
                           (return_qty, ii["product_id"]))

                # Record stock movement (+ve change)
                record_stock_movement(
                    product_id=ii["product_id"],
                    qty_change=return_qty,
                    reason=f"Customer Return for invoice {invoice_id_post}",
                    related_invoice=invoice_id_post,
                    user_id=user_id,
                    do_commit=False
                )

                total_returned += return_qty

            # If we recorded any returns, attach invoice customer_id to the returns rows (if present)
            if total_returned > 0:
                inv = db.execute("SELECT customer_id FROM invoices WHERE id = ?", (invoice_id_post,)).fetchone()
                if inv and inv["customer_id"]:
                    db.execute(
                        "UPDATE returns SET customer_id = ? WHERE invoice_id = ? AND customer_id IS NULL",
                        (inv["customer_id"], invoice_id_post)
                    )

                db.commit()
                flash(f"{total_returned} item(s) returned successfully.", "success")
                return redirect(url_for("list_returns"))
            else:
                flash("No valid return quantities were entered.", "warning")
                return redirect(url_for("create_return", invoice_id=invoice_id_post))

        except Exception as e:
            db.rollback()
            app.logger.exception("Failed creating returns: %s", e)
            flash(f"Error recording return(s): {e}", "danger")
            return redirect(url_for("create_return", invoice_id=invoice_id_post))

    # GET: load invoice & items for selected invoice
    selected_invoice = None
    invoice_items = []
    if invoice_id:
        selected_invoice = db.execute("SELECT * FROM invoices WHERE id = ?", (invoice_id,)).fetchone()
        invoice_items = db.execute("""
            SELECT ii.id AS ii_id, ii.product_id, COALESCE(p.name, '') AS product_name,
                   ii.quantity AS sold_qty, ii.price AS unit_price, COALESCE(ii.line_discount,0) AS line_discount
            FROM invoice_items ii
            LEFT JOIN products p ON p.id = ii.product_id
            WHERE ii.invoice_id = ?
            ORDER BY ii.id
        """, (invoice_id,)).fetchall()

    csrf_token_value = generate_csrf()

    return render_template(
        "returns/create_return.html",
        invoices=invoices,
        selected_invoice=selected_invoice,
        invoice_items=invoice_items,
        invoice_id=invoice_id,
        csrf_token_value=csrf_token_value,
        user=current_user
    )




@app.route('/returns')
@login_required
def list_returns():
    db = get_db()

    cols = [r['name'] for r in db.execute("PRAGMA table_info(returns)").fetchall()]

    if 'customer_id' in cols:
        rows = db.execute('''
            SELECT
                r.id AS return_id,
                r.invoice_id,
                r.date,
                r.reason,
                r.quantity,
                p.name AS product_name,
                i.invoice_number,
                COALESCE(c2.name, c.name) AS customer_name,
                r.unit_price,
                r.line_discount,
                r.original_line_total,
                u.username AS created_by_name   -- 👈 NEW
            FROM returns r
            LEFT JOIN products p ON r.product_id = p.id
            LEFT JOIN invoices i ON r.invoice_id = i.id
            LEFT JOIN customers c ON r.customer_id = c.id       -- customer-only returns
            LEFT JOIN customers c2 ON i.customer_id = c2.id     -- invoice-based returns
            LEFT JOIN users u ON r.created_by = u.id            -- 👈 NEW
            ORDER BY r.date DESC
        ''').fetchall()
    else:
        rows = db.execute('''
            SELECT
                r.id AS return_id,
                r.invoice_id,
                r.date,
                r.reason,
                r.quantity,
                p.name AS product_name,
                i.invoice_number,
                c.name AS customer_name,
                r.unit_price,
                r.line_discount,
                r.original_line_total,
                u.username AS created_by_name   -- 👈 NEW
            FROM returns r
            LEFT JOIN products p ON r.product_id = p.id
            LEFT JOIN invoices i ON r.invoice_id = i.id
            LEFT JOIN customers c ON i.customer_id = c.id
            LEFT JOIN users u ON r.created_by = u.id            -- 👈 NEW
            ORDER BY r.date DESC
        ''').fetchall()

    return render_template(
        'list_returns.html',
        returns=rows,
        user=current_user
    )





# ----------------- Delete Return -----------------
@app.route('/returns/delete/<int:return_id>', methods=['POST'])
@login_required
def delete_return(return_id):
    db = get_db()
    ret = db.execute('SELECT * FROM returns WHERE id = ?', (return_id,)).fetchone()

    if not ret:
        flash("Return not found.", "error")
        return redirect(url_for('list_returns'))

    try:
        pid = ret['product_id']
        qty = ret['quantity'] or 0

        if qty > 0:
            db.execute('UPDATE products SET stock = stock - ? WHERE id = ?', (qty, pid))
            record_stock_movement(
                product_id=pid,
                qty_change=-qty,
                reason=f"Return Deleted #{return_id}",
                related_invoice=ret.get('invoice_id') if hasattr(ret, 'get') else None,
                user_id=session.get('user_id'),
                do_commit=False
            )

        db.execute('DELETE FROM returns WHERE id = ?', (return_id,))
        db.commit()
        flash(f"Return #{return_id} deleted and stock reversed.", "success")
    except Exception as e:
        db.rollback()
        flash(f"Error deleting return: {e}", "danger")

    return redirect(url_for('list_returns'))



@app.route("/returns/view/<int:return_id>")
@login_required
def view_return(return_id):
    layout = request.args.get("layout", "web")

    db = get_db()
    ret = db.execute('''
        SELECT r.id, r.invoice_id, r.date, r.reason,
               r.unit_price AS return_unit_price,
               COALESCE(r.line_discount, 0) AS return_line_discount,
               r.original_line_total AS return_original_line_total,
               i.invoice_number, i.date AS invoice_date,
               COALESCE(c.name, '') AS customer_name,
               u.username AS created_by_name   -- 👈 NEW
        FROM returns r
        LEFT JOIN invoices i ON r.invoice_id = i.id
        LEFT JOIN customers c ON i.customer_id = c.id
        LEFT JOIN users u ON r.created_by = u.id               -- 👈 NEW
        WHERE r.id = ?
    ''', (return_id,)).fetchone()

    if not ret:
        flash("Return not found", "error")
        return redirect(url_for("list_returns"))

    items = db.execute('''
        SELECT
            r.id AS return_id,
            r.quantity AS return_quantity,
            p.name AS product_name,
            p.code AS product_code,
            p.unit AS unit,
            COALESCE(NULLIF(r.unit_price, 0), p.price) AS unit_price,
            COALESCE(r.line_discount, 0) AS line_discount,
            COALESCE(
                r.original_line_total,
                ROUND(r.quantity * COALESCE(NULLIF(r.unit_price,0), p.price) * (1.0 - COALESCE(r.line_discount,0)/100.0), 2)
            ) AS refund_amount
        FROM returns r
        LEFT JOIN products p ON r.product_id = p.id
        WHERE r.id = ?
    ''', (return_id,)).fetchall()

    total_refund = sum((i["refund_amount"] or 0) for i in items)

    if layout == "print" or layout == "thermal":
        template_name = "print_return_thermal.html"
    else:
        template_name = "view_return.html"

    return render_template(template_name, ret=ret, items=items, total_refund=total_refund, user=current_user)





















# ------------------ Customer Fees feature (with company_name included) ------------------
import io
from datetime import datetime
from flask import Response, jsonify, render_template, request

@app.route('/fees/records', methods=['GET'])
@login_required
def fees_records():
    db = get_db()
    cursor = db.cursor()
    # filters
    month = request.args.get('month', '')
    year = request.args.get('year', '')
    q = (request.args.get('q') or '').strip()
    area = (request.args.get('area') or '').strip()

    filters = []
    params = []
    if month:
        filters.append("customer_fees.month = ?")
        params.append(month)
    if year:
        filters.append("customer_fees.year = ?")
        params.append(year)
    if q:
        filters.append("(customers.name LIKE ? OR customers.phone LIKE ? OR customers.company_name LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if area:
        filters.append("customers.address LIKE ?")
        params.append(f"%{area}%")

    where = "WHERE " + " AND ".join(filters) if filters else ""
    sql = f"""
      SELECT customers.id,
             customers.name,
             customers.company_name,
             customers.phone,
             customers.address,
             customer_fees.year,
             customer_fees.month,
             customer_fees.amount,
             customer_fees.remaining_balance,
             customer_fees.vendor,
             customer_fees.package_activated,
             customer_fees.paid,
             customer_fees.paid_at,
             customer_fees.created_at
      FROM customer_fees
      JOIN customers ON customers.id = customer_fees.customer_id
      {where}
      ORDER BY customer_fees.year DESC, customer_fees.month DESC, customers.name
    """
    cursor.execute(sql, params)
    rows = cursor.fetchall()

    # compute totals and vendor summary
    total_amount = 0.0
    total_remaining = 0.0
    vendors = []
    for r in rows:
        # r indices: 0:id,1:name,2:company_name,3:phone,4:address,5:year,6:month,7:amount,8:remaining,9:vendor,...
        try:
            if r[7] is not None:
                total_amount += float(r[7])
        except:
            pass
        try:
            if r[8] is not None:
                total_remaining += float(r[8])
        except:
            pass
        if r[9]:
            vendors.append(str(r[9]))

    unique_vendors = sorted(set(vendors))
    if not unique_vendors:
        vendor_summary = ""
    elif len(unique_vendors) <= 5:
        vendor_summary = ", ".join(unique_vendors)
    else:
        vendor_summary = ", ".join(unique_vendors[:5]) + f", +{len(unique_vendors)-5} more"

    return render_template(
        "fees_records.html",
        rows=rows,
        month=month,
        year=year,
        q=q,
        area=area,
        total_amount=total_amount,
        total_remaining=total_remaining,
        vendor_summary=vendor_summary
    )


@app.route('/fees', methods=['GET'], endpoint='fees_page')
@login_required
def fees_page():
    db = get_db()
    cursor = db.cursor()

    # Get month/year safely
    try:
        month = int(request.args.get('month') or datetime.today().month)
    except:
        month = datetime.today().month
    try:
        year = int(request.args.get('year') or datetime.today().year)
    except:
        year = datetime.today().year

    q = (request.args.get('q') or '').strip()
    area = (request.args.get('area') or '').strip()

    # Build filters that apply to customers only
    filters = []
    params = []

    if q:
        filters.append("(customers.name LIKE ? OR customers.phone LIKE ? OR customers.company_name LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if area:
        filters.append("customers.address LIKE ?")
        params.append(f"%{area}%")

    # We'll add WHERE after LEFT JOIN, not before it
    where_clause = ("WHERE " + " AND ".join(filters)) if filters else ""

    # ✅ Correct SQL: LEFT JOIN comes before WHERE
    sql = f"""
        SELECT
            customers.id,
            customers.name,
            customers.company_name,
            customers.phone,
            customers.address,
            cf.amount,
            cf.remaining_balance,
            cf.vendor,
            cf.package_activated,
            cf.paid,
            cf.id AS fee_id,
            cf.paid_at
        FROM customers
        LEFT JOIN customer_fees cf
            ON cf.customer_id = customers.id
            AND cf.month = ?
            AND cf.year = ?
        {where_clause}
        ORDER BY customers.name
    """

    params = [month, year] + params  # month/year first, then filters

    cursor.execute(sql, params)
    rows = cursor.fetchall()

    # For area dropdown
    cursor.execute("SELECT DISTINCT address FROM customers WHERE address IS NOT NULL AND address != ''")
    areas = [r[0] for r in cursor.fetchall()]

    current_year = datetime.today().year
    years = list(range(current_year - 5, current_year + 2))

    return render_template("fees.html", rows=rows, month=month, year=year, q=q, area=area, areas=areas, years=years)


@app.route('/fees/save', methods=['POST'])
@login_required
def fees_save():
    db = get_db()
    cursor = db.cursor()
    data = request.get_json(force=True)
    if not data:
        return jsonify({"success": False, "error": "no data"}), 400

    try:
        customer_id = int(data.get('customer_id'))
        month = int(data.get('month'))
        year = int(data.get('year'))
        amount = float(data.get('amount') or 0)
        remaining = float(data.get('remaining_balance') or 0)
        vendor = data.get('vendor') or ''
        package_activated = 1 if data.get('package_activated') in (True, 1, '1', 'true', 'True') else 0
        paid = 1 if data.get('paid') in (True, 1, '1', 'true', 'True') else 0
    except Exception:
        return jsonify({"success": False, "error": "invalid parameters"}), 400

    cursor.execute("SELECT id FROM customer_fees WHERE customer_id=? AND month=? AND year=?",
                   (customer_id, month, year))
    row = cursor.fetchone()

    if row:
        cursor.execute("""
            UPDATE customer_fees
            SET amount=?, remaining_balance=?, vendor=?, package_activated=?, paid=?, created_at=CURRENT_TIMESTAMP
            WHERE id=?
        """, (amount, remaining, vendor, package_activated, paid, row[0]))
    else:
        cursor.execute("""
            INSERT INTO customer_fees (customer_id, month, year, amount, remaining_balance, vendor, package_activated, paid)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (customer_id, month, year, amount, remaining, vendor, package_activated, paid))

    db.commit()
    return jsonify({"success": True}), 200



@app.route('/fees/toggle_paid', methods=['POST'])
@login_required
def fees_toggle_paid():
    db = get_db()
    cursor = db.cursor()
    data = request.get_json(force=True)
    if not data:
        return jsonify({"success": False, "error": "no data"}), 400

    try:
        customer_id = int(data.get('customer_id'))
        month = int(data.get('month'))
        year = int(data.get('year'))
        paid_flag = 1 if data.get('paid') in (True, 1, '1', 'true', 'True') else 0
    except Exception:
        return jsonify({"success": False, "error": "invalid parameters"}), 400

    cursor.execute("SELECT id FROM customer_fees WHERE customer_id=? AND month=? AND year=?", (customer_id, month, year))
    row = cursor.fetchone()
    if row:
        if paid_flag:
            cursor.execute("UPDATE customer_fees SET paid=1, paid_at=CURRENT_TIMESTAMP WHERE id=?", (row[0],))
        else:
            cursor.execute("UPDATE customer_fees SET paid=0, paid_at=NULL WHERE id=?", (row[0],))
    else:
        if paid_flag:
            cursor.execute("INSERT INTO customer_fees (customer_id, month, year, amount, paid, paid_at) VALUES (?, ?, ?, 0, 1, CURRENT_TIMESTAMP)",
                           (customer_id, month, year))
        else:
            cursor.execute("INSERT INTO customer_fees (customer_id, month, year, amount, paid) VALUES (?, ?, ?, 0, 0)",
                           (customer_id, month, year))
    db.commit()
    return jsonify({"success": True}), 200


@app.route('/fees/toggle_package', methods=['POST'])
@login_required
def fees_toggle_package():
    db = get_db()
    cursor = db.cursor()
    data = request.get_json(force=True)
    if not data:
        return jsonify({"success": False, "error": "no data"}), 400

    try:
        customer_id = int(data.get('customer_id'))
        month = int(data.get('month'))
        year = int(data.get('year'))
        flag = 1 if data.get('activated') in (True, 1, '1', 'true', 'True') else 0
    except Exception:
        return jsonify({"success": False, "error": "invalid parameters"}), 400

    cursor.execute("SELECT id FROM customer_fees WHERE customer_id=? AND month=? AND year=?", (customer_id, month, year))
    row = cursor.fetchone()
    if row:
        cursor.execute("UPDATE customer_fees SET package_activated=? WHERE id=?", (flag, row[0]))
    else:
        cursor.execute("INSERT INTO customer_fees (customer_id, month, year, amount, package_activated, paid) VALUES (?, ?, ?, 0, ?, 0)",
                       (customer_id, month, year, flag))
    db.commit()
    return jsonify({"success": True}), 200


# ------------------ Updated route: View Fees Records by date/month/day/year (sums vendor as numeric) ------------------

@app.route('/fees/records/by_date', methods=['GET'])
@login_required
def fees_records_by_date():
    db = get_db()
    cursor = db.cursor()

    # incoming filters
    # supported query params:
    #   mode = one of: date | day | month | year | range
    #   date = YYYY-MM-DD               (exact created_at date)
    #   day, month, year                 (day+month+year -> exact date)
    #   month, year                      (month/year -> customer_fees.month/year)
    #   year                             (year -> customer_fees.year)
    #   start_date, end_date             (range: YYYY-MM-DD inclusive on created_at)
    # optional: q (name/phone/company), area (address)
    mode = (request.args.get('mode') or '').strip()
    q = (request.args.get('q') or '').strip()
    area = (request.args.get('area') or '').strip()

    filters = []
    params = []

    # textual filters on customers
    if q:
        filters.append("(customers.name LIKE ? OR customers.phone LIKE ? OR customers.company_name LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if area:
        filters.append("customers.address LIKE ?")
        params.append(f"%{area}%")

    # date-mode filters
    if mode == 'date':
        date = request.args.get('date', '').strip()
        if date:
            filters.append("DATE(customer_fees.created_at) = ?")
            params.append(date)
    elif mode == 'day':
        day = request.args.get('day', '').zfill(2)
        month = request.args.get('month', '').zfill(2)
        year = request.args.get('year', '').strip()
        if day and month and year:
            filters.append("DATE(customer_fees.created_at) = ?")
            params.append(f"{year}-{month}-{day}")
    elif mode == 'month':
        month = request.args.get('month', '').strip()
        year = request.args.get('year', '').strip()
        if month and year:
            filters.append("customer_fees.month = ? AND customer_fees.year = ?")
            params.extend([month, year])
    elif mode == 'year':
        year = request.args.get('year', '').strip()
        if year:
            filters.append("customer_fees.year = ?")
            params.append(year)
    elif mode == 'range':
        start_date = request.args.get('start_date', '').strip()
        end_date = request.args.get('end_date', '').strip()
        if start_date and end_date:
            filters.append("DATE(customer_fees.created_at) BETWEEN ? AND ?")
            params.extend([start_date, end_date])

    # default fallback: if no mode provided, show last 30 days
    if not mode:
        filters.append("DATE(customer_fees.created_at) >= DATE('now', '-30 days')")

    where = "WHERE " + " AND ".join(filters) if filters else ""

    sql = f"""
      SELECT customers.id,
             customers.name,
             customers.company_name,
             customers.phone,
             customers.address,
             customer_fees.year,
             customer_fees.month,
             customer_fees.amount,
             customer_fees.remaining_balance,
             customer_fees.vendor,
             customer_fees.package_activated,
             customer_fees.paid,
             customer_fees.paid_at,
             customer_fees.created_at
      FROM customer_fees
      JOIN customers ON customers.id = customer_fees.customer_id
      {where}
      ORDER BY customer_fees.created_at DESC, customers.name
    """
    cursor.execute(sql, params)
    rows = cursor.fetchall()

    # totals & vendor summary (vendor_total sums numeric vendor values; non-numeric ignored)
    total_amount = 0.0
    total_remaining = 0.0
    vendor_total = 0.0
    vendors_text = []
    for r in rows:
        # indices: 0:id,1:name,2:company_name,3:phone,4:address,5:year,6:month,7:amount,8:remaining,9:vendor,...
        try:
            if r[7] is not None:
                total_amount += float(r[7])
        except:
            pass
        try:
            if r[8] is not None:
                total_remaining += float(r[8])
        except:
            pass
        v = r[9]
        if v is None or (isinstance(v, str) and v.strip() == ''):
            continue
        # If vendor looks like a number, sum it
        try:
            vendor_total += float(v)
        except:
            vendors_text.append(str(v))

    unique_vendors_text = sorted(set(vendors_text))
    if not unique_vendors_text:
        vendor_summary = ""
    elif len(unique_vendors_text) <= 5:
        vendor_summary = ", ".join(unique_vendors_text)
    else:
        vendor_summary = ", ".join(unique_vendors_text[:5]) + f", +{len(unique_vendors_text)-5} more"

    # small helpers for form selects
    current_year = datetime.today().year
    years = list(range(current_year - 5, current_year + 2))

    return render_template(
        "fees_records_by_date.html",
        rows=rows,
        mode=mode,
        q=q,
        area=area,
        total_amount=total_amount,
        total_remaining=total_remaining,
        vendor_total=vendor_total,
        vendor_summary=vendor_summary,
        years=years
    )
# ------------------ end: fees_records_by_date ------------------


@app.route('/fees/export_csv', methods=['GET'])
@login_required
def fees_export_csv():
    db = get_db()
    cursor = db.cursor()
    month = request.args.get('month', '')
    year = request.args.get('year', '')
    q = (request.args.get('q') or '').strip()
    area = (request.args.get('area') or '').strip()

    filters = []
    params = []
    if month:
        filters.append("customer_fees.month = ?")
        params.append(month)
    if year:
        filters.append("customer_fees.year = ?")
        params.append(year)
    if q:
        filters.append("(customers.name LIKE ? OR customers.phone LIKE ? OR customers.company_name LIKE ?)")
        params.extend([f"%{q}%", f"%{q}%", f"%{q}%"])
    if area:
        filters.append("customers.address LIKE ?")
        params.append(f"%{area}%")

    where = "WHERE " + " AND ".join(filters) if filters else ""
    sql = f"""
      SELECT customers.id,
             customers.name,
             customers.company_name,
             customers.phone,
             customers.address,
             customer_fees.year,
             customer_fees.month,
             customer_fees.amount,
             customer_fees.remaining_balance,
             customer_fees.vendor,
             customer_fees.package_activated,
             customer_fees.paid,
             customer_fees.paid_at
      FROM customer_fees
      JOIN customers ON customers.id = customer_fees.customer_id
      {where}
      ORDER BY customer_fees.year DESC, customer_fees.month DESC, customers.name
    """
    cursor.execute(sql, params)
    rows = cursor.fetchall()

    out = io.StringIO()
    out.write("customer_id,name,company_name,phone,address,year,month,amount,remaining_balance,vendor,package_activated,paid,paid_at\n")
    for r in rows:
        # r order matches SELECT above
        safe = lambda v: "" if v is None else str(v).replace("\n"," ").replace("\r"," ")
        out.write(",".join([safe(c) for c in r]) + "\n")
    csv_data = out.getvalue()
    out.close()
    return Response(csv_data, mimetype="text/csv",
                    headers={"Content-Disposition":"attachment;filename=fees_export.csv"})

# ------------------ end: Customer Fees feature ------------------








from datetime import datetime
from flask import render_template
from flask_login import login_required

@app.route('/dashboard/fees_summary')
@login_required
def fees_summary():
    db = get_db()
    cursor = db.cursor()

    today = datetime.today()
    current_year = today.year
    current_month = today.month

    # Paid customers count
    cursor.execute("""
        SELECT COUNT(*) 
        FROM customer_fees 
        WHERE paid = 1 
          AND year = ? 
          AND month = ?
    """, (current_year, current_month))
    paid_customers_count = cursor.fetchone()[0]

    # Total fees collected this month
    cursor.execute("""
        SELECT SUM(amount) 
        FROM customer_fees 
        WHERE paid = 1 
          AND year = ? 
          AND month = ?
    """, (current_year, current_month))
    total_collected = cursor.fetchone()[0] or 0.0

    # Total paid to vendors this month (numeric only)
    cursor.execute("""
        SELECT vendor 
        FROM customer_fees 
        WHERE paid = 1 
          AND year = ? 
          AND month = ?
    """, (current_year, current_month))
    vendor_total = 0.0
    for v in cursor.fetchall():
        try:
            vendor_total += float(v[0])
        except:
            continue

    return render_template(
        "fees_summary.html",
        paid_customers_count=paid_customers_count,
        total_collected=total_collected,
        vendor_total=vendor_total,
        current_month=current_month,
        current_year=current_year
    )















# ----------------- Users Management -----------------
@app.route('/users')
@login_required
@role_required('admin')
def users():
    db = get_db()
    users_list = db.execute('SELECT * FROM users ORDER BY id DESC').fetchall()
    return render_template('users.html', users=users_list, user=current_user)

@app.route('/users/add', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def add_user():
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password_raw = request.form.get('password', '').strip()
        role = request.form.get('role', '').strip()

        if not username or not password_raw or not role:
            flash('All fields are required.', 'warning')
            return redirect(url_for('add_user'))

        password_hashed = generate_password_hash(password_raw)

        db = get_db()
        db.execute(
            'INSERT INTO users (username, password, role) VALUES (?, ?, ?)',
            (username, password_hashed, role)
        )
        db.commit()
        flash('User added successfully!', 'success')
        return redirect(url_for('users'))

    return render_template('add_user.html', user=current_user)

@app.route('/users/edit/<int:user_id>', methods=['GET', 'POST'])
@login_required
@role_required('admin')
def edit_user(user_id):
    db = get_db()
    user_data = db.execute('SELECT * FROM users WHERE id = ?', (user_id,)).fetchone()
    if not user_data:
        flash('User not found.', 'danger')
        return redirect(url_for('users'))

    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        role = request.form.get('role', '').strip()
        password_raw = request.form.get('password', '').strip()

        if not username or not role:
            flash('Username and role are required.', 'warning')
            return redirect(url_for('edit_user', user_id=user_id))

        if password_raw:
            password_hashed = generate_password_hash(password_raw)
            db.execute(
                'UPDATE users SET username=?, role=?, password=? WHERE id=?',
                (username, role, password_hashed, user_id)
            )
        else:
            db.execute(
                'UPDATE users SET username=?, role=? WHERE id=?',
                (username, role, user_id)
            )

        db.commit()
        flash('User updated successfully!', 'success')
        return redirect(url_for('users'))

    return render_template('edit_user.html', user_data=user_data, user=current_user)

@app.route('/users/delete/<int:user_id>', methods=['POST'])
@login_required
@role_required('admin')
def delete_user(user_id):
    db = get_db()
    db.execute('DELETE FROM users WHERE id=?', (user_id,))
    db.commit()
    flash('User deleted successfully!', 'danger')
    return redirect(url_for('users'))

















# ----------------- Main -----------------
if __name__ == "__main__":
    import threading
    import webbrowser
    import sys
    import socket

    print("🔗 Flask Routes:")
    print(app.url_map)

    # Ensure base folder exists (for logs/db etc.)
    os.makedirs(BASE_DIR, exist_ok=True)

    # Initialize DB schema
    with app.app_context():
        try:
            if "init_db" in globals():
                init_db()
        except Exception as e:
            print(f"⚠️ Database init skipped: {e}")

    # Server settings
    port = 5000

    # Detect local IP address for network access
    try:
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
    except Exception:
        local_ip = "127.0.0.1"

    # Print URLs
    print("\n✅ App running at:")
    print(f"   Local:   http://127.0.0.1:{port}")
    print(f"   Network: http://{local_ip}:{port}\n")

    # Browser auto-open
    url = f"http://127.0.0.1:{port}/"
    is_exe = getattr(sys, "frozen", False)
    should_open_browser = (
        is_exe or os.environ.get("WERKZEUG_RUN_MAIN") == "true"
    )
    if should_open_browser:
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    # Run Flask app
    if is_exe:
        app.run(host="0.0.0.0", port=port, debug=False, use_reloader=False)
    else:
        app.run(host="0.0.0.0", port=port, debug=True, use_reloader=True)
