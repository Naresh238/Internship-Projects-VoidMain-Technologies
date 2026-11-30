import pandas as pd
import numpy as np
import os

from sklearn.compose import ColumnTransformer
from sklearn.preprocessing import OneHotEncoder
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

source = "data/raw/agricultural_prices_historical_monthly.csv"
output = os.path.join(os.path.expanduser("~"), "Desktop", "Dashboard4_CSV")
os.makedirs(output, exist_ok=True)

df = pd.read_csv(source)

required = ["Arrival_Date", "Modal_Price", "Commodity", "Market", "State", "District"]
missing = [c for c in required if c not in df.columns]

if missing:
    raise ValueError("Missing columns: " + str(missing))

df["Date"] = pd.to_datetime(df["Arrival_Date"], errors="coerce")
df["Modal_Price"] = pd.to_numeric(df["Modal_Price"], errors="coerce")

df = df.dropna(subset=["Date", "Modal_Price"])
df = df[df["Modal_Price"] > 0].sort_values("Date").reset_index(drop=True)

print("Valid records:", len(df))

if len(df) < 20:
    raise ValueError("Your dataset has fewer than 20 valid Date and Modal_Price records. Check the source CSV.")

df["Year"] = df["Date"].dt.year
df["Month"] = df["Date"].dt.month

numeric = ["Year", "Month", "Arrivals_Qtl", "Min_Price", "Max_Price"]

for c in numeric:
    if c not in df.columns:
        df[c] = np.nan
    df[c] = pd.to_numeric(df[c], errors="coerce")

categorical = ["State", "District", "Market", "Commodity"]

for c in categorical:
    df[c] = df[c].fillna("Unknown").astype(str)

features = numeric + categorical

split = int(len(df) * 0.80)
train = df.iloc[:split].copy()
test = df.iloc[split:].copy()

if len(test) < 2:
    raise ValueError("Not enough test records.")

preprocessor = ColumnTransformer([
    ("numbers", Pipeline([
        ("imputer", SimpleImputer(strategy="median"))
    ]), numeric),
    ("categories", Pipeline([
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("encoder", OneHotEncoder(handle_unknown="ignore"))
    ]), categorical)
])

model = Pipeline([
    ("preprocess", preprocessor),
    ("model", RandomForestRegressor(
        n_estimators=100,
        random_state=42,
        n_jobs=-1
    ))
])

model.fit(train[features], train["Modal_Price"])

test["Actual_Price"] = test["Modal_Price"]
test["Predicted_Price"] = model.predict(test[features])

# CHART 2
chart2 = test.groupby(
    test["Date"].dt.to_period("M")
).agg(
    Actual_Price=("Actual_Price", "mean"),
    Predicted_Price=("Predicted_Price", "mean")
).reset_index()

chart2["Date"] = chart2["Date"].dt.to_timestamp()
chart2.to_csv(os.path.join(output, "chart2_price_trend.csv"), index=False)

# CHART 7
def calculate_metrics(group):
    actual = group["Actual_Price"]
    predicted = group["Predicted_Price"]

    return pd.Series({
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
        "R2": r2_score(actual, predicted) if len(group) >= 2 else np.nan,
        "Prediction_Count": len(group)
    })

commodity = test.groupby("Commodity").apply(
    calculate_metrics, include_groups=False
).reset_index()

commodity.to_csv(os.path.join(output, "commodity_predictions.csv"), index=False)

# CHART 8
market = test.groupby("Market").apply(
    calculate_metrics, include_groups=False
).reset_index()

market.to_csv(os.path.join(output, "market_predictions.csv"), index=False)

print("\nSUCCESS! Dashboard 4 CSV files created.")
print("Chart 2 records:", len(chart2))
print("Chart 7 records:", len(commodity))
print("Chart 8 records:", len(market))
print("Folder:", output)
