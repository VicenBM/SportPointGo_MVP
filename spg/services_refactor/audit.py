from spg.db import db_session, fetch_all


def log_audit_event(action, actor_user_id=None, target_user_id=None, coach_id=None, detail=None):
    with db_session(write=True) as cursor:
        cursor.execute("""
            INSERT INTO audit_logs (actor_user_id, target_user_id, coach_id, action, detail)
            VALUES (?, ?, ?, ?, ?)
        """, (actor_user_id, target_user_id, coach_id, action, detail))
    return True


def get_coach_audit_logs(coach_id, limit=30):
    rows = fetch_all("""
        SELECT
            a.*,
            actor.full_name AS actor_name,
            target.full_name AS target_name
        FROM audit_logs a
        LEFT JOIN users actor ON actor.id = a.actor_user_id
        LEFT JOIN users target ON target.id = a.target_user_id
        WHERE a.coach_id = ?
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ?
    """, (coach_id, limit))
    return [dict(row) for row in rows]


def get_client_audit_logs(client_id, limit=20):
    rows = fetch_all("""
        SELECT
            a.*,
            actor.full_name AS actor_name,
            target.full_name AS target_name
        FROM audit_logs a
        LEFT JOIN users actor ON actor.id = a.actor_user_id
        LEFT JOIN users target ON target.id = a.target_user_id
        WHERE a.target_user_id = ? OR a.actor_user_id = ?
        ORDER BY a.created_at DESC, a.id DESC
        LIMIT ?
    """, (client_id, client_id, limit))
    return [dict(row) for row in rows]
