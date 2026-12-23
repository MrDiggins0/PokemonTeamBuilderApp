
import os
import requests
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

def import_form_details():
    print("Fetching Pokémon form details...")

    forms = []
    page_size = 1000
    start = 0

    while True:
        response = supabase.table("pokemon_forms").select(
            "id, name"
        ).range(start, start + page_size - 1).execute()

        forms.extend(response.data)

        if len(response.data) < page_size:
            break

        start += page_size

    print(f"Found {len(forms)} forms.")

    ability_records = []
    stat_records = []

    for index, form in enumerate(forms, start=1):
        pokemon_id = form["id"]

        response = requests.get(
            f"https://pokeapi.co/api/v2/pokemon/{pokemon_id}/",
            timeout=30
        )
        response.raise_for_status()
        pokemon = response.json()

        for ability in pokemon["abilities"]:
            ability_id = int(
                ability["ability"]["url"].rstrip("/").split("/")[-1]
            )

            ability_records.append({
                "pokemon_form_id": pokemon_id,
                "ability_id": ability_id,
                "is_hidden": ability["is_hidden"]
            })

        for stat in pokemon["stats"]:
            stat_records.append({
                "pokemon_form_id": pokemon_id,
                "stat_name": stat["stat"]["name"],
                "base_stat": stat["base_stat"]
            })

        if index % 50 == 0:
            print(f"Processed {index}/{len(forms)} forms...")

    for start in range(0, len(ability_records), 500):
        supabase.table("pokemon_form_abilities").upsert(
            ability_records[start:start + 500]
        ).execute()

    for start in range(0, len(stat_records), 500):
        supabase.table("pokemon_form_stats").upsert(
            stat_records[start:start + 500]
        ).execute()

    print(f"Imported abilities for {len(forms)} forms.")
    print(f"Imported {len(stat_records)} base stats.")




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


if __name__ == "__main__":
    test_connection()
    import_version_groups_and_games()