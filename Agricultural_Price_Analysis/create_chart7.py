import pandas as pd
import numpy as np
import os

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

output = os.path.join(os.path.expanduser("~"), "Desktop", "Dashboard4_CSV")
os.makedirs(output, exist_ok=True)

df = pd.read_csv("data/raw/agricultural_prices_historical_monthly.csv")

df["Date"] = pd.to_datetime(df["Arrival_Date"], errors="coerce")
df["Modal_Price"] = pd.to_numeric(df["Modal_Price"], errors="coerce")

df = df.dropna(subset=["Date", "Modal_Price", "Commodity"])
df = df[df["Modal_Price"] > 0].copy()

df["Year"] = df["Date"].dt.year
df["Month"] = df["Date"].dt.month

numeric = ["Year", "Month", "Arrivals_Qtl", "Min_Price", "Max_Price"]

for col in numeric:
    if col not in df.columns:
        df[col] = np.nan
    df[col] = pd.to_numeric(df[col], errors="coerce")

categorical = ["State", "District", "Market", "Commodity"]

for col in categorical:
    df[col] = df[col].fillna("Unknown").astype(str).str.strip()

df = df[df["Commodity"] != "Unknown"].copy()
df = df.sort_values("Date").reset_index(drop=True)

split = int(len(df) * 0.80)
train = df.iloc[:split].copy()
test = df.iloc[split:].copy()

if len(train) < 2 or len(test) < 2:
    raise ValueError("Insufficient data for model training and testing.")

features = numeric + categorical

preprocessor = ColumnTransformer([
    ("num", Pipeline([
        ("imputer", SimpleImputer(strategy="median"))
    ]), numeric),
    ("cat", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore"))
    ]), categorical)
])

model = Pipeline([
    ("prep", preprocessor),
    ("rf", RandomForestRegressor(
        n_estimators=100,
        random_state=42,
        n_jobs=-1
    ))
])

model.fit(train[features], train["Modal_Price"])

test["Actual_Price"] = test["Modal_Price"]
test["Predicted_Price"] = model.predict(test[features])

results = []

for commodity, group in test.groupby("Commodity"):
    actual = group["Actual_Price"]
    predicted = group["Predicted_Price"]

    results.append({
        "Commodity": commodity,
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
        "R2": r2_score(actual, predicted) if len(group) >= 2 else np.nan,
        "Prediction_Count": len(group)
    })

result = pd.DataFrame(results)
result = result.sort_values("MAE", ascending=True)

result.to_csv(
    os.path.join(output, "commodity_predictions.csv"),
    index=False
)

print("Chart 7 CSV created successfully!")
print(result.head(10).to_string(index=False))
print("Total commodities:", len(result))
