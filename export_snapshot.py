"""Read-only backup: saves every table to snapshot/<table>.csv.gz."""
import csv
import gzip
import sys
import time
from pathlib import Path

import httpx

# import_data.py lives in the importscripts folder.
sys.path.insert(0, str(Path(__file__).resolve().parent / "importscripts"))

from import_data import supabase

TABLES = {
    "generations": ["id"],
    "version_groups": ["id"],
    "games": ["id"],
    "types": ["id"],
    "abilities": ["id"],
    "moves": ["id"],
    "pokemon_species": ["id"],
    "pokemon_forms": ["id"],
    "pokemon_form_types": ["pokemon_form_id", "slot"],
    "pokemon_form_abilities": ["pokemon_form_id", "ability_id"],
    "pokemon_form_stats": ["pokemon_form_id", "stat_name"],
    "game_availability": ["id"],
    "game_acquisition_methods": ["id"],
    "locations": ["id"],
    "encounters": ["id"],
    "pokemon_learnsets": ["id"],
}
PAGE_SIZE = 1000


def fetch_page(table, keys, last_id, offset):
    for attempt in range(5):
        try:
            query = supabase.table(table).select("*")
            for key in keys:
                query = query.order(key)
            if keys == ["id"]:
                # Continue after the last ID; large offsets are slow.
                if last_id is not None:
                    query = query.gt("id", last_id)
                return query.limit(PAGE_SIZE).execute().data
            return query.range(offset, offset + PAGE_SIZE - 1).execute().data
        except httpx.TransportError:
            if attempt == 4:
                raise
            time.sleep(2 ** attempt)


def export_table(table, keys, folder):
    path = folder / f"{table}.csv.gz"
    total = 0
    last_id = None
    writer = None

    with gzip.open(path, "wt", newline="", encoding="utf-8") as file:
        while True:
            rows = fetch_page(table, keys, last_id, total)
            if not rows:
                break
            if writer is None:
                writer = csv.DictWriter(file, fieldnames=list(rows[0]))
                writer.writeheader()
            writer.writerows(rows)
            total += len(rows)
            last_id = rows[-1].get("id")

    print(f"{table}: {total} rows")


if __name__ == "__main__":
    folder = Path(__file__).with_name("snapshot")
    folder.mkdir(exist_ok=True)
    for table, keys in TABLES.items():
        export_table(table, keys, folder)
    print("Snapshot finished. The database was not changed.")
