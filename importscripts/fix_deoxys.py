"""One-time fix: Attack/Defense Deoxys for FireRed/LeafGreen.

Also removes Deoxys from Ruby, Sapphire and Emerald.
"""
import requests

from import_data import fetch_all_supabase, supabase, upsert_in_batches

NORMAL = 386
FORMS = {"firered": "deoxys-attack", "leafgreen": "deoxys-defense"}
HOENN = ["ruby", "sapphire", "emerald"]
RELATED = ["pokemon_learnsets", "game_acquisition_methods", "encounters"]


def id_from(resource):
    return int(resource["url"].rstrip("/").split("/")[-1])


def fetch(game, name, move_ids):
    response = requests.get(
        f"https://pokeapi.co/api/v2/pokemon/{name}/", timeout=30
    )
    response.raise_for_status()
    pokemon = response.json()
    moves = {}

    for entry in pokemon["moves"]:
        for detail in entry["version_group_details"]:
            if detail["version_group"]["name"] != "firered-leafgreen":
                continue
            row = {
                "game_id": game,
                "pokemon_form_id": pokemon["id"],
                "move_id": move_ids[entry["move"]["name"]],
                "learn_method": detail["move_learn_method"]["name"],
                "level": detail["level_learned_at"],
                "source": "PokeAPI",
            }
            moves[(row["move_id"], row["learn_method"], row["level"])] = row

    if not moves:
        raise SystemExit(f"No moves found for {name}. Nothing was written.")
    return pokemon, list(moves.values())


def main():
    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    # Fetch everything before writing anything.
    fetched = {g: fetch(g, n, move_ids) for g, n in FORMS.items()}

    for game, (pokemon, moves) in fetched.items():
        form_id = pokemon["id"]
        upsert_in_batches("pokemon_forms", [{
            "id": form_id,
            "species_id": NORMAL,
            "name": pokemon["name"],
            "is_default": False,
        }], "id")
        upsert_in_batches("pokemon_form_types", [
            {"pokemon_form_id": form_id, "type_id": id_from(t["type"]),
             "slot": t["slot"]}
            for t in pokemon["types"]
        ], "pokemon_form_id,slot")
        upsert_in_batches("pokemon_form_abilities", [
            {"pokemon_form_id": form_id, "ability_id": id_from(a["ability"]),
             "is_hidden": a["is_hidden"]}
            for a in pokemon["abilities"]
        ], "pokemon_form_id,ability_id")
        upsert_in_batches("pokemon_form_stats", [
            {"pokemon_form_id": form_id, "stat_name": s["stat"]["name"],
             "base_stat": s["base_stat"]}
            for s in pokemon["stats"]
        ], "pokemon_form_id,stat_name")
        upsert_in_batches(
            "game_availability",
            [{"game_id": game, "pokemon_form_id": form_id}],
            "game_id,pokemon_form_id",
        )
        upsert_in_batches(
            "pokemon_learnsets", moves,
            "game_id,pokemon_form_id,move_id,learn_method,level",
        )

        # Move how-to-get records from Normal Forme to the new forme.
        for table in ["game_acquisition_methods", "encounters"]:
            (supabase.table(table).update({"pokemon_form_id": form_id})
             .eq("game_id", game).eq("pokemon_form_id", NORMAL).execute())

        print(f"{game}: {pokemon['name']}, {len(moves)} moves")

    # Remove Normal Forme from all five games.
    for table in RELATED + ["game_availability"]:
        (supabase.table(table).delete()
         .in_("game_id", HOENN + list(FORMS))
         .eq("pokemon_form_id", NORMAL).execute())

    print("Deoxys fix finished.")


if __name__ == "__main__":
    main()
