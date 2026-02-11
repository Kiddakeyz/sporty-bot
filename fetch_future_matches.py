"""
Standalone script to fetch future football matches from API-Sports.
Run this independently to test your API connection and see upcoming fixtures.

Usage:
    python fetch_future_matches.py              # All leagues, next 7 days
    python fetch_future_matches.py EPL           # Only EPL
    python fetch_future_matches.py LaLiga 14     # La Liga, next 14 days
"""

import sys
import requests
from datetime import datetime, timedelta
from config import FOOTBALL_API_KEY, FOOTBALL_API_URL

# League IDs for API-Sports
LEAGUES = {
    "EPL": 39,
    "LaLiga": 140,
    "SerieA": 135,
    "Bundesliga": 78,
    "Ligue1": 61,
}


def get_current_season():
    """European seasons start in August. API expects the start year."""
    now = datetime.now()
    return now.year if now.month >= 8 else now.year - 1


def fetch_future_matches(league_id=None, days_ahead=7):
    """
    Fetch upcoming scheduled matches from API-Sports.

    Args:
        league_id: Specific league ID, or None for all leagues.
        days_ahead: Number of days to look ahead.

    Returns:
        List of match dicts with home_team, away_team, date, league info.
    """
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    season = get_current_season()

    today = datetime.now().strftime("%Y-%m-%d")
    end_date = (datetime.now() + timedelta(days=days_ahead)).strftime("%Y-%m-%d")

    leagues_to_fetch = (
        {k: v for k, v in LEAGUES.items() if v == league_id}
        if league_id
        else LEAGUES
    )

    all_matches = []

    for league_name, lid in leagues_to_fetch.items():
        params = {
            "league": lid,
            "season": season,
            "from": today,
            "to": end_date,
            "status": "NS",  # Not Started
        }

        try:
            res = requests.get(f"{FOOTBALL_API_URL}/fixtures", headers=headers, params=params)
            res.raise_for_status()
            data = res.json()

            if data.get("errors"):
                print(f"  ⚠️  API error for {league_name}: {data['errors']}")
                continue

            fixtures = data.get("response", [])
            print(f"  ✅ {league_name}: {len(fixtures)} upcoming matches")

            for fixture in fixtures:
                all_matches.append({
                    "league": league_name,
                    "home_team": fixture["teams"]["home"]["name"],
                    "away_team": fixture["teams"]["away"]["name"],
                    "date": fixture["fixture"]["date"],
                    "venue": fixture["fixture"].get("venue", {}).get("name", "TBD"),
                    "round": fixture["league"].get("round", ""),
                })

        except requests.RequestException as e:
            print(f"  ❌ Network error for {league_name}: {e}")

    # Sort by date
    all_matches.sort(key=lambda m: m["date"])
    return all_matches


def display_matches(matches):
    """Pretty-print the match list."""
    if not matches:
        print("\n🚫 No upcoming matches found.")
        print("💡 If your API-Sports plan doesn't cover the current season,")
        print("   try the FREE alternative: python football_data_org.py")
        return

    print(f"\n{'='*60}")
    print(f"  ⚽ {len(matches)} UPCOMING MATCHES")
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
        print(f"     ⏰ {time_str}  |  🏆 {match['league']} — {match['round']}")
        print(f"     📍 {match['venue']}")
        print()


def main():
    league_filter = None
    days_ahead = 7

    # Parse CLI arguments
    if len(sys.argv) >= 2:
        league_name = sys.argv[1]
        if league_name in LEAGUES:
            league_filter = LEAGUES[league_name]
            print(f"🔍 Filtering: {league_name} only")
        else:
            print(f"❌ Unknown league '{league_name}'. Available: {', '.join(LEAGUES.keys())}")
            sys.exit(1)

    if len(sys.argv) >= 3:
        try:
            days_ahead = int(sys.argv[2])
        except ValueError:
            print("❌ Days must be a number.")
            sys.exit(1)

    print(f"📡 Fetching matches for the next {days_ahead} days...\n")
    matches = fetch_future_matches(league_id=league_filter, days_ahead=days_ahead)
    display_matches(matches)


if __name__ == "__main__":
    main()
