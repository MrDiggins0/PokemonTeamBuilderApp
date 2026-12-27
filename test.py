import requests

response = requests.get(
    "https://pokeapi.co/api/v2/pokemon/1/",
    timeout=30
)
response.raise_for_status()

data = response.json()

version_groups = set()

for move in data["moves"]:
    for detail in move["version_group_details"]:
        version_groups.add(
            detail["version_group"]["name"]
        )

for name in sorted(version_groups):
    print(name)