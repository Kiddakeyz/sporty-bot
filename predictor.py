import pandas as pd
import joblib
from datetime import datetime

# Load trained model
model = joblib.load("football_model.pkl")

def prepare_match_features(match):
    """
    match: dict containing upcoming match info, example:
    {
        "home_team": "Team A",
        "away_team": "Team B",
        "home_goals_avg": 1.8,
        "away_goals_avg": 1.2,
        "goal_diff_avg": 0.6,
        "home_fatigue": 3,
        "away_fatigue": 4
    }
    """
    df = pd.DataFrame([match])
    return df

def predict_match(match):
    X_live = prepare_match_features(match)
    pred = model.predict(X_live)[0]        # 0=away, 1=draw, 2=home
    prob = model.predict_proba(X_live)[0]  # probability for each outcome
    return pred, prob

# Example usage
if __name__ == "__main__":
    upcoming_match = {
        "home_team": "Arsenal",
        "away_team": "Liverpool",
        "home_goals_avg": 1.8,
        "away_goals_avg": 1.4,
        "goal_diff_avg": 0.4,
        "home_fatigue": 3,
        "away_fatigue": 4
    }

    pred, prob = predict_match(upcoming_match)

    mapping = {0: "Away Win", 1: "Draw", 2: "Home Win"}
    print(f"Prediction: {mapping[pred]}")
    print(f"Probability: Home {prob[2]:.2f}, Draw {prob[1]:.2f}, Away {prob[0]:.2f}")