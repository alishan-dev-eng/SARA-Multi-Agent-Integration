"""SQL Server storage layer for JARVIS.

The application treats the database as optional: database failures should not
prevent ordinary AI chat or desktop commands from working.
"""

import os
from contextlib import contextmanager
try:
    import pyodbc
except ImportError:  # Keep the desktop assistant launchable without SQL support.
    pyodbc = None

CONNECTION_STRING = os.getenv(
    "JARVIS_SQL_CONNECTION",
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=JARVIS_DB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)


def get_connection():
    """Open a short-timeout SQL Server connection."""
    if pyodbc is None:
        raise RuntimeError("pyodbc is not installed. Run install.bat to enable SQL memory.")
    return pyodbc.connect(CONNECTION_STRING, timeout=5)


@contextmanager
def _connection_scope():
    """Commit on success and always close the ODBC connection."""
    conn = get_connection()
    try:
        yield conn
        conn.commit()
    except Exception:
        try:
            conn.rollback()
        except Exception:
            pass
        raise
    finally:
        conn.close()


def save_memory(category, memory_text):
    category = str(category or "Personal").strip() or "Personal"
    memory_text = str(memory_text or "").strip()
    if not memory_text:
        raise ValueError("Memory text cannot be empty.")
    with _connection_scope() as conn:
        conn.cursor().execute(
            "INSERT INTO PersonalMemory (Category, MemoryText) VALUES (?, ?)",
            category, memory_text
        )


def get_memories(limit=15):
    limit = max(1, min(int(limit), 100))
    with _connection_scope() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT TOP (?) Category, MemoryText "
            "FROM PersonalMemory ORDER BY MemoryID DESC",
            limit
        )
        return cursor.fetchall()


def save_conversation(role, message):
    role = str(role or "").strip().lower()
    message = str(message or "").strip()
    if role not in {"user", "assistant", "system"}:
        raise ValueError("Unsupported conversation role.")
    if not message:
        return
    with _connection_scope() as conn:
        conn.cursor().execute(
            "INSERT INTO Conversations (Role, Message) VALUES (?, ?)",
            role, message
        )


def get_recent_conversations(limit=12):
    """Return recent messages newest-first; callers can reverse for a transcript."""
    limit = max(1, min(int(limit), 100))
    with _connection_scope() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT TOP (?) Role, Message FROM Conversations "
            "ORDER BY ConversationID DESC",
            limit
        )
        return cursor.fetchall()
