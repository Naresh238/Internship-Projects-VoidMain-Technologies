import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.cluster import DBSCAN

DATABASE = "database/traffic_accidents.db"
OUTPUT_DIR = Path("reports/hotspots")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("Loading accident coordinates...", flush=True)

with sqlite3.connect(DATABASE) as connection:
    df = pd.read_sql_query(
        """
        SELECT
            collision_index,
            collision_year,
            latitude,
            longitude,
            collision_severity,
            date,
            local_authority_ons_district
        FROM accidents
        WHERE latitude BETWEEN -90 AND 90
          AND longitude BETWEEN -180 AND 180
          AND latitude IS NOT NULL
          AND longitude IS NOT NULL
        """,
        connection
    )

df = df.drop_duplicates(subset=["collision_index"]).copy()

if df.empty:
    raise SystemExit("No valid coordinates found.")

print(f"Valid accident locations: {len(df):,}", flush=True)

coordinates = np.radians(
    df[["latitude", "longitude"]].to_numpy(dtype=np.float64)
)

earth_radius_km = 6371.0088
radius_km = 0.5

print("Running DBSCAN. This may take some time...", flush=True)

model = DBSCAN(
    eps=radius_km / earth_radius_km,
    min_samples=10,
    algorithm="ball_tree",
    metric="haversine",
    n_jobs=-1
)

df["cluster_id"] = model.fit_predict(coordinates)

df["location_type"] = np.where(
    df["cluster_id"] == -1,
    "Noise",
    "Hotspot"
)

df.to_csv(
    OUTPUT_DIR / "accident_hotspots.csv",
    index=False
)

hotspots = (
    df[df["cluster_id"] != -1]
    .groupby("cluster_id")
    .agg(
        accident_count=("collision_index", "nunique"),
        latitude=("latitude", "mean"),
        longitude=("longitude", "mean"),
        fatal_accidents=("collision_severity", lambda x: (x == 1).sum()),
        serious_accidents=("collision_severity", lambda x: (x == 2).sum()),
        slight_accidents=("collision_severity", lambda x: (x == 3).sum()),
        first_year=("collision_year", "min"),
        last_year=("collision_year", "max")
    )
    .reset_index()
    .sort_values("accident_count", ascending=False)
)

hotspots.to_csv(
    OUTPUT_DIR / "hotspot_summary.csv",
    index=False
)

print("\nDBSCAN analysis completed.")
print(f"Valid accidents: {len(df):,}")
print(f"Hotspot clusters: {len(hotspots):,}")
print(f"Noise locations: {(df['cluster_id'] == -1).sum():,}")
print("\nTop 10 hotspots:")
print(hotspots.head(10).to_string(index=False))
