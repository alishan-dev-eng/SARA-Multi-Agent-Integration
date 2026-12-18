"""Safe SQL Server connectivity and memory read/write diagnostic."""

import database


def main():
    conn = None
    memory_id = None
    try:
        conn = database.get_connection()
        cursor = conn.cursor()

        cursor.execute(
            """
            INSERT INTO PersonalMemory (Category, MemoryText)
            OUTPUT INSERTED.MemoryID
            VALUES (?, ?)
            """,
            "Test",
            "JARVIS database test successful"
        )
        row = cursor.fetchone()
        if not row:
            raise RuntimeError("SQL Server did not return the inserted MemoryID.")
        memory_id = row[0]
        conn.commit()

        cursor.execute(
            "SELECT MemoryText FROM PersonalMemory WHERE MemoryID = ?",
            memory_id
        )
        result = cursor.fetchone()
        if not result:
            raise RuntimeError("The test memory could not be read back.")

        print("DATABASE CONNECTED SUCCESSFULLY!")
        print("MEMORY SAVED:", result[0])
        print("DATABASE READ/WRITE TEST PASSED!")

    except Exception as exc:
        if conn is not None:
            try:
                conn.rollback()
            except Exception:
                pass
        print("DATABASE ERROR:", exc)
        raise
    finally:
        if conn is not None:
            if memory_id is not None:
                try:
                    cursor = conn.cursor()
                    cursor.execute(
                        "DELETE FROM PersonalMemory WHERE MemoryID = ?",
                        memory_id
                    )
                    conn.commit()
                except Exception:
                    try:
                        conn.rollback()
                    except Exception:
                        pass
            conn.close()


if __name__ == "__main__":
    main()
