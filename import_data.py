
import os
import requests
import time
import httpx
from dotenv import load_dotenv
from supabase import create_client

# Load environment variables from the root .env file
load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

# Verify configuration
if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "Missing SUPABASE_URL or SUPABASE_SERVICE_ROLE_KEY in .env"
    )

# Connect to Supabase
supabase = create_client(SUPABASE_URL, SUPABASE_KEY)


def test_connection():
    try:
        response = supabase.table("generations").select("id").limit(1).execute()

        print("Supabase connection successful.")
        print("Database response:", response.data)

    except Exception as error:
        print("Supabase connection failed.")
        print(error)

def import_generations():
    print("Fetching generations from PokéAPI...")

    response = requests.get(
        "https://pokeapi.co/api/v2/generation/",
        timeout=30
    )
    response.raise_for_status()

    generations = response.json()["results"]

    records = []

    for generation in generations:
        generation_id = int(generation["url"].rstrip("/").split("/")[-1])

        records.append({
            "id": generation_id,
            "name": generation["name"]
        })

    supabase.table("generations").upsert(records).execute()

    print(f"Imported {len(records)} generations.")

def import_types():
    STANDARD_TYPE_IDS = set(range(1, 19))
    print("Fetching types from PokéAPI...")

    response = requests.get(
        "https://pokeapi.co/api/v2/type/",
        timeout=30
    )
    response.raise_for_status()

    types = response.json()["results"]

    records = []

    for pokemon_type in types:
        type_id = int(pokemon_type["url"].rstrip("/").split("/")[-1])

        # Only import the 18 standard Pokémon types
        if type_id not in STANDARD_TYPE_IDS:
            continue

        records.append({
            "id": type_id,
            "name": pokemon_type["name"]
        })

    supabase.table("types").upsert(records).execute()

    print(f"Imported {len(records)} types.")

def import_abilities():
    print("Fetching abilities from PokéAPI...")

    response = requests.get(
        "https://pokeapi.co/api/v2/ability/?limit=1000",
        timeout=30
    )
    response.raise_for_status()

    abilities = response.json()["results"]
    records = []

    for ability in abilities:
        ability_id = int(
            ability["url"].rstrip("/").split("/")[-1]
        )

        detail_response = requests.get(
            ability["url"],
            timeout=30
        )
        detail_response.raise_for_status()

        details = detail_response.json()

        description = None

        for entry in details["effect_entries"]:
            if entry["language"]["name"] == "en":
                description = entry["effect"]
                break

        records.append({
            "id": ability_id,
            "name": ability["name"],
            "description": description
        })

    if records:
        supabase.table("abilities").upsert(records).execute()

    print(f"Imported {len(records)} abilities.")



def import_pokemon_species():
    print("Fetching all Pokémon species from PokéAPI...")

    next_url = "https://pokeapi.co/api/v2/pokemon-species/"
    species_list = []

    # Automatically retrieve every page
    while next_url:
        response = requests.get(next_url, timeout=30)
        response.raise_for_status()

        page_data = response.json()
        species_list.extend(page_data["results"])

        next_url = page_data["next"]

        print(f"Retrieved {len(species_list)} species...")

    print(f"Found {len(species_list)} total species.")

    records = []

    for index, species in enumerate(species_list, start=1):
        detail_response = requests.get(
            species["url"],
            timeout=30
        )
        detail_response.raise_for_status()

        details = detail_response.json()

        generation_id = int(
            details["generation"]["url"].rstrip("/").split("/")[-1]
        )

        records.append({
            "id": details["id"],
            "name": details["name"],
            "generation_id": generation_id
        })

        if index % 50 == 0:
            print(f"Processed {index}/{len(species_list)} species...")

    if records:
        supabase.table("pokemon_species").upsert(records).execute()

    print(f"Imported {len(records)} Pokémon species.")


def import_pokemon_forms():
    print("Fetching Pokémon forms from PokéAPI...")

    next_url = "https://pokeapi.co/api/v2/pokemon-species/"
    records = []

    while next_url:
        response = requests.get(next_url, timeout=30)
        response.raise_for_status()

        page = response.json()

        for species in page["results"]:
            detail_response = requests.get(
                species["url"],
                timeout=30
            )
            detail_response.raise_for_status()
            details = detail_response.json()

            species_id = details["id"]
            species_name = details["name"]

            for variety in details["varieties"]:
                pokemon_name = variety["pokemon"]["name"]
                pokemon_url = variety["pokemon"]["url"]

                pokemon_id = int(
                    pokemon_url.rstrip("/").split("/")[-1]
                )

                # Always include the default form
                include = variety["is_default"]

                # Include regional variants
                regional_names = (
                    "-alola",
                    "-galar",
                    "-hisui",
                    "-paldea"
                )

                if pokemon_name.endswith(regional_names):
                    include = True

                # Include gender-specific gameplay forms
                gender_forms = {
                    "meowstic",
                    "indeedee",
                    "basculegion",
                    "oinkologne"
                }

                if pokemon_name in gender_forms:
                    include = True

                if not include:
                    continue

                records.append({
                    "id": pokemon_id,
                    "species_id": species_id,
                    "name": pokemon_name,
                    "is_default": variety["is_default"]
                })

        next_url = page["next"]
        print(f"Collected {len(records)} forms...")

    for start in range(0, len(records), 500):
        supabase.table("pokemon_forms").upsert(
            records[start:start + 500]
        ).execute()

    print(f"Imported {len(records)} Pokémon forms.")

def import_female_forms():
    female_forms = [
        "meowstic-female",
        "indeedee-female",
        "basculegion-female",
        "oinkologne-female"
    ]

    records = []

    for name in female_forms:
        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{name}/",
            timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()

        records.append({
            "id": pokemon["id"],
            "species_id": pokemon["species"]["url"].rstrip("/").split("/")[-1],
            "name": name,
            "is_default": False
        })

    supabase.table("pokemon_forms").upsert(records).execute()

    print(f"Imported {len(records)} female forms.")

def import_new_form_details():
    form_ids = [
        10008, 10009, 10010, 10011, 10012,
        10250, 10251, 10252,
    ]
    ability_records = []
    stat_records = []

    for form_id in form_ids:
        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{form_id}/", timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()

        for ability in pokemon["abilities"]:
            ability_records.append({
                "pokemon_form_id": form_id,
                "ability_id": int(
                    ability["ability"]["url"].rstrip("/").split("/")[-1]
                ),
                "is_hidden": ability["is_hidden"],
            })

        for stat in pokemon["stats"]:
            stat_records.append({
                "pokemon_form_id": form_id,
                "stat_name": stat["stat"]["name"],
                "base_stat": stat["base_stat"],
            })

    upsert_in_batches(
        "pokemon_form_abilities",
        ability_records,
        conflict_columns="pokemon_form_id,ability_id",
    )
    upsert_in_batches(
        "pokemon_form_stats",
        stat_records,
        conflict_columns="pokemon_form_id,stat_name",
    )
    print(f"Processed {len(ability_records)} abilities, {len(stat_records)} stats.")



def import_moves():
    import time

    print("Fetching all moves from PokéAPI...")

    def fetch_move(url, move_name):
        for attempt in range(5):
            try:
                response = requests.get(url, timeout=30)
                response.raise_for_status()
                details = response.json()

                required_fields = [
                    "id", "name", "type", "damage_class"
                ]

                if all(details.get(field) for field in required_fields):
                    return details

                # Grass Pledge has been returning incomplete data.
                if move_name == "grass-pledge":
                    if details.get("damage_class") is None:
                        details["damage_class"] = {
                            "name": "special"
                        }
                    if details.get("type") is None:
                        details["type"] = {
                            "url": "https://pokeapi.co/api/v2/type/12/"
                        }
                    if details.get("id") is None:
                        details["id"] = 520
                    if details.get("name") is None:
                        details["name"] = "grass-pledge"

                    return details

                print(
                    f"Incomplete response for {move_name}. "
                    f"Retry {attempt + 1}/5..."
                )

            except (requests.RequestException, ValueError) as error:
                print(f"Request failed for {move_name}: {error}")

            time.sleep(2)

        raise RuntimeError(
            f"Could not retrieve complete data for {move_name}"
        )

    next_url = "https://pokeapi.co/api/v2/move/"
    move_list = []

    while next_url:
        response = requests.get(next_url, timeout=30)
        response.raise_for_status()
        page = response.json()

        move_list.extend(page["results"])
        next_url = page["next"]

        print(f"Retrieved {len(move_list)} moves...")

    records = []

    for index, move in enumerate(move_list, start=1):
        move_name = move["name"]
        details = fetch_move(move["url"], move_name)

        type_id = int(
            details["type"]["url"].rstrip("/").split("/")[-1]
        )
        if type_id not in range(1, 19):
            print(
                f"Skipping nonstandard type move: {move_name} "
                f"(type ID: {type_id})"
            )
            continue

        description = next(
            (
                entry["effect"]
                for entry in details.get("effect_entries", [])
                if entry["language"]["name"] == "en"
            ),
            None
        )

        records.append({
            "id": details["id"],
            "name": move_name,
            "type_id": type_id,
            "power": details.get("power"),
            "accuracy": details.get("accuracy"),
            "pp": details.get("pp"),
            "damage_class": details["damage_class"]["name"],
            "description": description
        })

        if index % 50 == 0:
            print(f"Processed {index}/{len(move_list)} moves...")

    for start in range(0, len(records), 500):
        supabase.table("moves").upsert(
            records[start:start + 500]
        ).execute()

    print(f"Imported {len(records)} moves.")



def import_version_groups_and_games():
    print("Fetching version groups from PokéAPI...")

    next_url = "https://pokeapi.co/api/v2/version-group/"
    version_groups = []

    while next_url:
        response = requests.get(next_url, timeout=30)
        response.raise_for_status()
        page = response.json()

        version_groups.extend(page["results"])
        next_url = page["next"]

        print(f"Retrieved {len(version_groups)} version groups...")

    group_records = []
    game_records = []

    for index, group in enumerate(version_groups, start=1):
        response = requests.get(group["url"], timeout=30)
        response.raise_for_status()
        details = response.json()

        group_id = details["id"]
        generation_id = int(
            details["generation"]["url"].rstrip("/").split("/")[-1]
        )

        regions = details.get("regions", [])
        region = regions[0]["name"] if regions else None

        group_records.append({
            "id": group_id,
            "name": details["name"],
            "generation_id": generation_id
        })

        for version in details["versions"]:
            version_name = version["name"]

            if version_name == "mega-dimension":  
                continue                          

            game_records.append({
                "id": version_name,
                "name": version_name.replace("-", " ").title(),
                "generation_id": generation_id,
                "version_group_id": group_id,
                "region": region
            })

        if index % 5 == 0:
            print(
                f"Processed {index}/{len(version_groups)} "
                "version groups..."
            )

    for start in range(0, len(group_records), 500):
        supabase.table("version_groups").upsert(
            group_records[start:start + 500]
        ).execute()

    for start in range(0, len(game_records), 500):
        supabase.table("games").upsert(
            game_records[start:start + 500]
        ).execute()

    print(f"Imported {len(group_records)} version groups.")
    print(f"Imported {len(game_records)} game versions.")


# def import_game_availability():
#     print("Loading Pokémon forms...")
    
#     forms = []
#     page_size = 1000
#     start = 0

#     while True:
#         response = supabase.table("pokemon_forms").select(
#             "id, name"
#         ).range(start, start + page_size - 1).execute()

#         forms.extend(response.data)

#         if len(response.data) < page_size:
#             break

#         start += page_size

#     games_response = supabase.table("games").select("id").execute()
#     game_ids = {game["id"] for game in games_response.data}

#     availability_records = set()
#     acquisition_records = set()
#     location_records = {}
#     encounter_records = []

#     print(f"Processing {len(forms)} Pokémon forms...")

#     for index, pokemon in enumerate(forms, start=1):
#         url = (
#             "https://pokeapi.co/api/v2/pokemon/"
#             f"{pokemon['id']}/encounters"
#         )

#         response = requests.get(url, timeout=30)
#         response.raise_for_status()

#         encounters = response.json()

#         for location_data in encounters:
#             location_name = location_data["location_area"]["name"]

#             for version_detail in location_data["version_details"]:
#                 game_id = version_detail["version"]["name"]

#                 if game_id not in game_ids:
#                     continue

#                 form_id = pokemon["id"]

#                 availability_records.add((game_id, form_id))
#                 acquisition_records.add((game_id, form_id, "wild"))

#                 location_key = (game_id, location_name)

#                 location_records[location_key] = {
#                     "game_id": game_id,
#                     "name": location_name
#                 }

#                 for detail in version_detail["encounter_details"]:
#                     encounter_records.append({
#                         "game_id": game_id,
#                         "location_name": location_name,
#                         "pokemon_form_id": form_id,
#                         "method": detail["method"]["name"],
#                         "min_level": detail["min_level"],
#                         "max_level": detail["max_level"],
#                         "notes": ", ".join(
#                             condition["name"]
#                             for condition in detail["condition_values"]
#                         ) or None,
#                         "source": "PokeAPI"
#                     })

#         if index % 50 == 0:
#             print(f"Processed {index}/{len(forms)} forms...")

#     print("Importing availability...")

#     availability_data = [
#         {
#             "game_id": game_id,
#             "pokemon_form_id": form_id
#         }
#         for game_id, form_id in availability_records
#     ]

#     for start in range(0, len(availability_data), 500):
#         supabase.table("game_availability").upsert(
#             availability_data[start:start + 500],
#             on_conflict="game_id,pokemon_form_id"
#         ).execute()

#     print("Importing acquisition methods...")

#     acquisition_data = [
#         {
#             "game_id": game_id,
#             "pokemon_form_id": form_id,
#             "acquisition_method": method,
#             "source": "PokeAPI"
#         }
#         for game_id, form_id, method in acquisition_records
#     ]

#     for start in range(0, len(acquisition_data), 500):
#         supabase.table("game_acquisition_methods").upsert(
#             acquisition_data[start:start + 500],
#             on_conflict="game_id,pokemon_form_id,acquisition_method"
#         ).execute()

#     print("Importing locations...")

#     for record in location_records.values():
#         supabase.table("locations").upsert(
#             record,
#             on_conflict="game_id,name"
#         ).execute()

#     print("Importing encounters...")

#     for game_id, location_name in location_records:
#         location_response = supabase.table("locations").select(
#             "id"
#         ).eq("game_id", game_id).eq(
#             "name", location_name
#         ).execute()

#         if not location_response.data:
#             continue

#         location_id = location_response.data[0]["id"]

#         matching_encounters = [
#             {
#                 "game_id": record["game_id"],
#                 "location_id": location_id,
#                 "pokemon_form_id": record["pokemon_form_id"],
#                 "method": record["method"],
#                 "min_level": record["min_level"],
#                 "max_level": record["max_level"],
#                 "notes": record["notes"],
#                 "source": record["source"]
#             }
#             for record in encounter_records
#             if record["game_id"] == game_id
#             and record["location_name"] == location_name
#         ]

#         for start in range(0, len(matching_encounters), 500):
#             supabase.table("encounters").insert(
#                 matching_encounters[start:start + 500]
#             ).execute()

#     print(f"Imported {len(availability_data)} game availability records.")
#     print(f"Imported {len(acquisition_data)} acquisition records.")
#     print(f"Imported {len(location_records)} locations.")
#     print(f"Imported {len(encounter_records)} encounters.")


def import_encounters():
    import time
    from httpx import RemoteProtocolError, TimeoutException
    from postgrest.exceptions import APIError

    BATCH_SIZE = 100
    PAGE_SIZE = 1000
    MAX_RETRIES = 5

    def fetch_all(table, columns):
        records = []
        start = 0

        while True:
            response = supabase.table(table).select(
                columns
            ).range(start, start + PAGE_SIZE - 1).execute()

            records.extend(response.data)

            if len(response.data) < PAGE_SIZE:
                break

            start += PAGE_SIZE

        return records

    def insert_batch(batch):
        for attempt in range(MAX_RETRIES):
            try:
                supabase.table("encounters").insert(batch).execute()
                return

            except (RemoteProtocolError, TimeoutException) as error:
                print(f"Connection error: {error}")

            except APIError as error:
                print(f"Supabase error: {error}")
                raise

            if attempt < MAX_RETRIES - 1:
                wait_time = 2 ** attempt
                print(f"Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

        raise RuntimeError("Encounter batch failed after all retries.")

    print("Loading Pokémon forms...")
    forms = fetch_all("pokemon_forms", "id, name")
    print(f"Loaded {len(forms)} forms.")

    print("Loading all locations...")
    locations = fetch_all("locations", "id, game_id, name")

    location_lookup = {
        (location["game_id"], location["name"]): location["id"]
        for location in locations
    }

    print(f"Loaded {len(location_lookup)} locations.")

    batch = []
    imported = 0
    skipped = 0

    print("Fetching encounter data from PokéAPI...")

    for index, pokemon in enumerate(forms, start=1):
        url = (
            "https://pokeapi.co/api/v2/pokemon/"
            f"{pokemon['id']}/encounters"
        )

        for attempt in range(MAX_RETRIES):
            try:
                response = requests.get(url, timeout=60)
                response.raise_for_status()
                encounter_data = response.json()
                break

            except requests.RequestException as error:
                if attempt == MAX_RETRIES - 1:
                    raise RuntimeError(
                        f"Failed to fetch encounters for {pokemon['name']}"
                    ) from error

                wait_time = 2 ** attempt
                print(f"Request failed. Retrying in {wait_time} seconds...")
                time.sleep(wait_time)

        for location_data in encounter_data:
            location_name = location_data["location_area"]["name"]

            for version_detail in location_data["version_details"]:
                game_id = version_detail["version"]["name"]

                location_id = location_lookup.get(
                    (game_id, location_name)
                )

                if location_id is None:
                    skipped += 1
                    continue

                for detail in version_detail["encounter_details"]:
                    batch.append({
                        "game_id": game_id,
                        "location_id": location_id,
                        "pokemon_form_id": pokemon["id"],
                        "method": detail["method"]["name"],
                        "min_level": detail["min_level"],
                        "max_level": detail["max_level"],
                        "notes": ", ".join(
                            condition["name"]
                            for condition in detail["condition_values"]
                        ) or None,
                        "source": "PokeAPI"
                    })

                    if len(batch) >= BATCH_SIZE:
                        insert_batch(batch)
                        imported += len(batch)
                        batch.clear()

                        print(f"Imported {imported} encounter records...")

        if index % 50 == 0:
            print(f"Processed {index}/{len(forms)} Pokémon forms.")

    if batch:
        insert_batch(batch)
        imported += len(batch)

    print("\nEncounter import complete.")
    print(f"Imported encounter records: {imported}")
    print(f"Skipped entries without matching locations: {skipped}")

def inspect_pokedexes():
    url = "https://pokeapi.co/api/v2/pokedex/"
    pokedexes = []

    # Retrieve every page
    while url:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        data = response.json()
        pokedexes.extend(data["results"])
        url = data["next"]

    print("Total Pokédexes:", len(pokedexes))

    # Retrieve details for every Pokédex
    for entry in pokedexes:
        response = requests.get(entry["url"], timeout=30)
        response.raise_for_status()

        dex = response.json()

        region = (
            dex["region"]["name"]
            if dex["region"]
            else "None"
        )

        version_groups = [
            group["name"]
            for group in dex["version_groups"]
        ]

        print(
            f'{dex["name"]} | '
            f'Region: {region} | '
            f'Main series: {dex["is_main_series"]} | '
            f'Entries: {len(dex["pokemon_entries"])} | '
            f'Games: {", ".join(version_groups)}'
        )
def fetch_all_supabase(table, columns="*"):
    """Retrieve every row from a Supabase table."""
    results = []
    offset = 0
    page_size = 1000

    while True:
        response = (
            supabase.table(table)
            .select(columns)
            .range(offset, offset + page_size - 1)
            .execute()
        )

        batch = response.data or []
        results.extend(batch)

        if len(batch) < page_size:
            break

        offset += len(batch)

    return results


def fetch_all_pokeapi(url):
    """Retrieve every page from a PokéAPI endpoint."""
    results = []

    while url:
        response = requests.get(url, timeout=30)
        response.raise_for_status()

        data = response.json()
        results.extend(data["results"])
        url = data["next"]

    return results


def upsert_in_batches(table, records, conflict_columns, batch_size=100):
    """Idempotently insert records in transport-sized batches."""
    inserted = 0

    for start in range(0, len(records), batch_size):
        batch = records[start:start + batch_size]

        for attempt in range(5):
            try:
                supabase.table(table).upsert(
                    batch,
                    on_conflict=conflict_columns,
                    ignore_duplicates=True
                ).execute()

                inserted += len(batch)
                break

            except (
                httpx.TransportError,
                httpx.TimeoutException
            ):
                if attempt == 4:
                    raise

                time.sleep(2 ** attempt)

    return inserted


def import_regional_pokedex_availability():
    print("Loading existing database data...")

    games = fetch_all_supabase(
        "games",
        "id, version_group_id"
    )

    version_groups = fetch_all_supabase(
        "version_groups",
        "id, name"
    )

    species = fetch_all_supabase(
        "pokemon_species",
        "id, name"
    )

    forms = fetch_all_supabase(
        "pokemon_forms",
        "id, species_id, is_default"
    )

    # Build lookup dictionaries.
    species_lookup = {
        row["name"]: row["id"]
        for row in species
    }

    default_forms = {
        row["species_id"]: row["id"]
        for row in forms
        if row["is_default"]
    }

    version_group_lookup = {
        row["name"]: row["id"]
        for row in version_groups
    }

    games_by_version_group = {}

    for game in games:
        games_by_version_group.setdefault(
            game["version_group_id"], []
        ).append(game["id"])

    # Expansion version groups contribute to their base games.
    dlc_game_overrides = {
        "the-isle-of-armor": ["sword", "shield"],
        "the-crown-tundra": ["sword", "shield"],
        "the-teal-mask": ["scarlet", "violet"],
        "the-indigo-disk": ["scarlet", "violet"],
        "mega-dimension": ["legends-za"],
    }

    print("Retrieving regional Pokédexes...")

    pokedex_list = fetch_all_pokeapi(
        "https://pokeapi.co/api/v2/pokedex/"
    )

    availability_pairs = set()
    dex_sources = {}
    unresolved_species = set()
    unresolved_groups = set()
    unmapped_dexes = []

    processed_dexes = 0

    for dex_entry in pokedex_list:
        response = requests.get(
            dex_entry["url"],
            timeout=30
        )
        response.raise_for_status()

        dex = response.json()

        # Exclude National and non-regional Pokédexes.
        if not dex["is_main_series"] or not dex["region"]:
            continue

        dex_name = dex["name"]
        target_games = set()

        

        for group in dex["version_groups"]:
            group_name = group["name"]

            if group_name in dlc_game_overrides:
                target_games.update(
                    dlc_game_overrides[group_name]
                )
                continue

            group_id = version_group_lookup.get(group_name)

            if group_id is None:
                unresolved_groups.add(group_name)
                continue

            target_games.update(
                games_by_version_group.get(group_id, [])
            )

        if not target_games:
            unmapped_dexes.append(dex_name)
            continue

        processed_dexes += 1

        print(
            f"Processing {dex_name}: "
            f"{len(dex['pokemon_entries'])} entries, "
            f"{len(target_games)} games"
        )

        for entry in dex["pokemon_entries"]:
            species_name = entry["pokemon_species"]["name"]

            species_id = species_lookup.get(species_name)

            if species_id is None:
                unresolved_species.add(species_name)
                continue

            form_id = default_forms.get(species_id)

            if form_id is None:
                unresolved_species.add(
                    f"{species_name} (missing default form)"
                )
                continue

            for game_id in target_games:
                pair = (game_id, form_id)

                availability_pairs.add(pair)

                dex_sources.setdefault(
                    pair, set()
                ).add(dex_name)

    # Construct availability records.
    availability_records = [
        {
            "game_id": game_id,
            "pokemon_form_id": form_id
        }
        for game_id, form_id in sorted(availability_pairs)
    ]

    # Construct acquisition records with provenance.
    acquisition_records = [
        {
            "game_id": game_id,
            "pokemon_form_id": form_id,
            "acquisition_method": "regional-pokedex",
            "source": "PokeAPI",
            "notes": (
                "Regional Pokédex: "
                + ", ".join(sorted(dex_sources[(game_id, form_id)]))
            )
        }
        for game_id, form_id in sorted(availability_pairs)
    ]

    print("\nImport summary")
    print("------------------------------")
    print("Regional Pokédexes processed:", processed_dexes)
    print("Unique game/form pairs:", len(availability_records))
    print("Unresolved species:", len(unresolved_species))
    print("Unresolved version groups:", len(unresolved_groups))
    print("Unmapped Pokédexes:", len(unmapped_dexes))

    if unresolved_species:
        print("\nUnresolved species:")
        for name in sorted(unresolved_species):
            print(" ", name)

    if unresolved_groups:
        print("\nUnresolved version groups:")
        for name in sorted(unresolved_groups):
            print(" ", name)

    if unmapped_dexes:
        print("\nUnmapped Pokédexes:")
        for name in sorted(unmapped_dexes):
            print(" ", name)

    print("\nInserting availability records...")

    availability_count = upsert_in_batches(
        "game_availability",
        availability_records,
        "game_id,pokemon_form_id"
    )

    print("Availability upsert requests completed:", availability_count)

    print("\nInserting acquisition records...")

    acquisition_count = upsert_in_batches(
        "game_acquisition_methods",
        acquisition_records,
        "game_id,pokemon_form_id,acquisition_method"
    )

    print("Acquisition upsert requests completed:", acquisition_count)

    print("\nRegional Pokédex import finished.")

def import_pokemon_learnsets():
    print("Loading database reference data...")

    forms = fetch_all_supabase(
        "pokemon_forms",
        columns="id,species_id,name"
    )

    availability = fetch_all_supabase(
        "game_availability",
        columns="game_id,pokemon_form_id"
    )

    games = fetch_all_supabase(
        "games",
        columns="id,version_group_id"
    )

    version_groups = fetch_all_supabase(
        "version_groups",
        columns="id,name"
    )

    moves = fetch_all_supabase(
        "moves",
        columns="id,name"
    )

    available_pairs = {
        (row["game_id"], row["pokemon_form_id"])
        for row in availability
    }

    move_ids_by_name = {
        row["name"]: row["id"]
        for row in moves
    }

    version_group_names = {
        row["id"]: row["name"]
        for row in version_groups
    }

    games_by_version_group = {}

    for game in games:
        version_group_id = game["version_group_id"]

        if version_group_id is not None:
            games_by_version_group.setdefault(
                version_group_id, []
            ).append(game["id"])

    # DLC learnsets are included in the corresponding base games.
        dlc_game_overrides = {
        "the-isle-of-armor": [
            "sword", "shield",
            "the-isle-of-armor-sword", "the-isle-of-armor-shield",
        ],
        "the-crown-tundra": [
            "sword", "shield",
            "the-crown-tundra-sword", "the-crown-tundra-shield",
        ],
        "the-teal-mask": ["scarlet", "violet"],
        "the-indigo-disk": ["scarlet", "violet"],
        "mega-dimension": ["legends-za"],
    }

    # Orre games use standard Generation III level-up learnsets.
    orre_overrides = {
        "ruby-sapphire": ["colosseum"],
        "emerald": ["xd"],
    }

    def fetch_pokemon(pokemon_id):
        url = f"https://pokeapi.co/api/v2/pokemon/{pokemon_id}/"

        for attempt in range(6):
            try:
                response = requests.get(url, timeout=30)

                if response.status_code == 429:
                    time.sleep(min(2 ** attempt, 30))
                    continue

                response.raise_for_status()
                return response.json()

            except requests.RequestException:
                if attempt == 5:
                    raise

                time.sleep(min(2 ** attempt, 30))

        raise RuntimeError(
            f"Could not retrieve Pokémon ID {pokemon_id}"
        )

    def fetch_move_type(move_url):
        for attempt in range(6):
            try:
                response = requests.get(
                    move_url,
                    timeout=30
                )

                if response.status_code == 429:
                    time.sleep(min(2 ** attempt, 30))
                    continue

                response.raise_for_status()
                data = response.json()

                return data["type"]["name"]

            except requests.RequestException:
                if attempt == 5:
                    raise

                time.sleep(min(2 ** attempt, 30))

        return None

    learnset_records = set()
    unmatched_moves = {}
    shadow_moves = set()
    failed_pokemon = []

    total_forms = len(forms)

    print(f"Processing {total_forms} Pokémon forms...")

    for index, form in enumerate(forms, start=1):
        pokemon_id = form["id"]
        form_id = form["id"]

        try:
            pokemon_data = fetch_pokemon(pokemon_id)

        except Exception as error:
            failed_pokemon.append({
                "pokemon_form_id": form_id,
                "name": form["name"],
                "error": str(error)
            })

            continue

        for move_entry in pokemon_data.get("moves", []):
            move_data = move_entry["move"]
            move_name = move_data["name"]

            move_id = move_ids_by_name.get(move_name)

            # Check whether an unmatched move is a Shadow-type move.
            if move_id is None:
                if move_name not in unmatched_moves:
                    try:
                        move_type = fetch_move_type(
                            move_data["url"]
                        )

                        if move_type == "shadow":
                            shadow_moves.add(move_name)
                        else:
                            unmatched_moves[move_name] = (
                                move_data["url"]
                            )

                    except Exception:
                        unmatched_moves[move_name] = (
                            move_data["url"]
                        )

                continue

            for detail in move_entry.get(
                "version_group_details", []
            ):
                version_group_id = detail[
                    "version_group"
                ]["url"].rstrip("/").split("/")[-1]

                version_group_id = int(version_group_id)

                version_group_name = version_group_names.get(
                    version_group_id
                )

                if not version_group_name:
                    continue

                learn_method = detail[
                    "move_learn_method"
                ]["name"]

                level = int(detail["level_learned_at"])

                # Normal games associated with this version group.
                target_games = set(
                    games_by_version_group.get(
                        version_group_id, []
                    )
                )

                if version_group_name == "sword-shield":
                    target_games.update([
                        "the-isle-of-armor-sword",
                        "the-isle-of-armor-shield",
                        "the-crown-tundra-sword",
                        "the-crown-tundra-shield"
                    ])

                # DLC version groups contribute to base games.
                if version_group_name in dlc_game_overrides:
                    target_games.update(
                        dlc_game_overrides[version_group_name]
                    )

                # Add the Orre games using their specified source.
                orre_games = orre_overrides.get(
                    version_group_name, []
                )

                for game_id in orre_games:
                    if learn_method == "level-up":
                        target_games.add(game_id)

                for game_id in target_games:
                    # Orre receives level-up moves only.
                    if game_id in ("colosseum", "xd"):
                        if learn_method != "level-up":
                            continue

                    # Never insert a form unavailable in that game.
                    if (game_id, form_id) not in available_pairs:
                        continue

                    learnset_records.add((
                        game_id,
                        form_id,
                        move_id,
                        learn_method,
                        level
                    ))

        if index % 50 == 0 or index == total_forms:
            print(
                f"Processed {index}/{total_forms} Pokémon forms..."
            )

    print("\nPreparing learnset records...")

    records = [
        {
            "game_id": game_id,
            "pokemon_form_id": form_id,
            "move_id": move_id,
            "learn_method": learn_method,
            "level": level,
            "source": "PokeAPI"
        }
        for (
            game_id,
            form_id,
            move_id,
            learn_method,
            level
        ) in learnset_records
    ]

    print(f"Learnset records prepared: {len(records)}")

    print("\nInserting learnsets...")

    upserted = upsert_in_batches(
        "pokemon_learnsets",
        records,
        conflict_columns=(
            "game_id,pokemon_form_id,move_id,learn_method,level"
        ),
        batch_size=100
    )

    print("\nLearnset import summary")
    print("------------------------------")
    print(f"Pokémon forms processed: {total_forms}")
    print(f"Learnset records prepared: {len(records)}")
    print(f"Upsert requests completed: {upserted}")
    print(f"Shadow moves excluded: {len(shadow_moves)}")
    print(f"Unmatched non-Shadow moves: {len(unmatched_moves)}")
    print(f"Failed Pokémon requests: {len(failed_pokemon)}")

    if shadow_moves:
        print("\nExcluded Shadow moves:")
        for name in sorted(shadow_moves):
            print(f"  {name}")

    if unmatched_moves:
        print("\nUnmatched moves:")
        for name, url in sorted(unmatched_moves.items()):
            print(f"  {name}: {url}")

    if failed_pokemon:
        print("\nFailed Pokémon requests:")
        for failure in failed_pokemon:
            print(
                f"  {failure['name']} "
                f"(form ID {failure['pokemon_form_id']}): "
                f"{failure['error']}"
            )

    print("\nLearnset import finished.")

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

if __name__ == "__main__":
    test_connection()
    import_female_za_learnsets()
    import_regional_learnsets()