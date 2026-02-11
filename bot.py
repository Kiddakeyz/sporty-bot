import pandas as pd
import joblib
from datetime import datetime, timedelta
import requests
from telegram import Update
from telegram.ext import ApplicationBuilder, CommandHandler, ContextTypes
from config import (
    FOOTBALL_API_KEY, FOOTBALL_API_URL,
    FOOTBALL_DATA_ORG_KEY, FOOTBALL_DATA_ORG_URL,
)

# ---------------------------
# Config
# ---------------------------
import os
# ... imports ...

# ---------------------------
# Config
# ---------------------------
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN")


# Global Cache for Team Stats to avoid API rate limits
# Key: f"{team_id}_{season}", Value: stats_dict
TEAM_STATS_CACHE = {}

# Load trained model and historical dataset
model = joblib.load("football_model.pkl")
df_history = pd.read_csv("football_dataset.csv")

# Map prediction integers to readable text
RESULT_MAPPING = {0: "Away Win", 1: "Draw", 2: "Home Win"}

# Track last match date for fatigue calculation
last_match_date = {}
for _, row in df_history.iterrows():
    date = pd.to_datetime(row["date"])
    last_match_date[row["home_team"]] = date
    last_match_date[row["away_team"]] = date

# ---------------------------
# League mappings for both APIs
# ---------------------------
API_SPORTS_LEAGUES = {
    "EPL": 39,
    "LaLiga": 140,
    "SerieA": 135,
    "Bundesliga": 78,
    "Ligue1": 61,
}

FDO_LEAGUES = {
    "EPL": "PL",
    "LaLiga": "PD",
    "SerieA": "SA",
    "Bundesliga": "BL1",
    "Ligue1": "FL1",
}

LEAGUES = list(API_SPORTS_LEAGUES.keys())


def get_current_season():
    """European football seasons span two years (e.g., 2025-2026).
    The API expects the year the season started."""
    now = datetime.now()
    return now.year if now.month >= 8 else now.year - 1


# ---------------------------
# Feature calculation (Old Model)
# ---------------------------
def get_fatigue(team, match_date):
    if team not in last_match_date:
        last_match_date[team] = match_date
        return 7
    delta = (match_date - last_match_date[team]).days
    last_match_date[team] = match_date
    return delta

def compute_features(match):
    """Compute features for a single match dict"""
    match_date = pd.to_datetime(match["date"])
    home_team = match["home_team"]
    away_team = match["away_team"]

    # Last 5 matches averages
    home_past = df_history[df_history["home_team"] == home_team].tail(5)
    away_past = df_history[df_history["away_team"] == away_team].tail(5)

    home_goals_avg = home_past["home_goals"].mean() if not home_past.empty else 1.0
    away_goals_avg = away_past["away_goals"].mean() if not away_past.empty else 1.0
    goal_diff_avg = home_goals_avg - away_goals_avg

    # Fatigue
    home_fatigue = get_fatigue(home_team, match_date)
    away_fatigue = get_fatigue(away_team, match_date)

    return {
        "home_goals_avg": home_goals_avg,
        "away_goals_avg": away_goals_avg,
        "goal_diff_avg": goal_diff_avg,
        "home_fatigue": home_fatigue,
        "away_fatigue": away_fatigue
    }

def predict_match_winner(match):
    features = compute_features(match)
    X = pd.DataFrame([features])
    pred = model.predict(X)[0]
    prob = model.predict_proba(X)[0]
    return pred, prob


# ---------------------------
# Advanced Predictions (New)
# ---------------------------
def get_team_stats(team_id, league_id, season):
    """Fetch team statistics from API-Sports with caching."""
    cache_key = f"{team_id}_{league_id}_{season}"
    if cache_key in TEAM_STATS_CACHE:
        return TEAM_STATS_CACHE[cache_key]

    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    url = f"{FOOTBALL_API_URL}/teams/statistics"
    params = {
        "league": league_id,
        "season": season,
        "team": team_id
    }

    try:
        res = requests.get(url, headers=headers, params=params)
        data = res.json()
        
        if data.get("errors"):
            print(f"  [Stats API Error] {data['errors']}")
            return None
        
        response = data.get("response", {})
        if not response:
            return None

        # Parse relevant stats
        goals = response.get("goals", {})
        cards = response.get("cards", {})
        corners_total = 0
        
        # Corners might be nested differently or absent depending on league coverage
        # Often it's in 'fixtures' -> 'played' etc, but simple 'avg' is best if available
        # API-Sports sends corners in complex structure sometimes.
        # Let's try to get average corners simply if available, else 0.
        # Actually API-Sports response usually has 'lineups', 'fixtures', 'goals', 'penalty'.
        # Corners are NOT always in a top-level 'average'.
        # We might have to rely on recent form from `fixtures` array if we fetched detailed matches.
        # But wait, the /teams/statistics endpoint DOES return 'cards', 'goals'.
        # Corners are sadly NOT in the standard /teams/statistics response for basic plans always.
        # Let's check 'clean_sheet', 'failed_to_score'.
        
        # Wait, API-Sports documentation says /teams/statistics returns:
        # goals, fixtures, longest_series, clean_sheet, failed_to_score, penalty, lineups, cards, corners (PRO feature?)
        # Let's assume 'cards' and 'goals' are available.
        # If 'corners' is missing, we return None for corners.
        
        # Actually, let's look for 'corners' key if present.
        
        stats = {
            "goals_for_avg": float(goals.get("for", {}).get("average", {}).get("total", 1.5)),
            "goals_against_avg": float(goals.get("against", {}).get("average", {}).get("total", 1.2)),
            "yellow_cards_avg": 0.0, # Will calculate below
            "red_cards_avg": 0.0,
            "scoring_minutes": goals.get("for", {}).get("minute", {}), # Dict of 0-15, 16-30 etc.
        }

        # Calculate card averages manually from totals if averages aren't explicit
        # Cards in response: "yellow": { "0-15": { "total": 1, "percentage": "10.00%"}, ... }
        # We need total match count first
        total_matches = response.get("fixtures", {}).get("played", {}).get("total", 1)
        if total_matches > 0:
            # Sum up yellow cards from time intervals
            total_yellow = 0
            for interval in cards.get("yellow", {}).values():
                if isinstance(interval, dict) and "total" in interval and interval["total"] is not None:
                    total_yellow += interval["total"]
            
            total_red = 0
            for interval in cards.get("red", {}).values():
                if isinstance(interval, dict) and "total" in interval and interval["total"] is not None:
                    total_red += interval["total"]
            
            stats["yellow_cards_avg"] = total_yellow / total_matches
            stats["red_cards_avg"] = total_red / total_matches

        # Store in cache
        TEAM_STATS_CACHE[cache_key] = stats
        return stats

    except Exception as e:
        print(f"  [Stats Fetch Error] {e}")
        return None


def predict_advanced(match):
    """Generate advanced predictions using fetched team stats."""
    # Only works if we have team_ids from API-Sports
    if "home_id" not in match or "away_id" not in match:
        return None

    league_name = match.get("league")
    league_id = API_SPORTS_LEAGUES.get(league_name)
    season = get_current_season()

    home_stats = get_team_stats(match["home_id"], league_id, season)
    away_stats = get_team_stats(match["away_id"], league_id, season)

    if not home_stats or not away_stats:
        return None

    # 1. Goal Prediction (Over/Under 2.5)
    # Expected Goals = (Home Attack + Away Defense + Away Attack + Home Defense) / 2
    avg_total_goals = (
        home_stats["goals_for_avg"] + away_stats["goals_against_avg"] +
        away_stats["goals_for_avg"] + home_stats["goals_against_avg"]
    ) / 2.0

    # 2. Card Prediction
    avg_total_cards = home_stats["yellow_cards_avg"] + away_stats["yellow_cards_avg"]

    # 3. First Goal Timing
    # Simple heuristic: Find 15-min interval where both teams score/concede most
    intervals = ["0-15", "16-30", "31-45", "46-60", "61-75", "76-90"]
    best_interval = "Unknown"
    max_prob = -1

    for interval in intervals:
        # Sum of % of goals scored in this interval by both teams
        h_prob = home_stats["scoring_minutes"].get(interval, {}).get("percentage", "0%").strip("%")
        a_prob = away_stats["scoring_minutes"].get(interval, {}).get("percentage", "0%").strip("%")
        
        try:
            total_activity = (float(h_prob) if h_prob else 0) + (float(a_prob) if a_prob else 0)
            if total_activity > max_prob:
                max_prob = total_activity
                best_interval = interval
        except:
            continue

    return {
        "total_goals_exp": avg_total_goals,
        "total_cards_exp": avg_total_cards,
        "first_goal_window": best_interval,
        "likely_bts": (home_stats["goals_for_avg"] > 1.0 and away_stats["goals_for_avg"] > 1.0)
    }


# ---------------------------
# Data fetching with fallback
# ---------------------------
def fetch_from_api_sports(league_names=None):
    """Try fetching upcoming matches from API-Sports."""
    headers = {"x-apisports-key": FOOTBALL_API_KEY}
    season = get_current_season()
    targets = league_names or LEAGUES

    matches = []
    for name in targets:
        league_id = API_SPORTS_LEAGUES.get(name)
        if not league_id:
            continue

        params = {"league": league_id, "season": season, "status": "NS"}
        try:
            res = requests.get(f"{FOOTBALL_API_URL}/fixtures", headers=headers, params=params)
            data = res.json()

            if data.get("errors"):
                # Silently ignore errors for normal flow, mostly season limits
                continue

            for fixture in data.get("response", []):
                matches.append({
                    "home_team": fixture["teams"]["home"]["name"],
                    "away_team": fixture["teams"]["away"]["name"],
                    "home_id": fixture["teams"]["home"]["id"],
                    "away_id": fixture["teams"]["away"]["id"],
                    "date": fixture["fixture"]["date"],
                    "league": name,
                    "source": "api_sports"
                })
        except Exception as e:
            print(f"  [API-Sports] Network error for {name}: {e}")

    return matches


def fetch_from_football_data_org(league_names=None):
    """Fallback: fetch upcoming matches from football-data.org."""
    if FOOTBALL_DATA_ORG_KEY == "YOUR_FREE_API_KEY_HERE":
        return []

    headers = {"X-Auth-Token": FOOTBALL_DATA_ORG_KEY}
    date_from = datetime.now().strftime("%Y-%m-%d")
    date_to = (datetime.now() + timedelta(days=14)).strftime("%Y-%m-%d")
    targets = league_names or LEAGUES

    matches = []
    for name in targets:
        comp_code = FDO_LEAGUES.get(name)
        if not comp_code:
            continue

        url = f"{FOOTBALL_DATA_ORG_URL}/competitions/{comp_code}/matches"
        params = {"dateFrom": date_from, "dateTo": date_to, "status": "SCHEDULED"}

        try:
            res = requests.get(url, headers=headers, params=params)
            if res.status_code != 200:
                continue

            data = res.json()
            for match in data.get("matches", []):
                matches.append({
                    "home_team": match["homeTeam"]["name"],
                    "away_team": match["awayTeam"]["name"],
                    "date": match["utcDate"],
                    "league": name,
                    "source": "football_data_org"  # No team IDs here usually for API-Sports mapping
                })
        except Exception:
            continue

    return matches


def fetch_upcoming_matches(league_names=None):
    print("📡 Trying API-Sports...")
    matches = fetch_from_api_sports(league_names)

    if not matches:
        print("📡 Falling back to football-data.org (free)...")
        matches = fetch_from_football_data_org(league_names)

    return matches


# ---------------------------
# Telegram Formatting
# ---------------------------
def format_prediction_message(match):
    """Format single match prediction message with basic and advanced stats."""
    
    # 1. Basic Prediction (ML Model)
    pred, prob = predict_match_winner(match)
    
    # 2. Advanced Prediction (Heuristics)
    adv = predict_advanced(match)
    
    # Header
    msg = [
        f"⚽ <b>{match['home_team']}</b> vs <b>{match['away_team']}</b>",
        f"🏆 {match.get('league', '')}",
        f"📅 {match['date'][:10]}",
        "",
        f"<b>📊 Winner Prediction:</b> {RESULT_MAPPING[pred]}",
        f"📈 <i>Probabilities:</i> Home {prob[2]:.0%} | Draw {prob[1]:.0%} | Away {prob[0]:.0%}"
    ]
    
    # Advanced Stats Section
    if adv:
        goals_lines = "Under 2.5" if adv['total_goals_exp'] < 2.5 else "Over 2.5"
        bts = "Yes" if adv['likely_bts'] else "No"
        
        msg.extend([
            "",
            "<b>🧠 AI Insights & Props:</b>",
            f"🎯 <b>Goals:</b> {goals_lines} (Exp: {adv['total_goals_exp']:.1f})",
            f"🤝 <b>Both to Score:</b> {bts}",
            f"🟨 <b>Cards:</b> ~{adv['total_cards_exp']:.1f} total",
            f"⏱️ <b>Likely Goal Time:</b> {adv['first_goal_window']} mins"
        ])
    else:
        # If advanced stats failed (e.g. fallback API used), standard msg
        if match.get("source") == "football_data_org":
             msg.append("\n<i>(Advanced stats unavailable on free fallback API)</i>")

    return "\n".join(msg)


async def send_prediction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """General /predict command"""
    await update.message.reply_text("⏳ Analyzing upcoming matches... (this may take a moment)")
    
    upcoming_matches = fetch_upcoming_matches()

    if not upcoming_matches:
        await update.message.reply_text("🚫 No upcoming matches found.")
        return

    # Process sequentially to avoid flooding output
    for match in upcoming_matches[:10]: # Limit to 10 to prevent spam
        msg = format_prediction_message(match)
        await update.message.reply_text(msg, parse_mode="HTML")


async def send_league_prediction(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """League specific command"""
    command = update.message.text.lstrip("/").strip()
    if command not in LEAGUES:
        await update.message.reply_text(f"❌ Unknown league. Try: {', '.join(LEAGUES)}")
        return

    await update.message.reply_text(f"⏳ Analyzing {command}...")
    upcoming_matches = fetch_upcoming_matches(league_names=[command])

    if not upcoming_matches:
        await update.message.reply_text("🚫 No upcoming matches.")
        return

    for match in upcoming_matches:
        msg = format_prediction_message(match)
        await update.message.reply_text(msg, parse_mode="HTML")


def main():
    app = ApplicationBuilder().token(TELEGRAM_BOT_TOKEN).build()
    app.add_handler(CommandHandler("predict", send_prediction))
    for league_name in LEAGUES:
        app.add_handler(CommandHandler(league_name, send_league_prediction))

    print("🤖 Advanced Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()