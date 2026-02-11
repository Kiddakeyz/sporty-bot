import json
import pandas as pd
from datetime import datetime

# Load raw matches
with open("raw_matches.json", "r") as f:
    raw_matches = json.load(f)

matches_data = []

# Keep track of last match date per team for fatigue
last_match_date = {}

def get_days_since_last(team, match_date):
    if team not in last_match_date:
        last_match_date[team] = match_date
        return 7  # default if first match
    delta = (match_date - last_match_date[team]).days
    last_match_date[team] = match_date
    return delta

for match in raw_matches:
    try:
        fixture = match["fixture"]
        teams = match["teams"]
        goals = match["goals"]

        date_str = fixture["date"]

        # FIX: Normalize ISO string for Python
        date_str_fixed = date_str
        if len(date_str) >= 6 and date_str[-3] == ':' and date_str[-2].isdigit() and date_str[-1].isdigit() == False:
            # e.g., '+00:0' → '+00:00'
            date_str_fixed = date_str[:-1] + '0'
        match_date = datetime.fromisoformat(date_str_fixed.rstrip('Z'))

        home_team = teams["home"]["name"]
        away_team = teams["away"]["name"]

        # Basic features
        home_goals = goals["home"] if goals["home"] is not None else 0
        away_goals = goals["away"] if goals["away"] is not None else 0

        # Fatigue
        home_fatigue = get_days_since_last(home_team, match_date)
        away_fatigue = get_days_since_last(away_team, match_date)

        # Result label
        if home_goals > away_goals:
            result = 2  # Home win
        elif home_goals < away_goals:
            result = 0  # Away win
        else:
            result = 1  # Draw

        match_row = {
            "date": match_date,
            "home_team": home_team,
            "away_team": away_team,
            "home_goals": home_goals,
            "away_goals": away_goals,
            "home_fatigue": home_fatigue,
            "away_fatigue": away_fatigue,
            "goal_diff": home_goals - away_goals,
            "result": result
        }

        matches_data.append(match_row)

    except Exception as e:
        print("Skipped a match:", e)
        continue

# Build dataframe
df = pd.DataFrame(matches_data)

# Calculate rolling averages (last 5 games) per team
def add_team_rolling(df, team_col, goal_col, new_col):
    df[new_col] = 0.0  # float to hold rolling averages
    teams = df[team_col].unique()
    for team in teams:
        team_matches = df[df[team_col] == team]
        rolling = team_matches[goal_col].rolling(5, min_periods=1).mean()
        df.loc[team_matches.index, new_col] = rolling
    return df

df = add_team_rolling(df, "home_team", "home_goals", "home_goals_avg")
df = add_team_rolling(df, "away_team", "away_goals", "away_goals_avg")

# Optional: rolling goal difference average
df["goal_diff_avg"] = df["goal_diff"].rolling(5, min_periods=1).mean()

# Save to CSV
df.to_csv("football_dataset.csv", index=False)
print(f"✅ Saved {len(df)} matches to football_dataset.csv")