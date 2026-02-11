import pandas as pd
from sklearn.model_selection import train_test_split
from xgboost import XGBClassifier
from sklearn.metrics import accuracy_score
import joblib

# Load dataset
df = pd.read_csv("football_dataset.csv")

# Features and target
features = ["home_goals_avg", "away_goals_avg", "goal_diff_avg", "home_fatigue", "away_fatigue"]
X = df[features]
y = df["result"]

# Split into training and test sets
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# Initialize model
model = XGBClassifier(
    objective="multi:softprob",
    num_class=3,
    eval_metric="mlogloss",
    use_label_encoder=False,
    n_estimators=200,
    learning_rate=0.1,
    max_depth=4
)

# Train model
model.fit(X_train, y_train)

# Test model
y_pred = model.predict(X_test)
acc = accuracy_score(y_test, y_pred)
print(f"✅ Model trained. Test accuracy: {acc:.2%}")

# Save model
joblib.dump(model, "football_model.pkl")
print("✅ Saved trained model as football_model.pkl")