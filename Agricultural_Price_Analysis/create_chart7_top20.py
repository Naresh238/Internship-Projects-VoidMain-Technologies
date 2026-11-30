import pandas as pd
from pathlib import Path

folder = Path(r"C:\Users\n\Desktop\Dashboard4_CSV")

source = folder / "chart7_commodity_performance.csv"

if not source.exists():
    source = folder / "commodity_predictions.csv"

if not source.exists():
    raise FileNotFoundError("Chart 7 source CSV was not found.")

df = pd.read_csv(source)

df["MAE"] = pd.to_numeric(df["MAE"], errors="coerce")
df = df.dropna(subset=["Commodity", "MAE"])

df = df.groupby("Commodity", as_index=False).agg(
    MAE=("MAE", "mean")
)

df = df.sort_values("MAE", ascending=False).head(20)
df["MAE"] = df["MAE"].round(2)

destination = folder / "chart7_top20_tableau.csv"
df.to_csv(destination, index=False)

print("SUCCESS")
print("Rows:", len(df))
print("Columns:", list(df.columns))
print("File:", destination)
print(df.to_string(index=False))
