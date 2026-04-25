import sqlite3
from spg.db import db_session, fetch_all, fetch_one
from spg.services_refactor.audit import log_audit_event
from spg.services_refactor.validation import ValidationError, clean_text, parse_choice, parse_http_url


DEFAULT_EXERCISE_CATEGORIES = [
    "Piernas",
    "Pecho",
    "Espalda",
    "Core",
    "Hombros",
    "Brazos",
    "Glúteos",
    "Movilidad",
    "Cardio",
]

EXERCISE_LEVELS = [
    "Principiante",
    "Intermedio",
    "Avanzado",
]

RESOURCE_FILTER_OPTIONS = {
    "Todos": None,
    "Con vídeo": "video",
    "Con instrucciones": "instructions",
}


def _normalize_exercise_payload(name, equipment=None, video_url=None, instructions=None):
    normalized_name = clean_text(name, field_label="El nombre del ejercicio", required=True, max_length=120)
    normalized_equipment = clean_text(equipment, field_label="El equipamiento", max_length=160)
    normalized_instructions = clean_text(
        instructions,
        field_label="Las instrucciones",
        multiline=True,
        max_length=1200,
    )
    normalized_video_url = parse_http_url(video_url, field_label="La URL del vídeo", required=False)
    return {
        "name": normalized_name,
        "equipment": normalized_equipment,
        "instructions": normalized_instructions,
        "video_url": normalized_video_url,
    }


def get_exercise_categories():
    rows = fetch_all("SELECT DISTINCT category FROM exercises WHERE category IS NOT NULL AND category != '' ORDER BY category ASC")
    categories = [row["category"] for row in rows]

    ordered = []
    for category in DEFAULT_EXERCISE_CATEGORIES + categories:
        if category and category not in ordered:
            ordered.append(category)
    return ordered

def get_exercises(query=None, category=None, level=None, resource_filter=None):
    """Retrieves exercises from the database with lightweight filtering for UI views."""
    sql = "SELECT * FROM exercises WHERE 1=1"
    params = []

    if category and category not in {"Todos", "Todas"}:
        sql += " AND category = ?"
        params.append(category)

    if level and level != "Todos":
        sql += " AND level = ?"
        params.append(level)

    if query:
        normalized_query = f"%{' '.join(str(query).strip().split())}%"
        sql += " AND (name LIKE ? OR category LIKE ? OR level LIKE ? OR equipment LIKE ? OR instructions LIKE ?)"
        params.extend([normalized_query] * 5)

    if resource_filter == "video":
        sql += " AND video_url IS NOT NULL AND TRIM(video_url) != ''"
    elif resource_filter == "instructions":
        sql += " AND instructions IS NOT NULL AND TRIM(instructions) != ''"

    sql += """
        ORDER BY
            category ASC,
            CASE level
                WHEN 'Principiante' THEN 1
                WHEN 'Intermedio' THEN 2
                WHEN 'Avanzado' THEN 3
                ELSE 4
            END ASC,
            name ASC
    """
    rows = fetch_all(sql, params)
    return [dict(row) for row in rows]

def add_exercise(name, category, level="Principiante", equipment=None, video_url=None, instructions=None, actor_user_id=None):
    """Adds a new exercise to the library."""
    try:
        normalized_category = clean_text(category, field_label="La categoría", required=True, max_length=80)
        normalized_level = parse_choice(level, EXERCISE_LEVELS, field_label="El nivel")
        normalized = _normalize_exercise_payload(name, equipment, video_url, instructions)
    except ValidationError:
        return False

    try:
        with db_session(write=True) as cursor:
            cursor.execute("""
                INSERT INTO exercises (name, category, level, equipment, video_url, instructions)
                VALUES (?, ?, ?, ?, ?, ?)
            """, (
                normalized["name"],
                normalized_category,
                normalized_level,
                normalized["equipment"],
                normalized["video_url"],
                normalized["instructions"],
            ))
        log_audit_event(
            "add_exercise",
            actor_user_id=actor_user_id,
            coach_id=actor_user_id,
            detail=f"Ejercicio añadido: {normalized['name']}.",
        )
        return True
    except sqlite3.DatabaseError as e:
        print(f"Error adding exercise: {e}")
        return False

def update_exercise(exercise_id, name, category, level="Principiante", equipment=None, video_url=None, instructions=None, actor_user_id=None):
    """Updates an existing exercise in the library."""
    try:
        normalized_category = clean_text(category, field_label="La categoría", required=True, max_length=80)
        normalized_level = parse_choice(level, EXERCISE_LEVELS, field_label="El nivel")
        normalized = _normalize_exercise_payload(name, equipment, video_url, instructions)
    except ValidationError:
        return False

    try:
        with db_session(write=True) as cursor:
            cursor.execute(
                """
                UPDATE exercises
                SET name = ?, category = ?, level = ?, equipment = ?, video_url = ?, instructions = ?
                WHERE id = ?
                """,
                (
                    normalized["name"],
                    normalized_category,
                    normalized_level,
                    normalized["equipment"],
                    normalized["video_url"],
                    normalized["instructions"],
                    exercise_id,
                ),
            )
            changed = cursor.rowcount
        if not changed:
            return False
        log_audit_event(
            "update_exercise",
            actor_user_id=actor_user_id,
            coach_id=actor_user_id,
            detail=f"Ejercicio actualizado: {normalized['name']}.",
        )
        return True
    except sqlite3.DatabaseError as e:
        print(f"Error updating exercise: {e}")
        return False

def delete_exercise(exercise_id, actor_user_id=None):
    """Deletes an exercise from the library."""
    with db_session(write=True) as cursor:
        cursor.execute("SELECT name FROM exercises WHERE id = ?", (exercise_id,))
        exercise = cursor.fetchone()
        cursor.execute("DELETE FROM exercises WHERE id = ?", (exercise_id,))
    if exercise:
        log_audit_event(
            "delete_exercise",
            actor_user_id=actor_user_id,
            coach_id=actor_user_id,
            detail=f"Ejercicio eliminado: {exercise['name']}.",
        )
