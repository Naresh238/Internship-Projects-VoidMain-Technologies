import pandas as pd
from pathlib import Path

folder = Path.home() / "Desktop" / "Dashboard4_CSV"
source = folder / "commodity_predictions.csv"

df = pd.read_csv(source)

df["Commodity"] = df["Commodity"].astype(str).str.strip()
df["MAE"] = pd.to_numeric(df["MAE"], errors="coerce")
df["Prediction_Count"] = pd.to_numeric(
    df["Prediction_Count"], errors="coerce"
)

df = df.dropna(subset=["Commodity", "MAE", "Prediction_Count"])
df = df[df["Commodity"] != ""]

df["Commodity_Key"] = df["Commodity"].str.upper().str.strip()

result = df.groupby("Commodity_Key").apply(
    lambda g: pd.Series({
        "Commodity": g["Commodity"].iloc[0].title(),
        "MAE": (
            (g["MAE"] * g["Prediction_Count"]).sum()
            / g["Prediction_Count"].sum()
        ),
        "Prediction_Count": g["Prediction_Count"].sum()
    }),
    include_groups=False
).reset_index(drop=True)

result = result[result["Prediction_Count"] >= 5]
result = result.sort_values("MAE", ascending=False).head(20)

result["MAE"] = result["MAE"].round(2)

destination = folder / "chart7_final.csv"
result.to_csv(destination, index=False)

print("CHART 7 CREATED SUCCESSFULLY")
print("Total commodities:", len(result))
print(result.to_string(index=False))
print("Saved:", destination)
