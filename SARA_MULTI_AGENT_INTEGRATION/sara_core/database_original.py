
import pyodbc

CONNECTION_STRING = (
    "DRIVER={ODBC Driver 18 for SQL Server};"
    "SERVER=localhost;"
    "DATABASE=JARVIS_DB;"
    "Trusted_Connection=yes;"
    "TrustServerCertificate=yes;"
)


def get_connection():
    return pyodbc.connect(CONNECTION_STRING)


def save_memory(category, memory_text):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO PersonalMemory (Category, MemoryText) VALUES (?, ?)",
            category, memory_text
        )
        conn.commit()


def get_memories(limit=15):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            """
            SELECT TOP (?) Category, MemoryText
            FROM PersonalMemory
            ORDER BY MemoryID DESC
            """,
            limit
        )
        return cursor.fetchall()


def save_conversation(role, message):
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO Conversations (Role, Message) VALUES (?, ?)",
            role, message
        )
        conn.commit()
