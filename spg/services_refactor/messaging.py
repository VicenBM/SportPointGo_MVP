from spg.db import db_session, fetch_all
from spg.services_refactor.user import has_coach_client_link

NON_CLIENT_MESSAGE_ROLES = {"coach", "admin"}
MESSAGE_PREVIEW_LIMIT = 84


def _normalize_message_content(content):
    return (content or "").strip()


def _build_message_preview(content, limit=MESSAGE_PREVIEW_LIMIT):
    normalized = " ".join((content or "").split())
    if len(normalized) <= limit:
        return normalized
    return normalized[: limit - 1].rstrip() + "…"


def _get_user_roles(user_ids):
    unique_ids = [user_id for user_id in dict.fromkeys(user_ids) if user_id]
    if not unique_ids:
        return {}

    placeholders = ", ".join("?" for _ in unique_ids)
    rows = fetch_all(
        f"SELECT id, role FROM users WHERE id IN ({placeholders})",
        unique_ids,
    )
    roles = {row["id"]: row["role"] for row in rows}
    return roles


def can_users_message(first_user_id, second_user_id):
    if not first_user_id or not second_user_id or first_user_id == second_user_id:
        return False

    roles = _get_user_roles([first_user_id, second_user_id])
    first_role = roles.get(first_user_id)
    second_role = roles.get(second_user_id)
    if not first_role or not second_role:
        return False

    if first_role == "client" and second_role in NON_CLIENT_MESSAGE_ROLES:
        return has_coach_client_link(second_user_id, first_user_id)
    if second_role == "client" and first_role in NON_CLIENT_MESSAGE_ROLES:
        return has_coach_client_link(first_user_id, second_user_id)
    return False


def get_messages(user_id, other_id=None):
    if other_id is not None:
        if not can_users_message(user_id, other_id):
            return []

        rows = fetch_all(
            """
            SELECT m.*, u.full_name AS sender_name
            FROM messages m
            JOIN users u ON m.sender_id = u.id
            WHERE (m.sender_id = ? AND m.receiver_id = ?)
               OR (m.sender_id = ? AND m.receiver_id = ?)
            ORDER BY m.sent_at ASC, m.id ASC
            """,
            (user_id, other_id, other_id, user_id),
        )
        return [dict(row) for row in rows]

    rows = fetch_all(
        """
        SELECT m.*, u.full_name AS sender_name
        FROM messages m
        JOIN users u ON m.sender_id = u.id
        WHERE m.receiver_id = ?
        ORDER BY m.sent_at DESC, m.id DESC
        """,
        (user_id,),
    )
    rows = [dict(row) for row in rows]
    return [row for row in rows if can_users_message(user_id, row["sender_id"])]


def send_message(sender_id, receiver_id, content):
    normalized_content = _normalize_message_content(content)
    if not normalized_content:
        return False, "El mensaje no puede estar vacío."
    if not can_users_message(sender_id, receiver_id):
        return False, "No tienes permiso para escribir a este contacto."

    with db_session(write=True) as cursor:
        cursor.execute(
            "INSERT INTO messages (sender_id, receiver_id, content) VALUES (?, ?, ?)",
            (sender_id, receiver_id, normalized_content),
        )
    return True, "Mensaje enviado."


def get_unread_message_count(user_id):
    rows = fetch_all(
        "SELECT sender_id FROM messages WHERE receiver_id = ? AND is_read = 0",
        (user_id,),
    )
    unread_count = sum(
        1 for row in rows if can_users_message(user_id, row["sender_id"])
    )
    return unread_count


def get_conversations(user_id):
    rows = fetch_all(
        """
        SELECT
            u.id,
            u.full_name,
            u.role,
            (
                SELECT m.sent_at
                FROM messages m
                WHERE (m.sender_id = ? AND m.receiver_id = u.id)
                   OR (m.sender_id = u.id AND m.receiver_id = ?)
                ORDER BY m.sent_at DESC, m.id DESC
                LIMIT 1
            ) AS last_message_at,
            (
                SELECT m.content
                FROM messages m
                WHERE (m.sender_id = ? AND m.receiver_id = u.id)
                   OR (m.sender_id = u.id AND m.receiver_id = ?)
                ORDER BY m.sent_at DESC, m.id DESC
                LIMIT 1
            ) AS last_message_content,
            (
                SELECT m.sender_id
                FROM messages m
                WHERE (m.sender_id = ? AND m.receiver_id = u.id)
                   OR (m.sender_id = u.id AND m.receiver_id = ?)
                ORDER BY m.sent_at DESC, m.id DESC
                LIMIT 1
            ) AS last_sender_id,
            (
                SELECT COUNT(*)
                FROM messages m
                WHERE m.sender_id = u.id AND m.receiver_id = ? AND m.is_read = 0
            ) AS unread_count
        FROM users u
        WHERE u.id IN (
            SELECT CASE WHEN m.sender_id = ? THEN m.receiver_id ELSE m.sender_id END
            FROM messages m
            WHERE m.sender_id = ? OR m.receiver_id = ?
        )
        ORDER BY last_message_at DESC, u.full_name ASC
        """,
        (
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
            user_id,
        ),
    )
    conversations = []
    for row in rows:
        item = dict(row)
        item["unread_count"] = item.get("unread_count") or 0
        item["unread"] = item["unread_count"] > 0
        item["last_message_preview"] = _build_message_preview(item.get("last_message_content"))
        item["last_message_is_mine"] = item.get("last_sender_id") == user_id
        conversations.append(item)
    return [row for row in conversations if can_users_message(user_id, row["id"])]


def mark_read(sender_id, receiver_id):
    if not can_users_message(sender_id, receiver_id):
        return False

    with db_session(write=True) as cursor:
        cursor.execute(
            "UPDATE messages SET is_read = 1 WHERE sender_id = ? AND receiver_id = ?",
            (sender_id, receiver_id),
        )
    return True
