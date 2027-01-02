"""Rebuild an EMPTY database from the snapshot folder.

1. Apply every file in supabase/migrations to the new database.
2. Add TARGET_DATABASE_URL (its Postgres connection string) to .env.
3. Run: py restore_snapshot.py

Everything loads in one transaction. If any table already has rows,
or anything fails, nothing is written.
"""
import csv
import gzip
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg import sql

# Parents come before the tables that refer to them.
TABLES = [
    "generations", "version_groups", "games", "types", "abilities", "moves",
    "pokemon_species", "pokemon_forms", "pokemon_form_types",
    "pokemon_form_abilities", "pokemon_form_stats", "game_availability",
    "game_acquisition_methods", "locations", "encounters",
    "pokemon_learnsets",
]


def main():
    load_dotenv()
    url = os.getenv("TARGET_DATABASE_URL")
    if not url:
        raise SystemExit("Add TARGET_DATABASE_URL to .env first.")

    folder = Path(__file__).resolve().parent.parent / "snapshot"
    missing = [t for t in TABLES if not (folder / f"{t}.csv.gz").exists()]
    if missing:
        raise SystemExit(f"Missing snapshot files: {missing}")

    with psycopg.connect(url, client_encoding="utf8") as connection, connection.cursor() as cursor:
        for table in TABLES:
            cursor.execute(sql.SQL("SELECT EXISTS (SELECT 1 FROM {})").format(
                sql.Identifier(table)))
            if cursor.fetchone()[0]:
                raise SystemExit(f"{table} is not empty. Nothing was written.")

        for table in TABLES:
            path = folder / f"{table}.csv.gz"
            with gzip.open(path, "rt", encoding="utf-8", newline="") as file:
                columns = next(csv.reader([file.readline()]))
                command = sql.SQL(
                    "COPY {} ({}) FROM STDIN WITH (FORMAT csv)"
                ).format(
                    sql.Identifier(table),
                    sql.SQL(", ").join(map(sql.Identifier, columns)),
                )
                with cursor.copy(command) as copy:
                    while chunk := file.read(1 << 20):
                        copy.write(chunk)
            print(f"{table}: {cursor.rowcount} rows")

            # Continue automatic IDs after the restored ones.
            if "id" in columns:
                cursor.execute(
                    "SELECT pg_get_serial_sequence(%s, 'id')", (table,))
                sequence = cursor.fetchone()[0]
                if sequence:
                    cursor.execute(sql.SQL(
                        "SELECT setval(%s, (SELECT max(id) FROM {}))"
                    ).format(sql.Identifier(table)), (sequence,))

    print("Restore finished.")


if __name__ == "__main__":
    main()
