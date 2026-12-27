
import csv
import json
import os
import re
import unicodedata

import requests
from dotenv import load_dotenv
from supabase import create_client


SOURCE_URL = (
    "https://raw.githubusercontent.com/"
    "Scotts-Thoughts/pokemon-data/main/"
    "pokedex/legends_za.js"
)

PAGE_SIZE = 1000

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_ROLE_KEY")

if not SUPABASE_URL or not SUPABASE_KEY:
    raise RuntimeError(
        "SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY "
        "must be set in your .env file."
    )

db = create_client(SUPABASE_URL, SUPABASE_KEY)

session = requests.Session()
session.headers.update({
    "User-Agent": "PokemonTeamBuilderLearnsetAudit/1.0"
})


def read_all_rows(table, columns, filters=()):
    """Read every matching row using pagination."""
    rows = []
    offset = 0

    while True:
        query = db.table(table).select(columns)

        for column, value in filters:
            query = query.eq(column, value)

        result = query.range(
            offset, offset + PAGE_SIZE - 1
        ).execute()

        batch = result.data or []
        rows.extend(batch)

        if len(batch) < PAGE_SIZE:
            break

        offset += PAGE_SIZE

    return rows


def get_reference_pokedex():
    print("Downloading the Legends: Z-A reference dataset...")

    response = session.get(SOURCE_URL, timeout=90)
    response.raise_for_status()

    source = response.text.strip()
    prefix = "export const pokedex ="

    if not source.startswith(prefix):
        raise RuntimeError(
            "Unexpected reference dataset format."
        )

    source = source[len(prefix):].strip()

    if source.endswith(";"):
        source = source[:-1]

    pokedex = json.loads(source)

    if not isinstance(pokedex, dict) or not pokedex:
        raise RuntimeError(
            "Reference dataset was empty or invalid."
        )

    print(f"Reference entries downloaded: {len(pokedex)}")

    return pokedex


def normalize_name(value):
    value = unicodedata.normalize(
        "NFKD", str(value)
    ).encode("ascii", "ignore").decode()

    value = value.lower().replace("’", "").replace("'", "")
    value = re.sub(r"[^a-z0-9]+", "-", value).strip("-")

    return value


def form_key_variants(value):
    value = normalize_name(value)

    value = re.sub(r"-(alolan)$", "-alola", value)
    value = re.sub(r"-(galarian)$", "-galar", value)
    value = re.sub(r"-(hisuian)$", "-hisui", value)
    value = re.sub(r"-(paldean)$", "-paldea", value)

    variants = {value}

    for suffix in ("forme", "form", "mode", "drive"):
        if value.endswith("-" + suffix):
            variants.add(value[:-(len(suffix) + 1)])

    return variants


def write_csv(filename, headers, rows):
    with open(
        filename, "w", newline="", encoding="utf-8-sig"
    ) as file:
        writer = csv.DictWriter(
            file, fieldnames=headers
        )
        writer.writeheader()
        writer.writerows(rows)


def main():
    reference = get_reference_pokedex()

    print("\nReading Supabase reference data...")

    forms = read_all_rows(
        "pokemon_forms",
        "id,species_id,name,is_default"
    )

    species = read_all_rows(
        "pokemon_species",
        "id,name"
    )

    availability = read_all_rows(
        "game_availability",
        "game_id,pokemon_form_id",
        (("game_id", "legends-za"),)
    )

    moves = read_all_rows(
        "moves",
        "id,name"
    )

    existing_rows = read_all_rows(
        "pokemon_learnsets",
        "pokemon_form_id,move_id,learn_method,level",
        (
            ("game_id", "legends-za"),
            ("learn_method", "machine")
        )
    )

    available_form_ids = {
        row["pokemon_form_id"]
        for row in availability
    }

    forms_by_species = {}
    form_by_id = {}

    for form in forms:
        if form["id"] not in available_form_ids:
            continue

        forms_by_species.setdefault(
            form["species_id"], []
        ).append(form)

        form_by_id[form["id"]] = form

    species_by_id = {
        row["id"]: row["name"]
        for row in species
    }

    move_id_by_name = {
        normalize_name(row["name"]): row["id"]
        for row in moves
    }

    move_name_by_id = {
        row["id"]: row["name"]
        for row in moves
    }

    existing = {
        (
            row["pokemon_form_id"],
            row["move_id"],
            row["learn_method"],
            row["level"]
        )
        for row in existing_rows
    }

    expected = set()
    matched_form_ids = set()

    unresolved_reference_forms = []
    unknown_moves = []

    print("\nComparing reference data against ZA forms...")

    for index, (display_name, entry) in enumerate(
        reference.items(), start=1
    ):
        national_id = entry.get("national_dex_number")

        if national_id is None:
            continue

        candidates = forms_by_species.get(
            national_id, []
        )

        # Ignore entries for Pokémon not available in ZA.
        if not candidates:
            continue

        # Mega forms are not separate forms in the
        # team's normal obtainable-Pokémon dataset.
        if display_name.lower().startswith("mega "):
            continue

        reference_keys = form_key_variants(display_name)

        matched_forms = [
            form for form in candidates
            if form_key_variants(form["name"])
            & reference_keys
        ]

        species_name = species_by_id.get(
            national_id, ""
        )

        # Default species form fallback.
        if (
            not matched_forms
            and reference_keys
            & form_key_variants(species_name)
        ):
            defaults = [
                form for form in candidates
                if form.get("is_default")
            ]

            if len(defaults) == 1:
                matched_forms = defaults
            elif len(candidates) == 1:
                matched_forms = candidates

        if not matched_forms:
            unresolved_reference_forms.append({
                "reference_name": display_name,
                "national_id": national_id,
                "species": species_name,
                "candidate_forms": "; ".join(
                    f'{f["id"]}:{f["name"]}'
                    for f in candidates
                )
            })
            continue

        for form in matched_forms:
            form_id = form["id"]
            matched_form_ids.add(form_id)

            for move_name in entry.get(
                "tm_hm_learnset", []
            ):
                move_key = normalize_name(move_name)
                move_id = move_id_by_name.get(move_key)

                if move_id is None:
                    unknown_moves.append({
                        "pokemon": display_name,
                        "pokemon_form_id": form_id,
                        "move": move_name
                    })
                    continue

                expected.add((
                    form_id,
                    move_id,
                    "machine",
                    0
                ))

        if index % 50 == 0:
            print(
                f"Processed {index}/"
                f"{len(reference)} reference entries..."
            )

    missing = expected - existing

    database_only = {
        record for record in existing
        if record[0] in matched_form_ids
    } - expected

    unmatched_available_forms = [
        {
            "pokemon_form_id": form_id,
            "species": species_by_id.get(
                form_by_id[form_id]["species_id"], ""
            ),
            "form_name": form_by_id[form_id]["name"]
        }
        for form_id in sorted(
            available_form_ids - matched_form_ids
        )
    ]

    missing_rows = []

    for form_id, move_id, method, level in sorted(missing):
        form = form_by_id[form_id]

        missing_rows.append({
            "pokemon_form_id": form_id,
            "species": species_by_id.get(
                form["species_id"], ""
            ),
            "form_name": form["name"],
            "move": move_name_by_id[move_id],
            "learn_method": method,
            "level": level
        })

    database_only_rows = []

    for form_id, move_id, method, level in sorted(
        database_only
    ):
        form = form_by_id[form_id]

        database_only_rows.append({
            "pokemon_form_id": form_id,
            "species": species_by_id.get(
                form["species_id"], ""
            ),
            "form_name": form["name"],
            "move": move_name_by_id[move_id],
            "learn_method": method,
            "level": level
        })

    write_csv(
        "mega_dimension_missing_tm_compatibility.csv",
        [
            "pokemon_form_id",
            "species",
            "form_name",
            "move",
            "learn_method",
            "level"
        ],
        missing_rows
    )

    write_csv(
        "mega_dimension_database_only_tm_compatibility.csv",
        [
            "pokemon_form_id",
            "species",
            "form_name",
            "move",
            "learn_method",
            "level"
        ],
        database_only_rows
    )

    write_csv(
        "mega_dimension_unresolved_reference_forms.csv",
        [
            "reference_name",
            "national_id",
            "species",
            "candidate_forms"
        ],
        unresolved_reference_forms
    )

    write_csv(
        "mega_dimension_unmatched_za_forms.csv",
        [
            "pokemon_form_id",
            "species",
            "form_name"
        ],
        unmatched_available_forms
    )

    write_csv(
        "mega_dimension_unknown_moves.csv",
        [
            "pokemon",
            "pokemon_form_id",
            "move"
        ],
        unknown_moves
    )

    present = len(expected & existing)

    print("\n========== ZA TM COMPATIBILITY AUDIT ==========")
    print(f"Reference entries:                 {len(reference)}")
    print(f"ZA available forms:                {len(available_form_ids)}")
    print(f"Matched ZA forms:                  {len(matched_form_ids)}")
    print(f"Expected TM assignments:           {len(expected)}")
    print(f"Assignments present in ZA:         {present}")
    print(f"Assignments missing from ZA:       {len(missing)}")
    print(f"Database-only assignments:         {len(database_only)}")
    print(f"Unresolved reference forms:        {len(unresolved_reference_forms)}")
    print(f"Unmatched ZA forms:                {len(unmatched_available_forms)}")
    print(f"Moves absent from moves table:     {len(unknown_moves)}")

    print("\nCSV reports written:")
    print("  mega_dimension_missing_tm_compatibility.csv")
    print("  mega_dimension_database_only_tm_compatibility.csv")
    print("  mega_dimension_unresolved_reference_forms.csv")
    print("  mega_dimension_unmatched_za_forms.csv")
    print("  mega_dimension_unknown_moves.csv")

    print("\nREAD-ONLY: No Supabase records were changed.")

    if unmatched_available_forms or unresolved_reference_forms:
        print(
            "\nWARNING: Form matching is incomplete. "
            "Review the unmatched-form reports before "
            "treating the comparison as conclusive."
        )


if __name__ == "__main__":
    main()
