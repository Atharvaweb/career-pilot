import sqlite3
from contextlib import closing
from pathlib import Path
import json


DATABASE_PATH = Path(__file__).resolve().parent / "careerpilot.db"


def initialise_database():
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS candidate_profiles (
                id INTEGER PRIMARY KEY,
                filename TEXT NOT NULL,
                profile_json TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT DEFAULT CURRENT_TIMESTAMP
            )
        """)

        connection.commit()

def get_profile() -> dict | None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute(
            """
            SELECT filename, profile_json, created_at, updated_at
            FROM candidate_profiles
            WHERE id = 1
            """
        ).fetchone()

    if row is None:
        return None

    return {
        "filename": row["filename"],
        "profile": json.loads(row["profile_json"]),
        "created_at": row["created_at"],
        "updated_at": row["updated_at"],
    }

def delete_profile() -> bool:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        cursor = connection.execute(
            "DELETE FROM candidate_profiles WHERE id = 1"
        )

        connection.commit()

        return cursor.rowcount > 0

def save_profile(filename: str, profile: dict) -> None:
    with closing(sqlite3.connect(DATABASE_PATH)) as connection:
        connection.execute(
            """
            INSERT INTO candidate_profiles (
                id, filename, profile_json
            )
            VALUES (1, ?, ?)

            ON CONFLICT(id) DO UPDATE SET
                filename = excluded.filename,
                profile_json = excluded.profile_json,
                updated_at = CURRENT_TIMESTAMP
            """,
            (filename, json.dumps(profile, ensure_ascii=False)),
        )

        connection.commit()

if __name__ == "__main__":
    initialise_database()
    print("Database initialised successfully.")
    print("Database location:", DATABASE_PATH)