import glob
import os
import sqlite3
import time

from core.config import BACKUP_EVERY_DAYS, BACKUP_FOLDER, BACKUP_KEEP, DB_PATH
from core.crypto_utils import decrypt_text, encrypt_bytes, encrypt_text


def open_database():
    return sqlite3.connect(DB_PATH)


def create_table():
    connection = open_database()
    connection.execute("""CREATE TABLE IF NOT EXISTS conversation(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_text TEXT,
    assistant_text TEXT
    )""")
    connection.execute("""CREATE TABLE IF NOT EXISTS facts(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    fact_text TEXT,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    connection.execute("""CREATE TABLE IF NOT EXISTS reminders(
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    reminder_text TEXT,
    due_at TEXT,
    notified INTEGER DEFAULT 0,
    created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )""")
    # Lembretes que se repetem: "daily" ou "w0".."w6" (segunda..domingo).
    # Coluna nova, vazia nos lembretes antigos - nenhum dado é alterado.
    columns = [row[1] for row in connection.execute("PRAGMA table_info(reminders)")]
    if "repeat" not in columns:
        connection.execute("ALTER TABLE reminders ADD COLUMN repeat TEXT")
    connection.commit()
    connection.close()


def save_conversation(user_text, assistant_text):
    connection = open_database()
    connection.execute(
        "INSERT INTO conversation (user_text, assistant_text) VALUES (?, ?)",
        (encrypt_text(user_text), encrypt_text(assistant_text))
    )
    connection.commit()
    connection.close()


def fetch_all_conversations():
    connection = open_database()
    cursor = connection.execute("SELECT id, user_text, assistant_text FROM conversation ORDER BY id")
    rows = cursor.fetchall()
    connection.close()
    return [
        (conversation_id, decrypt_text(user_text), decrypt_text(assistant_text))
        for conversation_id, user_text, assistant_text in rows
    ]


def delete_conversation(conversation_id):
    """Apaga uma memória (par pergunta/resposta) específica, pelo id mostrado
    na galáxia de memória. Não afeta fatos nem lembretes - são tabelas
    separadas."""
    connection = open_database()
    connection.execute("DELETE FROM conversation WHERE id = ?", (conversation_id,))
    connection.commit()
    connection.close()


def delete_all_conversations():
    """Apaga toda a memória de conversas (usado pelo botão "apagar tudo" da
    galáxia). Fatos e lembretes não são tocados."""
    connection = open_database()
    connection.execute("DELETE FROM conversation")
    connection.commit()
    connection.close()


def save_fact(fact_text):
    connection = open_database()
    connection.execute(
        "INSERT INTO facts (fact_text) VALUES (?)",
        (encrypt_text(fact_text),)
    )
    connection.commit()
    connection.close()


def fetch_all_facts():
    connection = open_database()
    cursor = connection.execute("SELECT id, fact_text, created_at FROM facts ORDER BY id DESC")
    rows = cursor.fetchall()
    connection.close()
    return [(fact_id, decrypt_text(fact_text), created_at) for fact_id, fact_text, created_at in rows]


def delete_fact(fact_id):
    connection = open_database()
    connection.execute("DELETE FROM facts WHERE id = ?", (fact_id,))
    connection.commit()
    connection.close()


def save_reminder(reminder_text, due_at_iso, repeat=None):
    connection = open_database()
    connection.execute(
        "INSERT INTO reminders (reminder_text, due_at, repeat) VALUES (?, ?, ?)",
        (encrypt_text(reminder_text), due_at_iso, repeat)
    )
    connection.commit()
    connection.close()


def fetch_due_reminders(now_iso):
    connection = open_database()
    cursor = connection.execute(
        "SELECT id, reminder_text, due_at, repeat FROM reminders WHERE notified = 0 AND due_at <= ?",
        (now_iso,)
    )
    rows = cursor.fetchall()
    connection.close()
    return [(reminder_id, decrypt_text(text), due_at, repeat) for reminder_id, text, due_at, repeat in rows]


def reschedule_reminder(reminder_id, due_at_iso):
    connection = open_database()
    connection.execute("UPDATE reminders SET due_at = ? WHERE id = ?", (due_at_iso, reminder_id))
    connection.commit()
    connection.close()


def fetch_reminders_between(start_iso, end_iso):
    connection = open_database()
    cursor = connection.execute(
        "SELECT reminder_text, due_at FROM reminders WHERE due_at >= ? AND due_at < ? ORDER BY due_at",
        (start_iso, end_iso)
    )
    rows = cursor.fetchall()
    connection.close()
    return [(decrypt_text(reminder_text), due_at) for reminder_text, due_at in rows]


def mark_reminder_notified(reminder_id):
    connection = open_database()
    connection.execute(
        "UPDATE reminders SET notified = 1 WHERE id = ?",
        (reminder_id,)
    )
    connection.commit()
    connection.close()


def fetch_pending_reminders():
    """Lembretes que ainda não tocaram, do mais próximo ao mais distante."""
    connection = open_database()
    cursor = connection.execute(
        "SELECT id, reminder_text, due_at, repeat FROM reminders WHERE notified = 0 ORDER BY due_at"
    )
    rows = cursor.fetchall()
    connection.close()
    return [(reminder_id, decrypt_text(text), due_at, repeat) for reminder_id, text, due_at, repeat in rows]


def delete_reminder(reminder_id):
    connection = open_database()
    connection.execute("DELETE FROM reminders WHERE id = ?", (reminder_id,))
    connection.commit()
    connection.close()


def backup_if_due(now=None):
    """Faz o backup semanal se o último tiver mais de BACKUP_EVERY_DAYS dias.
    Usa a API de backup do SQLite (cópia consistente mesmo com o Nico
    gravando) e criptografa o arquivo inteiro. Devolve o caminho ou None."""
    now = time.time() if now is None else now
    os.makedirs(BACKUP_FOLDER, exist_ok=True)
    existing = sorted(glob.glob(os.path.join(BACKUP_FOLDER, "auto_*.db.enc")))
    if existing and now - os.path.getmtime(existing[-1]) < BACKUP_EVERY_DAYS * 86400:
        return None

    temp_path = os.path.join(BACKUP_FOLDER, "_tmp_backup.db")
    source = open_database()
    target = sqlite3.connect(temp_path)
    try:
        source.backup(target)
    finally:
        target.close()
        source.close()
    try:
        with open(temp_path, "rb") as handle:
            data = encrypt_bytes(handle.read())
    finally:
        os.remove(temp_path)
    path = os.path.join(BACKUP_FOLDER, time.strftime("auto_%Y%m%d_%H%M%S.db.enc", time.localtime(now)))
    with open(path, "wb") as handle:
        handle.write(data)

    for old in sorted(glob.glob(os.path.join(BACKUP_FOLDER, "auto_*.db.enc")))[:-BACKUP_KEEP]:
        os.remove(old)
    return path


def backup_loop(check_interval_seconds=6 * 3600):
    while True:
        try:
            path = backup_if_due()
            if path:
                print("Database backup saved:", path)
        except Exception as error:
            print("Database backup failed:", error)
        time.sleep(check_interval_seconds)
