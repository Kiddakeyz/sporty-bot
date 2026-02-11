"""
Football-Data.org — FREE alternative API for fetching future matches.

This API is completely free (10 requests/min) and covers 12 competitions:
  - Premier League, La Liga, Serie A, Bundesliga, Ligue 1
  - Champions League, Eredivisie, Primeira Liga, Championship
  - Serie A (Brazil), World Cup, European Championship

Get your free API key at: https://www.football-data.org/client/register
Then update FOOTBALL_DATA_ORG_KEY in config.py.

Usage:
    python football_data_org.py              # All free competitions, next 7 days
    python football_data_org.py PL           # Premier League only
    python football_data_org.py PL 14        # Premier League, next 14 days
"""

import sys
import requests
from datetime import datetime, timedelta
from config import FOOTBALL_DATA_ORG_KEY, FOOTBALL_DATA_ORG_URL

# Competition codes for football-data.org (FREE tier)
COMPETITIONS = {
    "PL": "Premier League",
    "PD": "La Liga",
    "SA": "Serie A",
    "BL1": "Bundesliga",
    "FL1": "Ligue 1",
    "CL": "Champions League",
    "DED": "Eredivisie",
    "PPL": "Primeira Liga",
    "ELC": "Championship",
    "BSA": "Serie A (Brazil)",
    "WC": "FIFA World Cup",
    "EC": "European Championship",
}


def fetch_matches_free(competition_code=None, days_ahead=7):
    """
    Fetch upcoming matches from football-data.org (FREE API).

    Args:
        competition_code: e.g. 'PL', 'PD', 'SA', or None for all.
        days_ahead: Number of days to look ahead.

    Returns:
        List of match dicts.
    """
    headers = {"X-Auth-Token": FOOTBALL_DATA_ORG_KEY}

    date_from = datetime.now().strftime("%Y-%m-%d")
    date_to = (datetime.now() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    all_matches = []

    if competition_code:
        # Fetch for a specific competition
        competitions_to_fetch = {competition_code: COMPETITIONS.get(competition_code, competition_code)}
    else:
        # Fetch all free-tier competitions
        competitions_to_fetch = COMPETITIONS

    for code, name in competitions_to_fetch.items():
        url = f"{FOOTBALL_DATA_ORG_URL}/competitions/{code}/matches"
        params = {
            "dateFrom": date_from,
            "dateTo": date_to,
            "status": "SCHEDULED",
        }

        try:
            res = requests.get(url, headers=headers, params=params)

            if res.status_code == 403:
                print(f"  🔒 {name}: Not available on free tier or invalid API key")
                continue
            elif res.status_code == 429:
                print(f"  ⏳ Rate limited! Wait a moment and try again.")
                break

            res.raise_for_status()
            data = res.json()
            matches = data.get("matches", [])
            print(f"  ✅ {name}: {len(matches)} upcoming matches")

            for match in matches:
                all_matches.append({
                    "competition": name,
                    "home_team": match["homeTeam"]["name"],
                    "away_team": match["awayTeam"]["name"],
                    "date": match["utcDate"],
                    "matchday": match.get("matchday", ""),
                    "stage": match.get("stage", ""),
                })

        except requests.RequestException as e:
            print(f"  ❌ Error for {name}: {e}")

    all_matches.sort(key=lambda m: m["date"])
    return all_matches


def display_matches(matches):
    """Pretty-print the match list."""
    if not matches:
        print("\n🚫 No upcoming matches found.")
        print("💡 Make sure you've set your free API key in config.py")
        print("   Get one at: https://www.football-data.org/client/register")
        return

    print(f"\n{'='*60}")
    print(f"  ⚽ {len(matches)} UPCOMING MATCHES (football-data.org)")
    print(f"{'='*60}")

    current_date = ""
    for match in matches:
        match_dt = datetime.fromisoformat(match["date"].replace("Z", "+00:00"))
        date_str = match_dt.strftime("%A, %B %d %Y")
        time_str = match_dt.strftime("%H:%M UTC")

        if date_str != current_date:
            current_date = date_str
            print(f"\n📅 {date_str}")
            print(f"{'─'*50}")

        print(f"  🏟️  {match['home_team']} vs {match['away_team']}")
        print(f"     ⏰ {time_str}  |  🏆 {match['competition']} — Matchday {match['matchday']}")
        print()


def main():
    comp_filter = None
    days_ahead = 7

    if len(sys.argv) >= 2:
        comp_code = sys.argv[1].upper()
        if comp_code in COMPETITIONS:
            comp_filter = comp_code
            print(f"🔍 Filtering: {COMPETITIONS[comp_code]}")
        else:
            print(f"❌ Unknown competition '{comp_code}'.")
            print(f"   Available: {', '.join(COMPETITIONS.keys())}")
            sys.exit(1)

    if len(sys.argv) >= 3:
        try:
            days_ahead = int(sys.argv[2])
        except ValueError:
            print("❌ Days must be a number.")
            sys.exit(1)

    print(f"📡 Fetching matches for the next {days_ahead} days (FREE API)...\n")
    matches = fetch_matches_free(competition_code=comp_filter, days_ahead=days_ahead)
    display_matches(matches)


if __name__ == "__main__":
    main()
