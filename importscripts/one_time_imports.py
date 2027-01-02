"""Archived one-off imports, kept as a record. Running this file does nothing."""
import requests

from import_data import (
    fetch_all_supabase,
    supabase,
    upsert_in_batches,
)


def import_missing_forms(write=False):
    names = [
        "meowstic-female",
        "indeedee-female",
        "basculegion-female",
        "oinkologne-female",
        "tauros-paldea-combat-breed",
        "tauros-paldea-blaze-breed",
        "tauros-paldea-aqua-breed",
        "rotom-heat",
        "rotom-wash",
        "rotom-frost",
        "rotom-fan",
        "rotom-mow",
    ]

    existing_ids = {
        row["id"] for row in fetch_all_supabase("pokemon_forms", "id")
    }
    records = []

    for name in names:
        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{name}/", timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()

        if pokemon["id"] in existing_ids:
            print(f"Already present: {name}")
            continue

        print(f"Missing: {name}")
        records.append({
            "id": pokemon["id"],
            "species_id": int(
                pokemon["species"]["url"].rstrip("/").split("/")[-1]
            ),
            "name": name,
            "is_default": False,
        })

    if not write:
        print("DRY RUN: nothing was written.")
        return

    upsert_in_batches("pokemon_forms", records, conflict_columns="id")
    print(f"Upserted {len(records)} forms.")

def import_form_types():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    retry = Retry(
        total=6,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    session.mount("https://", HTTPAdapter(max_retries=retry))

    forms = fetch_all_supabase("pokemon_forms", "id")
    records = []

    for index, form in enumerate(forms, start=1):
        response = session.get(
            f"https://pokeapi.co/api/v2/pokemon/{form['id']}/", timeout=30
        )
        response.raise_for_status()

        for entry in response.json()["types"]:
            records.append({
                "pokemon_form_id": form["id"],
                "type_id": int(
                    entry["type"]["url"].rstrip("/").split("/")[-1]
                ),
                "slot": entry["slot"],
            })

        if index % 100 == 0:
            print(f"Fetched {index}/{len(forms)} forms...")

    upsert_in_batches(
        "pokemon_form_types",
        records,
        conflict_columns="pokemon_form_id,slot",
    )
    print(f"Processed {len(records)} type records for {len(forms)} forms.")

def import_hisui_learnsets():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=6,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )))

    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    records = {}
    unmatched = set()

    for form_id in range(10229, 10245):
        response = session.get(
            f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()
        count_before = len(records)

        for entry in pokemon["moves"]:
            for detail in entry["version_group_details"]:
                if detail["version_group"]["name"] != "legends-arceus":
                    continue

                name = entry["move"]["name"]
                if name not in move_ids:
                    unmatched.add(name)
                    continue

                method = detail["move_learn_method"]["name"]
                level = detail["level_learned_at"]
                key = (form_id, move_ids[name], method, level)
                records[key] = {
                    "game_id": "legends-arceus",
                    "pokemon_form_id": form_id,
                    "move_id": move_ids[name],
                    "learn_method": method,
                    "level": level,
                    "source": "PokeAPI",
                }

        print(f"{pokemon['name']}: {len(records) - count_before} rows")

    upsert_in_batches(
        "pokemon_learnsets",
        list(records.values()),
        conflict_columns="game_id,pokemon_form_id,move_id,learn_method,level",
    )
    print(f"Processed {len(records)} rows. Unmatched moves: {sorted(unmatched)}")

def import_white_striped_basculin():
    response = requests.get(
        "https://pokeapi.co/api/v2/pokemon/basculin-white-striped/",
        timeout=30,
    )
    response.raise_for_status()
    pokemon = response.json()
    form_id = pokemon["id"]

    def id_from(resource):
        return int(resource["url"].rstrip("/").split("/")[-1])

    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    learnsets = {}

    for entry in pokemon["moves"]:
        for detail in entry["version_group_details"]:
            if detail["version_group"]["name"] != "legends-arceus":
                continue
            move_id = move_ids[entry["move"]["name"]]
            method = detail["move_learn_method"]["name"]
            level = detail["level_learned_at"]
            learnsets[(move_id, method, level)] = {
                "game_id": "legends-arceus",
                "pokemon_form_id": form_id,
                "move_id": move_id,
                "learn_method": method,
                "level": level,
                "source": "PokeAPI",
            }

    if not learnsets:
        raise RuntimeError("No Arceus moves found. Nothing was written.")

    upsert_in_batches("pokemon_forms", [{
        "id": form_id,
        "species_id": id_from(pokemon["species"]),
        "name": pokemon["name"],
        "is_default": False,
    }], conflict_columns="id")
    upsert_in_batches("pokemon_form_types", [
        {"pokemon_form_id": form_id, "type_id": id_from(t["type"]),
         "slot": t["slot"]}
        for t in pokemon["types"]
    ], conflict_columns="pokemon_form_id,slot")
    upsert_in_batches("pokemon_form_abilities", [
        {"pokemon_form_id": form_id, "ability_id": id_from(a["ability"]),
         "is_hidden": a["is_hidden"]}
        for a in pokemon["abilities"]
    ], conflict_columns="pokemon_form_id,ability_id")
    upsert_in_batches("pokemon_form_stats", [
        {"pokemon_form_id": form_id, "stat_name": s["stat"]["name"],
         "base_stat": s["base_stat"]}
        for s in pokemon["stats"]
    ], conflict_columns="pokemon_form_id,stat_name")

    existing = (
        supabase.table("game_availability").select("pokemon_form_id")
        .eq("game_id", "legends-arceus")
        .eq("pokemon_form_id", form_id).execute()
    )
    if not existing.data:
        supabase.table("game_availability").insert({
            "game_id": "legends-arceus",
            "pokemon_form_id": form_id,
        }).execute()

    upsert_in_batches(
        "pokemon_learnsets",
        list(learnsets.values()),
        conflict_columns="game_id,pokemon_form_id,move_id,learn_method,level",
    )

    # Remove Red-Striped (ID 550) from Arceus only.
    (
        supabase.table("game_availability").delete()
        .eq("game_id", "legends-arceus")
        .eq("pokemon_form_id", 550).execute()
    )
    print(f"Added {pokemon['name']} with {len(learnsets)} Arceus moves.")

def import_new_sv_learnsets():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=6,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )))

    sv_groups = {"scarlet-violet", "the-teal-mask", "the-indigo-disk"}
    targets = {
        form_id: {"scarlet": sv_groups, "violet": sv_groups}
        for form_id in [10247, 10248, 10250, 10251, 10252, 10253, 10254]
    }
    targets[10248]["legends-arceus"] = {"legends-arceus"}

    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    records = {}
    unmatched = set()

    for form_id, games in targets.items():
        response = session.get(
            f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()

        for game_id, groups in games.items():
            count_before = len(records)

            for entry in pokemon["moves"]:
                name = entry["move"]["name"]

                for detail in entry["version_group_details"]:
                    if detail["version_group"]["name"] not in groups:
                        continue
                    if name not in move_ids:
                        unmatched.add(name)
                        continue

                    method = detail["move_learn_method"]["name"]
                    level = detail["level_learned_at"]
                    key = (game_id, form_id, move_ids[name], method, level)
                    records[key] = {
                        "game_id": game_id,
                        "pokemon_form_id": form_id,
                        "move_id": move_ids[name],
                        "learn_method": method,
                        "level": level,
                        "source": "PokeAPI",
                    }

            print(f"{pokemon['name']} / {game_id}: "
                  f"{len(records) - count_before} rows")

    upsert_in_batches(
        "pokemon_learnsets",
        list(records.values()),
        conflict_columns="game_id,pokemon_form_id,move_id,learn_method,level",
    )
    print(f"Processed {len(records)} rows. Unmatched moves: {sorted(unmatched)}")

def audit_regional_availability():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=6,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )))

    swsh = ["sword", "shield", "the-isle-of-armor-sword",
            "the-isle-of-armor-shield", "the-crown-tundra-sword",
            "the-crown-tundra-shield"]
    sv = ["scarlet", "violet"]
    group_games = {
        "sun-moon": ["sun", "moon"],
        "ultra-sun-ultra-moon": ["ultra-sun", "ultra-moon"],
        "lets-go-pikachu-lets-go-eevee": ["lets-go-pikachu", "lets-go-eevee"],
        "sword-shield": swsh,
        "the-isle-of-armor": swsh,
        "the-crown-tundra": swsh,
        "legends-arceus": ["legends-arceus"],
        "scarlet-violet": sv,
        "the-teal-mask": sv,
        "the-indigo-disk": sv,
        "legends-za": ["legends-za"],
    }

    forms = fetch_all_supabase("pokemon_forms", "id,name")
    available = {
        (row["game_id"], row["pokemon_form_id"])
        for row in fetch_all_supabase(
            "game_availability", "game_id,pokemon_form_id"
        )
    }
    regions = ("-alola", "-galar", "-hisui", "-paldea")

    for form in sorted(forms, key=lambda row: row["id"]):
        name = form["name"]
        if "-totem" in name or not any(r in name for r in regions):
            continue

        response = session.get(
            f"https://pokeapi.co/api/v2/pokemon/{form['id']}/", timeout=30
        )
        response.raise_for_status()

        expected = set()
        for entry in response.json()["moves"]:
            for detail in entry["version_group_details"]:
                expected.update(
                    group_games.get(detail["version_group"]["name"], [])
                )

        missing = sorted(
            game for game in expected if (game, form["id"]) not in available
        )
        if missing:
            print(f"{name}: {', '.join(missing)}")

    print("Audit finished. Nothing was written.")

def import_regional_learnsets():
    from requests.adapters import HTTPAdapter
    from urllib3.util.retry import Retry

    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=6,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )))

    swsh = {"sword-shield", "the-isle-of-armor", "the-crown-tundra"}
    sv = {"scarlet-violet", "the-teal-mask", "the-indigo-disk"}
    game_groups = {
        "sun": {"sun-moon"},
        "moon": {"sun-moon"},
        "ultra-sun": {"ultra-sun-ultra-moon"},
        "ultra-moon": {"ultra-sun-ultra-moon"},
        "lets-go-pikachu": {"lets-go-pikachu-lets-go-eevee"},
        "lets-go-eevee": {"lets-go-pikachu-lets-go-eevee"},
        "sword": swsh,
        "shield": swsh,
        "the-isle-of-armor-sword": swsh,
        "the-isle-of-armor-shield": swsh,
        "the-crown-tundra-sword": swsh,
        "the-crown-tundra-shield": swsh,
        "legends-arceus": {"legends-arceus"},
        "scarlet": sv,
        "violet": sv,
        "legends-za": {"legends-za"},
    }

    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    regions = ("-alola", "-galar", "-hisui", "-paldea")
    form_ids = {
        row["id"]: row["name"]
        for row in fetch_all_supabase("pokemon_forms", "id,name")
        if "-totem" not in row["name"]
        and any(region in row["name"] for region in regions)
    }
    pairs = [
        (row["game_id"], row["pokemon_form_id"])
        for row in fetch_all_supabase(
            "game_availability", "game_id,pokemon_form_id"
        )
        if row["pokemon_form_id"] in form_ids and row["game_id"] in game_groups
    ]

    records = {}
    cache = {}
    empty = []
    unmatched = set()

    for game_id, form_id in pairs:
        if form_id not in cache:
            response = session.get(
                f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
            )
            response.raise_for_status()
            cache[form_id] = response.json()["moves"]

        count_before = len(records)

        for entry in cache[form_id]:
            name = entry["move"]["name"]

            for detail in entry["version_group_details"]:
                if detail["version_group"]["name"] not in game_groups[game_id]:
                    continue
                if name not in move_ids:
                    unmatched.add(name)
                    continue

                method = detail["move_learn_method"]["name"]
                level = detail["level_learned_at"]
                key = (game_id, form_id, move_ids[name], method, level)
                records[key] = {
                    "game_id": game_id,
                    "pokemon_form_id": form_id,
                    "move_id": move_ids[name],
                    "learn_method": method,
                    "level": level,
                    "source": "PokeAPI",
                }

        if len(records) == count_before:
            empty.append(f"{form_ids[form_id]} / {game_id}")

    upsert_in_batches(
        "pokemon_learnsets",
        list(records.values()),
        conflict_columns="game_id,pokemon_form_id,move_id,learn_method,level",
    )
    print(f"Processed {len(records)} rows for {len(pairs)} form/game pairs.")
    print(f"No moves found: {empty}")
    print(f"Unmatched moves: {sorted(unmatched)}")


def add_galarian_darmanitan():
    response = requests.get(
        "https://pokeapi.co/api/v2/pokemon/darmanitan-galar-standard/",
        timeout=30,
    )
    response.raise_for_status()
    pokemon = response.json()
    form_id = pokemon["id"]

    def id_from(resource):
        return int(resource["url"].rstrip("/").split("/")[-1])

    species_id = id_from(pokemon["species"])

    upsert_in_batches("pokemon_forms", [{
        "id": form_id,
        "species_id": species_id,
        "name": pokemon["name"],
        "is_default": False,
    }], conflict_columns="id")
    upsert_in_batches("pokemon_form_types", [
        {"pokemon_form_id": form_id, "type_id": id_from(t["type"]),
         "slot": t["slot"]}
        for t in pokemon["types"]
    ], conflict_columns="pokemon_form_id,slot")
    upsert_in_batches("pokemon_form_abilities", [
        {"pokemon_form_id": form_id, "ability_id": id_from(a["ability"]),
         "is_hidden": a["is_hidden"]}
        for a in pokemon["abilities"]
    ], conflict_columns="pokemon_form_id,ability_id")
    upsert_in_batches("pokemon_form_stats", [
        {"pokemon_form_id": form_id, "stat_name": s["stat"]["name"],
         "base_stat": s["base_stat"]}
        for s in pokemon["stats"]
    ], conflict_columns="pokemon_form_id,stat_name")

    # Species ID equals the default form's ID.
    swsh = [
        "sword", "shield",
        "the-isle-of-armor-sword", "the-isle-of-armor-shield",
        "the-crown-tundra-sword", "the-crown-tundra-shield",
    ]
    rows = (
        supabase.table("game_availability").select("game_id,pokemon_form_id")
        .in_("pokemon_form_id", [species_id, form_id]).execute()
    ).data
    listed = {(r["game_id"], r["pokemon_form_id"]) for r in rows}
    new_rows = [
        {"game_id": game, "pokemon_form_id": form_id}
        for game in swsh
        if (game, species_id) in listed and (game, form_id) not in listed
    ]
    if new_rows:
        supabase.table("game_availability").insert(new_rows).execute()

    print(f"Added {pokemon['name']} to {len(new_rows)} games.")

def import_female_za_learnsets():
    move_ids = {
        row["name"]: row["id"]
        for row in fetch_all_supabase("moves", "id,name")
    }
    records = {}
    unmatched = set()

    for form_id in (10025, 10186):
        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()
        count_before = len(records)

        for entry in pokemon["moves"]:
            name = entry["move"]["name"]

            for detail in entry["version_group_details"]:
                if detail["version_group"]["name"] != "legends-za":
                    continue
                if name not in move_ids:
                    unmatched.add(name)
                    continue

                method = detail["move_learn_method"]["name"]
                level = detail["level_learned_at"]
                key = (form_id, move_ids[name], method, level)
                records[key] = {
                    "game_id": "legends-za",
                    "pokemon_form_id": form_id,
                    "move_id": move_ids[name],
                    "learn_method": method,
                    "level": level,
                    "source": "PokeAPI",
                }

        print(f"{pokemon['name']}: {len(records) - count_before} rows")

    upsert_in_batches(
        "pokemon_learnsets",
        list(records.values()),
        conflict_columns="game_id,pokemon_form_id,move_id,learn_method,level",
    )
    print(f"Processed {len(records)} rows. Unmatched moves: {sorted(unmatched)}")