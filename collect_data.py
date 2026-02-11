import requests
import time
import json
from config import FOOTBALL_API_KEY, FOOTBALL_API_URL

HEADERS = {
    "x-apisports-key": FOOTBALL_API_KEY
}

# Top 5 leagues
LEAGUES = {
    "EPL": 39,
    "LaLiga": 140,
    "SerieA": 135,
    "Bundesliga": 78,
    "Ligue1": 61,
}

# Only completed seasons for safety
SEASONS = [2022, 2023, 2024, 2025]  # 2025 may be partial

all_matches = []

for league_name, league_id in LEAGUES.items():
    for season in SEASONS:
        print(f"Fetching {league_name} {season}...")

        url = f"{FOOTBALL_API_URL}/fixtures?league={league_id}&season={season}"
        response = requests.get(url, headers=HEADERS)

        if response.status_code != 200:
            print(f"❌ Failed to fetch {league_name} {season}, status code {response.status_code}")
            continue

        try:
            data = response.json().get("response", [])
        except Exception as e:
            print(f"❌ JSON parse error for {league_name} {season}: {e}")
            continue

        print(f"{league_name} {season} returned {len(data)} matches")

        if len(data) > 0:
            all_matches.extend(data)
        else:
            print(f"⚠️ Warning: No matches found for {league_name} {season}")

        time.sleep(1)  # Respect rate limits

# Save raw data if we got anything
if len(all_matches) > 0:
    with open("raw_matches.json", "w") as f:
        json.dump(all_matches, f)
    print(f"✅ Saved {len(all_matches)} matches to raw_matches.json")
else:
    print("⚠️ No matches were fetched. Check your API key and season availability.")