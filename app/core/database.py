"""
数据库操作模块 —— 用户账号管理
使用 PyMySQL 连接 MySQL，bcrypt 加密密码
"""
import bcrypt
import pymysql
from app.config import MYSQL_HOST, MYSQL_PORT, MYSQL_USER, MYSQL_PASSWORD, MYSQL_DATABASE


def get_db_connection():
    return pymysql.connect(
        host=MYSQL_HOST,
        port=MYSQL_PORT,
        user=MYSQL_USER,
        password=MYSQL_PASSWORD,
        database=MYSQL_DATABASE,
        charset="utf8mb4",
        cursorclass=pymysql.cursors.DictCursor,
    )


def verify_user(username: str, password: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, username, password_hash, role FROM users WHERE username=%s", (username,))
            user = cursor.fetchone()
            if user and bcrypt.checkpw(password.encode("utf-8"), user["password_hash"].encode("utf-8")):
                return {"id": user["id"], "username": user["username"], "role": user["role"]}
            return None
    finally:
        conn.close()


def get_all_users():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, username, role, created_at FROM users ORDER BY id")
            return cursor.fetchall()
    finally:
        conn.close()


def create_user(username: str, password: str, role: str = "user"):
    password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (%s, %s, %s)",
                (username, password_hash, role),
            )
            conn.commit()
            return True
    except pymysql.err.IntegrityError:
        return False
    finally:
        conn.close()


def delete_user(username: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM users WHERE username=%s AND role='user'", (username,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def create_session(user_id: int, title: str = None):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO conversation_sessions (user_id, title) VALUES (%s, %s)",
                (user_id, title),
            )
            conn.commit()
            return cursor.lastrowid
    finally:
        conn.close()


def get_sessions_by_user(user_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT s.id, s.title, s.created_at, s.updated_at, 
                       COUNT(c.id) as message_count
                FROM conversation_sessions s
                LEFT JOIN conversations c ON s.id = c.session_id
                WHERE s.user_id=%s
                GROUP BY s.id
                ORDER BY s.updated_at DESC
            """, (user_id,))
            return cursor.fetchall()
    finally:
        conn.close()


def get_session_by_id(session_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, user_id, title, created_at FROM conversation_sessions WHERE id=%s", (session_id,))
            return cursor.fetchone()
    finally:
        conn.close()


def update_session_title(session_id: int, title: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE conversation_sessions SET title=%s WHERE id=%s", (title, session_id))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def delete_session(session_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("DELETE FROM conversation_sessions WHERE id=%s", (session_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def save_conversation(user_id: int, question: str, answer: str, sources: str = "", session_id: int = None):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if session_id:
                cursor.execute(
                    "INSERT INTO conversations (user_id, session_id, question, answer, sources) VALUES (%s, %s, %s, %s, %s)",
                    (user_id, session_id, question, answer, sources),
                )
            else:
                cursor.execute(
                    "INSERT INTO conversations (user_id, question, answer, sources) VALUES (%s, %s, %s, %s)",
                    (user_id, question, answer, sources),
                )
            conn.commit()
            return cursor.lastrowid
    finally:
        conn.close()


def get_conversations(user_id: int, limit: int = 50):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, question, answer, sources, created_at, session_id FROM conversations WHERE user_id=%s ORDER BY created_at DESC LIMIT %s",
                (user_id, limit),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def get_conversations_by_session(session_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, question, answer, sources, created_at FROM conversations WHERE session_id=%s ORDER BY created_at ASC",
                (session_id,),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def get_all_conversations(limit: int = 100):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT c.id, c.question, c.answer, c.sources, c.created_at, u.username FROM conversations c JOIN users u ON c.user_id=u.id ORDER BY c.created_at DESC LIMIT %s",
                (limit,),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def delete_conversation(conv_id: int, user_id: int = None):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            if user_id:
                cursor.execute("DELETE FROM conversations WHERE id=%s AND user_id=%s", (conv_id, user_id))
            else:
                cursor.execute("DELETE FROM conversations WHERE id=%s", (conv_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def get_crawl_schedule():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, interval_days, enabled, last_run_at, next_run_at FROM crawl_schedule LIMIT 1")
            return cursor.fetchone()
    finally:
        conn.close()


def update_crawl_schedule(interval_days: int, enabled: bool):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            from datetime import datetime, timedelta
            next_run_at = datetime.now() + timedelta(days=interval_days) if enabled else None
            cursor.execute(
                "UPDATE crawl_schedule SET interval_days=%s, enabled=%s, next_run_at=%s WHERE id=1",
                (interval_days, enabled, next_run_at)
            )
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def update_crawl_last_run():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT interval_days FROM crawl_schedule WHERE id=1")
            row = cursor.fetchone()
            if row:
                from datetime import datetime, timedelta
                next_run_at = datetime.now() + timedelta(days=row["interval_days"])
                cursor.execute(
                    "UPDATE crawl_schedule SET last_run_at=NOW(), next_run_at=%s WHERE id=1",
                    (next_run_at,)
                )
                conn.commit()
                return True
            return False
    finally:
        conn.close()


def get_all_sensitive_words():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT word FROM sensitive_words")
            rows = cursor.fetchall()
            return [row["word"] for row in rows]
    finally:
        conn.close()


def add_alert(user_id: int, question: str, matched_words: str):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "INSERT INTO alerts (user_id, question, matched_words) VALUES (%s, %s, %s)",
                (user_id, question, matched_words),
            )
            conn.commit()
            return cursor.lastrowid
    finally:
        conn.close()


def get_user_alert_count(user_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT COUNT(*) as count FROM alerts WHERE user_id=%s", (user_id,))
            row = cursor.fetchone()
            return row["count"] if row else 0
    finally:
        conn.close()


def get_all_alerts(limit: int = 100):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT a.id, a.user_id, a.question, a.matched_words, a.created_at, u.username FROM alerts a JOIN users u ON a.user_id=u.id ORDER BY a.created_at DESC LIMIT %s",
                (limit,),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def get_user_alerts(user_id: int, limit: int = 50):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute(
                "SELECT id, question, matched_words, created_at FROM alerts WHERE user_id=%s ORDER BY created_at DESC LIMIT %s",
                (user_id, limit),
            )
            return cursor.fetchall()
    finally:
        conn.close()


def freeze_user(user_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE users SET frozen=1 WHERE id=%s", (user_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def unfreeze_user(user_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("UPDATE users SET frozen=0 WHERE id=%s", (user_id,))
            conn.commit()
            return cursor.rowcount > 0
    finally:
        conn.close()


def get_user_by_id(user_id: int):
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("SELECT id, username, role, frozen FROM users WHERE id=%s", (user_id,))
            return cursor.fetchone()
    finally:
        conn.close()


def get_users_with_alert_counts():
    conn = get_db_connection()
    try:
        with conn.cursor() as cursor:
            cursor.execute("""
                SELECT u.id, u.username, u.role, u.frozen, 
                       COALESCE(alert_counts.count, 0) as alert_count
                FROM users u
                LEFT JOIN (SELECT user_id, COUNT(*) as count FROM alerts GROUP BY user_id) alert_counts
                ON u.id = alert_counts.user_id
                ORDER BY alert_count DESC
            """)
            return cursor.fetchall()
    finally:
        conn.close()
