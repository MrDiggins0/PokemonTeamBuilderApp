"""One-time: restore Deoxys in Hoenn and add Hisuian Zorua and Zoroark to SV.

Needs the snapshot folder. Safe to run more than once.
"""
import csv
import gzip
from pathlib import Path

import requests

from import_data import fetch_all_supabase, supabase, upsert_in_batches

NORMAL, SPEED = 386, 10003
ZORUA_HISUI = [10238, 10239]
HOENN = ["ruby", "sapphire", "emerald"]
LEARNSET_KEY = "game_id,pokemon_form_id,move_id,learn_method,level"


def id_from(resource):
    return int(resource["url"].rstrip("/").split("/")[-1])


def get_pokemon(form_id):
    response = requests.get(
        f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
    )
    response.raise_for_status()
    return response.json()


def move_rows(pokemon, game, groups, move_ids):
    rows = {}
    for entry in pokemon["moves"]:
        for detail in entry["version_group_details"]:
            if detail["version_group"]["name"] not in groups:
                continue
            row = {
                "game_id": game,
                "pokemon_form_id": pokemon["id"],
                "move_id": move_ids[entry["move"]["name"]],
                "learn_method": detail["move_learn_method"]["name"],
                "level": detail["level_learned_at"],
                "source": "PokeAPI",
            }
            rows[(row["move_id"], row["learn_method"], row["level"])] = row
    if not rows:
        raise SystemExit(f"No moves for {pokemon['name']} in {game}.")
    return list(rows.values())


def snapshot_rows(table):
    """Removed Normal Deoxys rows for Hoenn, without their old IDs."""
    path = Path(__file__).with_name("snapshot") / f"{table}.csv.gz"
    with gzip.open(path, "rt", encoding="utf-8", newline="") as file:
        rows = [
            {k: (v if v != "" else None) for k, v in row.items() if k != "id"}
            for row in csv.DictReader(file)
            if row["pokemon_form_id"] == str(NORMAL)
            and row["game_id"] in HOENN
        ]
    if not rows:
        raise SystemExit(f"No saved rows in {path.name}.")
    return rows


def main():
    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }

    # Read and fetch everything before writing anything.
    learnsets = snapshot_rows("pokemon_learnsets")
    methods = snapshot_rows("game_acquisition_methods")
    encounters = snapshot_rows("encounters")

    speed = get_pokemon(SPEED)
    speed_moves = move_rows(speed, "emerald", {"emerald"}, move_ids)

    sv = {"scarlet-violet", "the-teal-mask", "the-indigo-disk"}
    zorua_moves = []
    for form_id in ZORUA_HISUI:
        pokemon = get_pokemon(form_id)
        for game in ["scarlet", "violet"]:
            zorua_moves += move_rows(pokemon, game, sv, move_ids)

    upsert_in_batches("pokemon_forms", [{
        "id": SPEED, "species_id": NORMAL,
        "name": speed["name"], "is_default": False,
    }], "id")
    upsert_in_batches("pokemon_form_types", [
        {"pokemon_form_id": SPEED, "type_id": id_from(t["type"]),
         "slot": t["slot"]}
        for t in speed["types"]
    ], "pokemon_form_id,slot")
    upsert_in_batches("pokemon_form_abilities", [
        {"pokemon_form_id": SPEED, "ability_id": id_from(a["ability"]),
         "is_hidden": a["is_hidden"]}
        for a in speed["abilities"]
    ], "pokemon_form_id,ability_id")
    upsert_in_batches("pokemon_form_stats", [
        {"pokemon_form_id": SPEED, "stat_name": s["stat"]["name"],
         "base_stat": s["base_stat"]}
        for s in speed["stats"]
    ], "pokemon_form_id,stat_name")

    availability = [
        {"game_id": "ruby", "pokemon_form_id": NORMAL},
        {"game_id": "sapphire", "pokemon_form_id": NORMAL},
        {"game_id": "emerald", "pokemon_form_id": SPEED},
    ] + [
        {"game_id": game, "pokemon_form_id": form_id}
        for game in ["scarlet", "violet"]
        for form_id in ZORUA_HISUI
    ]
    upsert_in_batches(
        "game_availability", availability, "game_id,pokemon_form_id"
    )

    # Emerald's records now belong to Speed Forme.
    for row in methods + encounters:
        if row["game_id"] == "emerald":
            row["pokemon_form_id"] = SPEED

    upsert_in_batches(
        "game_acquisition_methods", methods,
        "game_id,pokemon_form_id,acquisition_method",
    )

    # Encounters have no unique key, so check before inserting.
    for row in encounters:
        existing = (
            supabase.table("encounters").select("id")
            .eq("game_id", row["game_id"])
            .eq("pokemon_form_id", row["pokemon_form_id"])
            .execute()
        )
        if not existing.data:
            supabase.table("encounters").insert(row).execute()

    hoenn_moves = [r for r in learnsets if r["game_id"] != "emerald"]
    upsert_in_batches(
        "pokemon_learnsets",
        hoenn_moves + speed_moves + zorua_moves,
        LEARNSET_KEY,
    )

    print(f"Ruby and Sapphire Deoxys moves: {len(hoenn_moves)}")
    print(f"Emerald Speed Deoxys moves: {len(speed_moves)}")
    print(f"Hisuian Zorua and Zoroark moves: {len(zorua_moves)}")


if __name__ == "__main__":
    main()
