import pandas as pd
from pathlib import Path

project = Path.cwd()

input_file = project / "reports" / "hotspots" / "hotspot_summary.csv"
output_file = project / "reports" / "hotspots" / "top_20_accident_hotspots.csv"

df = pd.read_csv(input_file)

required = ["accident_count"]
missing = [col for col in required if col not in df.columns]

if missing:
    raise ValueError(f"Missing required columns: {missing}")

df["accident_count"] = pd.to_numeric(
    df["accident_count"], errors="coerce"
).fillna(0)

top20 = df.sort_values(
    "accident_count", ascending=False
).head(20).copy()

top20.insert(0, "Rank", range(1, len(top20) + 1))

top20.to_csv(output_file, index=False)

print("=" * 55)
print("TOP 20 ACCIDENT HOTSPOTS")
print("=" * 55)

columns = [
    col for col in [
        "Rank", "cluster_id", "accident_count",
        "fatal_accidents", "serious_accidents",
        "slight_accidents", "latitude", "longitude"
    ]
    if col in top20.columns
]

print(top20[columns].to_string(index=False))
print("\nReport saved:", output_file)
