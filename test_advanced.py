"""
Test script to verify the advanced statistics fetching logic.
This extracts the core logic from bot.py to run in isolation.
"""
import requests
import sys
from config import FOOTBALL_API_KEY, FOOTBALL_API_URL

# Mock cache
TEAM_STATS_CACHE = {}

def get_team_stats(team_id, league_id, season):
    """Fetch team statistics from API-Sports with caching."""
    if not FOOTBALL_API_KEY:
        print("❌ No API Key configured in config.py")
        return None

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    url = f"{FOOTBALL_API_URL}/teams/statistics"
    params = {
        "league": league_id,
        "season": season,
        "team": team_id
    }

    print(f"📡 Fetching stats for Team {team_id} (League {league_id}, Season {season})...")
    
    try:
        res = requests.get(url, headers=headers, params=params)
        data = res.json()
        
        if data.get("errors"):
            print(f"  ❌ API Error: {data['errors']}")
            return None
        
        response = data.get("response", {})
        if not response:
            print("  ⚠️ Empty response")
            return None

        goals = response.get("goals", {})
        cards = response.get("cards", {})
        
        # Calculate stats
        total_matches = response.get("fixtures", {}).get("played", {}).get("total", 1)
        
        total_yellow = 0
        for interval in cards.get("yellow", {}).values():
            if isinstance(interval, dict) and "total" in interval and interval["total"] is not None:
                total_yellow += interval["total"]
                
        stats = {
            "goals_for_avg": float(goals.get("for", {}).get("average", {}).get("total", 0)),
            "goals_against_avg": float(goals.get("against", {}).get("average", {}).get("total", 0)),
            "yellow_cards_avg": total_yellow / total_matches if total_matches > 0 else 0,
            "scoring_minutes": goals.get("for", {}).get("minute", {}),
        }
        
        print("  ✅ Stats retrieved:")
        print(f"     - Goals For: {stats['goals_for_avg']}")
        print(f"     - Goals Against: {stats['goals_against_avg']}")
        print(f"     - Avg Yellow Cards: {stats['yellow_cards_avg']:.2f}")
        return stats

    except Exception as e:
        print(f"  ❌ Exception: {e}")
        return None

# Test with Arsenal (42) in EPL (39) for Season 2024 (or 2023 if 24 not started)
# Using 2023 to be safe as 'current' might be 2024/25
stats = get_team_stats(42, 39, 2023)

if stats:
    print("\n✅ Verification Successful!")
else:
    print("\n❌ Verification Failed.")
