import sqlite3
import os
from contextlib import contextmanager
from datetime import datetime

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DB_PATH = os.path.join(_PROJECT_ROOT, "sport_point_go.sqlite3")
SCHEMA_VERSION = "2026-04-14-assessments-v1"
SCHEMA_USER_VERSION = 20260414
_SCHEMA_READY = None

SQLITE_BUSY_TIMEOUT_MS = 5000
_SCALABILITY_INDEXES = {
    "idx_coach_clients_coach_status_client": """
        CREATE INDEX IF NOT EXISTS idx_coach_clients_coach_status_client
        ON coach_clients (coach_id, status, client_id)
    """,
    "idx_coach_clients_client_status_coach": """
        CREATE INDEX IF NOT EXISTS idx_coach_clients_client_status_coach
        ON coach_clients (client_id, status, coach_id)
    """,
    "idx_measurements_client_date": """
        CREATE INDEX IF NOT EXISTS idx_measurements_client_date
        ON measurements (client_id, date DESC, id DESC)
    """,
    "idx_messages_receiver_read_sender_sent": """
        CREATE INDEX IF NOT EXISTS idx_messages_receiver_read_sender_sent
        ON messages (receiver_id, is_read, sender_id, sent_at DESC, id DESC)
    """,
    "idx_messages_sender_receiver_sent": """
        CREATE INDEX IF NOT EXISTS idx_messages_sender_receiver_sent
        ON messages (sender_id, receiver_id, sent_at DESC, id DESC)
    """,
    "idx_login_tokens_user_expires": """
        CREATE INDEX IF NOT EXISTS idx_login_tokens_user_expires
        ON login_tokens (user_id, expires_at DESC)
    """,
    "idx_exercises_category_level": """
        CREATE INDEX IF NOT EXISTS idx_exercises_category_level
        ON exercises (category, level, name)
    """,
    "idx_workout_sessions_client_date": """
        CREATE INDEX IF NOT EXISTS idx_workout_sessions_client_date
        ON workout_sessions (client_id, date DESC, id DESC)
    """,
    "idx_workout_logs_session_set": """
        CREATE INDEX IF NOT EXISTS idx_workout_logs_session_set
        ON workout_logs (session_id, set_number, id)
    """,
    "idx_nutrition_logs_client_date": """
        CREATE INDEX IF NOT EXISTS idx_nutrition_logs_client_date
        ON nutrition_logs (client_id, date DESC, id DESC)
    """,
    "idx_daily_habits_client_date": """
        CREATE INDEX IF NOT EXISTS idx_daily_habits_client_date
        ON daily_habits (client_id, habit_date DESC, id DESC)
    """,
    "idx_weekly_checkins_client_week": """
        CREATE INDEX IF NOT EXISTS idx_weekly_checkins_client_week
        ON weekly_checkins (client_id, week_start DESC, id DESC)
    """,
    "idx_weekly_checkins_review_queue": """
        CREATE INDEX IF NOT EXISTS idx_weekly_checkins_review_queue
        ON weekly_checkins (client_id, reviewed_at, updated_at DESC, created_at DESC)
    """,
    "idx_client_notes_coach_client_state": """
        CREATE INDEX IF NOT EXISTS idx_client_notes_coach_client_state
        ON client_notes (coach_id, client_id, is_archived, is_pinned DESC, updated_at DESC, id DESC)
    """,
    "idx_client_followups_coach_client_status_due": """
        CREATE INDEX IF NOT EXISTS idx_client_followups_coach_client_status_due
        ON client_followups (coach_id, client_id, status, due_date ASC, priority, id DESC)
    """,
    "idx_client_followups_due_queue": """
        CREATE INDEX IF NOT EXISTS idx_client_followups_due_queue
        ON client_followups (coach_id, status, due_date ASC, client_id, id DESC)
    """,
    "idx_audit_logs_coach_created": """
        CREATE INDEX IF NOT EXISTS idx_audit_logs_coach_created
        ON audit_logs (coach_id, created_at DESC, id DESC)
    """,
    "idx_audit_logs_target_created": """
        CREATE INDEX IF NOT EXISTS idx_audit_logs_target_created
        ON audit_logs (target_user_id, created_at DESC, id DESC)
    """,
    "idx_plans_client_type_active": """
        CREATE INDEX IF NOT EXISTS idx_plans_client_type_active
        ON plans (client_id, type, is_active, created_at DESC)
    """,
    "idx_assessment_sessions_client_date": """
        CREATE INDEX IF NOT EXISTS idx_assessment_sessions_client_date
        ON assessment_sessions (client_id, assessed_at DESC, id DESC)
    """,
    "idx_assessment_sessions_coach_client_date": """
        CREATE INDEX IF NOT EXISTS idx_assessment_sessions_coach_client_date
        ON assessment_sessions (coach_id, client_id, assessed_at DESC, id DESC)
    """,
    "idx_assessment_results_assessment_display": """
        CREATE INDEX IF NOT EXISTS idx_assessment_results_assessment_display
        ON assessment_results (assessment_id, display_order, id)
    """,
    "idx_users_brand_slug_unique": """
        CREATE UNIQUE INDEX IF NOT EXISTS idx_users_brand_slug_unique
        ON users (brand_slug)
        WHERE brand_slug IS NOT NULL
    """,
}

EXERCISE_SEED_DATA = [
    ("Sentadillas", "Piernas", "Principiante", "Ninguno / Barra"),
    ("Press Banca", "Pecho", "Intermedio", "Banco / Barra"),
    ("Remo con Mancuerna", "Espalda", "Principiante", "Mancuerna"),
    ("Peso Muerto", "Piernas/Espalda", "Avanzado", "Barra"),
    ("Press Militar", "Hombros", "Intermedio", "Barra / Mancuerna"),
    ("Flexiones", "Pecho", "Principiante", "Ninguno"),
    ("Dominadas", "Espalda", "Avanzado", "Barra dominadas"),
    ("Zancadas", "Piernas", "Principiante", "Ninguno"),
    ("Plancha Abdominal", "Core", "Principiante", "Ninguno"),
    ("Curl de Bíceps", "Brazos", "Principiante", "Mancuerna"),
    ("Hip Thrust", "Glúteos", "Intermedio", "Banco / Barra"),
    ("Puente de Glúteo", "Glúteos", "Principiante", "Ninguno / Banda"),
    ("Abducción de Cadera con Banda", "Glúteos", "Principiante", "Banda elástica"),
    ("Sentadilla Búlgara", "Piernas", "Intermedio", "Banco / Mancuernas"),
    ("Prensa de Piernas", "Piernas", "Intermedio", "Máquina"),
    ("Curl Femoral Tumbado", "Piernas", "Intermedio", "Máquina"),
    ("Elevaciones de Gemelos", "Piernas", "Principiante", "Máquina / Mancuernas"),
    ("Jalón al Pecho", "Espalda", "Principiante", "Polea"),
    ("Remo Sentado en Polea", "Espalda", "Principiante", "Polea"),
    ("Face Pull", "Hombros", "Intermedio", "Polea"),
    ("Elevaciones Laterales", "Hombros", "Principiante", "Mancuernas"),
    ("Fondos en Paralelas", "Pecho", "Avanzado", "Paralelas"),
    ("Aperturas con Mancuernas", "Pecho", "Principiante", "Banco / Mancuernas"),
    ("Extensiones de Tríceps en Polea", "Brazos", "Principiante", "Polea"),
    ("Press Francés", "Brazos", "Intermedio", "Barra Z / Mancuernas"),
    ("Dead Bug", "Core", "Principiante", "Ninguno"),
    ("Russian Twist", "Core", "Principiante", "Disco / Ninguno"),
    ("Bird Dog", "Movilidad", "Principiante", "Ninguno"),
    ("Movilidad de Cadera 90/90", "Movilidad", "Principiante", "Ninguno"),
    ("Remo Ergómetro", "Cardio", "Intermedio", "Máquina de remo"),
]


def _column_exists(cursor, table_name, column_name):
    cursor.execute(f"PRAGMA table_info({table_name})")
    return any(row[1] == column_name for row in cursor.fetchall())


def _get_schema_cache_key(path=None):
    current_path = DB_PATH if path is None else path
    if current_path == ":memory:":
        return current_path
    return os.path.abspath(current_path)


def _configure_connection(conn):
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.execute(f"PRAGMA busy_timeout = {SQLITE_BUSY_TIMEOUT_MS}")
    conn.execute("PRAGMA synchronous = NORMAL")
    if DB_PATH != ":memory:":
        try:
            conn.execute("PRAGMA journal_mode = WAL")
        except sqlite3.DatabaseError:
            pass
    return conn


def _ensure_scalability_indexes(cursor):
    for statement in _SCALABILITY_INDEXES.values():
        cursor.execute(statement)


def get_connection():
    """Returns a connection to the SQLite database."""
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    return _configure_connection(conn)


@contextmanager
def db_session(*, write=False, ensure_schema_ready=True):
    """Managed database session with centralized commit/rollback/close handling."""
    if ensure_schema_ready:
        ensure_schema()
    conn = get_connection()
    cursor = conn.cursor()
    try:
        yield cursor
        if write:
            conn.commit()
    except Exception:
        if write:
            conn.rollback()
        raise
    finally:
        conn.close()


def fetch_one(sql, params=()):
    with db_session() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchone()


def fetch_all(sql, params=()):
    with db_session() as cursor:
        cursor.execute(sql, params)
        return cursor.fetchall()


def ensure_schema():
    global _SCHEMA_READY
    current_key = _get_schema_cache_key()
    if _SCHEMA_READY == current_key and _schema_user_version() == SCHEMA_USER_VERSION:
        return
    init_db()


def init_db():
    """Initializes the database with the required schema."""
    global _SCHEMA_READY
    conn = get_connection()
    cursor = conn.cursor()

    # 1. Users Table
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        email TEXT UNIQUE NOT NULL,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL, -- 'admin', 'coach', 'client'
        full_name TEXT NOT NULL,
        brand_name TEXT,
        brand_slug TEXT,
        brand_logo TEXT,
        brand_tagline TEXT,
        brand_accent_color TEXT,
        subscription_status TEXT,
        billing_cycle TEXT,
        trial_started_at DATE,
        trial_ends_at DATE,
        subscription_renews_at DATE,
        parq_data TEXT, -- JSON string for PAR-Q assessment
        goal TEXT,
        physical_data TEXT, -- JSON string for initial physical stats
        profile_image TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    if not _column_exists(cursor, "users", "password_reset_required"):
        cursor.execute("ALTER TABLE users ADD COLUMN password_reset_required INTEGER DEFAULT 0")
    if not _column_exists(cursor, "users", "password_changed_at"):
        cursor.execute("ALTER TABLE users ADD COLUMN password_changed_at DATETIME")
    if not _column_exists(cursor, "users", "brand_name"):
        cursor.execute("ALTER TABLE users ADD COLUMN brand_name TEXT")
    if not _column_exists(cursor, "users", "brand_slug"):
        cursor.execute("ALTER TABLE users ADD COLUMN brand_slug TEXT")
    if not _column_exists(cursor, "users", "brand_logo"):
        cursor.execute("ALTER TABLE users ADD COLUMN brand_logo TEXT")
    if not _column_exists(cursor, "users", "brand_tagline"):
        cursor.execute("ALTER TABLE users ADD COLUMN brand_tagline TEXT")
    if not _column_exists(cursor, "users", "brand_accent_color"):
        cursor.execute("ALTER TABLE users ADD COLUMN brand_accent_color TEXT")
    if not _column_exists(cursor, "users", "subscription_status"):
        cursor.execute("ALTER TABLE users ADD COLUMN subscription_status TEXT")
    if not _column_exists(cursor, "users", "billing_cycle"):
        cursor.execute("ALTER TABLE users ADD COLUMN billing_cycle TEXT")
    if not _column_exists(cursor, "users", "trial_started_at"):
        cursor.execute("ALTER TABLE users ADD COLUMN trial_started_at DATE")
    if not _column_exists(cursor, "users", "trial_ends_at"):
        cursor.execute("ALTER TABLE users ADD COLUMN trial_ends_at DATE")
    if not _column_exists(cursor, "users", "subscription_renews_at"):
        cursor.execute("ALTER TABLE users ADD COLUMN subscription_renews_at DATE")
    if not _column_exists(cursor, "users", "profile_image"):
        cursor.execute("ALTER TABLE users ADD COLUMN profile_image TEXT")

    cursor.execute("""
        UPDATE users
        SET brand_accent_color = COALESCE(brand_accent_color, '#c0e22a')
        WHERE role IN ('coach', 'admin')
    """)
    cursor.execute("""
        UPDATE users
        SET subscription_status = COALESCE(subscription_status, 'active'),
            billing_cycle = COALESCE(billing_cycle, 'monthly')
        WHERE role IN ('coach', 'admin')
    """)

    # 2. Coach-Client Relations
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS coach_clients (
        coach_id INTEGER,
        client_id INTEGER,
        status TEXT DEFAULT 'active', -- 'active', 'pending', 'inactive'
        linked_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        PRIMARY KEY (coach_id, client_id),
        FOREIGN KEY (coach_id) REFERENCES users(id),
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 3. Measurements (Progress Tracking)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS measurements (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        weight REAL,
        waist REAL,
        hip REAL,
        fat_pct REAL,
        date DATE DEFAULT CURRENT_DATE,
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 4. Physical Tests (Evaluations)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS tests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        test_type TEXT, -- 'strength', 'cardio', etc.
        value TEXT,
        date DATE DEFAULT CURRENT_DATE,
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 5. Plans (Workouts & Nutrition)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS plans (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        coach_id INTEGER,
        type TEXT, -- 'workout', 'nutrition'
        content TEXT, -- Markdown or JSON content
        source_plan_id INTEGER,
        is_active INTEGER DEFAULT 1,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES users(id),
        FOREIGN KEY (coach_id) REFERENCES users(id),
        FOREIGN KEY (source_plan_id) REFERENCES plans(id)
    )
    """)
    if not _column_exists(cursor, "plans", "source_plan_id"):
        cursor.execute("ALTER TABLE plans ADD COLUMN source_plan_id INTEGER")

    # 6. Messages
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        sender_id INTEGER,
        receiver_id INTEGER,
        content TEXT,
        is_read INTEGER DEFAULT 0,
        sent_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (sender_id) REFERENCES users(id),
        FOREIGN KEY (receiver_id) REFERENCES users(id)
    )
    """)

    # 7. Login Tokens (Session Persistence)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS login_tokens (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        token TEXT UNIQUE,
        expires_at DATETIME,
        FOREIGN KEY (user_id) REFERENCES users(id)
    )
    """)

    # 8. Exercises Library
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS exercises (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT UNIQUE NOT NULL,
        category TEXT NOT NULL, -- 'Piernas', 'Pecho', 'Espalda', 'Hombros', 'Brazos', 'Core'
        level TEXT DEFAULT 'Principiante', -- 'Principiante', 'Intermedio', 'Avanzado'
        equipment TEXT,
        video_url TEXT,
        instructions TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP
    )
    """)

    # 9. Workout Sessions (Actual instances of a workout performed by a client)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS workout_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        plan_id INTEGER, -- Link to the plan if it was based on one
        name TEXT, -- e.g., 'Full Body A'
        date DATETIME DEFAULT CURRENT_TIMESTAMP,
        duration_mins INTEGER,
        notes TEXT,
        FOREIGN KEY (client_id) REFERENCES users(id),
        FOREIGN KEY (plan_id) REFERENCES plans(id)
    )
    """)

    # 10. Workout Logs (Exercises performed within a session)
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS workout_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        session_id INTEGER,
        exercise_id INTEGER,
        set_number INTEGER,
        reps INTEGER,
        weight REAL,
        rpe INTEGER, -- Rate of Perceived Exertion (1-10)
        rest_seconds INTEGER,
        FOREIGN KEY (session_id) REFERENCES workout_sessions(id),
        FOREIGN KEY (exercise_id) REFERENCES exercises(id)
    )
    """)

    # 11. Nutrition Logs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS nutrition_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER,
        date DATE DEFAULT CURRENT_DATE,
        calories INTEGER,
        protein REAL,
        carbs REAL,
        fats REAL,
        day_context TEXT,
        adherence_score INTEGER,
        water_liters REAL,
        hunger_level INTEGER,
        meals_out INTEGER,
        protein_target_met INTEGER,
        notes TEXT,
        coach_comment TEXT,
        reviewed_at DATETIME,
        reviewed_by INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (client_id) REFERENCES users(id),
        FOREIGN KEY (reviewed_by) REFERENCES users(id)
    )
    """)
    if not _column_exists(cursor, "nutrition_logs", "day_context"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN day_context TEXT")
    if not _column_exists(cursor, "nutrition_logs", "adherence_score"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN adherence_score INTEGER")
    if not _column_exists(cursor, "nutrition_logs", "water_liters"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN water_liters REAL")
    if not _column_exists(cursor, "nutrition_logs", "hunger_level"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN hunger_level INTEGER")
    if not _column_exists(cursor, "nutrition_logs", "meals_out"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN meals_out INTEGER")
    if not _column_exists(cursor, "nutrition_logs", "protein_target_met"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN protein_target_met INTEGER")
    if not _column_exists(cursor, "nutrition_logs", "coach_comment"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN coach_comment TEXT")
    if not _column_exists(cursor, "nutrition_logs", "reviewed_at"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN reviewed_at DATETIME")
    if not _column_exists(cursor, "nutrition_logs", "reviewed_by"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN reviewed_by INTEGER")
    if not _column_exists(cursor, "nutrition_logs", "created_at"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN created_at DATETIME")
    if not _column_exists(cursor, "nutrition_logs", "updated_at"):
        cursor.execute("ALTER TABLE nutrition_logs ADD COLUMN updated_at DATETIME")

    # 12. Daily Habits
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS daily_habits (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        habit_date DATE NOT NULL,
        hydration_ok INTEGER DEFAULT 0,
        protein_ok INTEGER DEFAULT 0,
        steps_ok INTEGER DEFAULT 0,
        sleep_routine_ok INTEGER DEFAULT 0,
        mobility_ok INTEGER DEFAULT 0,
        notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (client_id, habit_date),
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 13. Weekly Check-ins
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS weekly_checkins (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        week_start DATE NOT NULL,
        energy_level INTEGER NOT NULL,
        adherence_training INTEGER NOT NULL,
        adherence_nutrition INTEGER NOT NULL,
        sleep_hours REAL,
        stress_level INTEGER NOT NULL,
        notes TEXT,
        coach_comment TEXT,
        coach_focus TEXT DEFAULT 'maintain',
        reviewed_at DATETIME,
        reviewed_by INTEGER,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (client_id, week_start),
        FOREIGN KEY (client_id) REFERENCES users(id),
        FOREIGN KEY (reviewed_by) REFERENCES users(id)
    )
    """)
    if not _column_exists(cursor, "weekly_checkins", "coach_comment"):
        cursor.execute("ALTER TABLE weekly_checkins ADD COLUMN coach_comment TEXT")
    if not _column_exists(cursor, "weekly_checkins", "coach_focus"):
        cursor.execute("ALTER TABLE weekly_checkins ADD COLUMN coach_focus TEXT DEFAULT 'maintain'")
    if not _column_exists(cursor, "weekly_checkins", "reviewed_at"):
        cursor.execute("ALTER TABLE weekly_checkins ADD COLUMN reviewed_at DATETIME")
    if not _column_exists(cursor, "weekly_checkins", "reviewed_by"):
        cursor.execute("ALTER TABLE weekly_checkins ADD COLUMN reviewed_by INTEGER")

    # 14. Client Notes
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS client_notes (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        coach_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        content TEXT NOT NULL,
        category TEXT DEFAULT 'general',
        priority TEXT DEFAULT 'normal',
        is_pinned INTEGER DEFAULT 0,
        is_archived INTEGER DEFAULT 0,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (coach_id) REFERENCES users(id),
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 15. Client Follow-ups
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS client_followups (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        coach_id INTEGER NOT NULL,
        client_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT,
        due_date DATE NOT NULL,
        priority TEXT DEFAULT 'normal',
        status TEXT DEFAULT 'open',
        completed_at DATETIME,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (coach_id) REFERENCES users(id),
        FOREIGN KEY (client_id) REFERENCES users(id)
    )
    """)

    # 16. Audit Logs
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS audit_logs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        actor_user_id INTEGER,
        target_user_id INTEGER,
        coach_id INTEGER,
        action TEXT NOT NULL,
        detail TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (actor_user_id) REFERENCES users(id),
        FOREIGN KEY (target_user_id) REFERENCES users(id),
        FOREIGN KEY (coach_id) REFERENCES users(id)
    )
    """)

    # 17. Assessment Sessions
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assessment_sessions (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        client_id INTEGER NOT NULL,
        coach_id INTEGER NOT NULL,
        assessment_number INTEGER NOT NULL,
        assessed_at DATE NOT NULL,
        birth_date DATE,
        sex TEXT,
        age_years INTEGER,
        objective_main TEXT,
        habitual_activity TEXT,
        pathologies TEXT,
        medications TEXT,
        next_review_at DATE,
        notes TEXT,
        created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        updated_at DATETIME DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (client_id, assessment_number),
        FOREIGN KEY (client_id) REFERENCES users(id),
        FOREIGN KEY (coach_id) REFERENCES users(id)
    )
    """)

    # 18. Assessment Results
    cursor.execute("""
    CREATE TABLE IF NOT EXISTS assessment_results (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        assessment_id INTEGER NOT NULL,
        metric_key TEXT NOT NULL,
        metric_label TEXT NOT NULL,
        section_key TEXT NOT NULL,
        unit TEXT,
        value_num REAL,
        value_text TEXT,
        classification TEXT,
        display_order INTEGER DEFAULT 0,
        is_derived INTEGER DEFAULT 0,
        UNIQUE (assessment_id, metric_key),
        FOREIGN KEY (assessment_id) REFERENCES assessment_sessions(id) ON DELETE CASCADE
    )
    """)

    _ensure_scalability_indexes(cursor)
    cursor.execute(f"PRAGMA user_version = {SCHEMA_USER_VERSION}")

    conn.commit()
    conn.close()
    _SCHEMA_READY = _get_schema_cache_key()


def _schema_user_version():
    conn = get_connection()
    try:
        cursor = conn.cursor()
        cursor.execute("PRAGMA user_version")
        row = cursor.fetchone()
        return int(row[0]) if row else 0
    finally:
        conn.close()


def seed_data():
    """Seeds the database with initial exercise data."""
    ensure_schema()
    conn = get_connection()
    cursor = conn.cursor()
    cursor.executemany(
        "INSERT OR IGNORE INTO exercises (name, category, level, equipment) VALUES (?, ?, ?, ?)",
        EXERCISE_SEED_DATA,
    )
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    seed_data()
    print("Database initialized and seeded successfully.")
