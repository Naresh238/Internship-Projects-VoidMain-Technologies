import pandas as pd
import geopandas as gpd
import folium
from pathlib import Path

project = Path(__file__).resolve().parent.parent

hotspot_file = project / "reports" / "hotspots" / "hotspot_summary.csv"
boundary_file = project / "data" / "boundaries" / "countries.geojson"
output_file = project / "reports" / "hotspots" / "accident_hotspot_map.html"

print("Loading hotspot data...")
df = pd.read_csv(hotspot_file)

print("Available columns:", df.columns.tolist())

world = gpd.read_file(boundary_file)
uk = world[world["ADMIN"] == "United Kingdom"].to_crs(epsg=4326)

if uk.empty:
    raise ValueError("United Kingdom boundary not found.")

m = folium.Map(
    location=[54.5, -3.0],
    zoom_start=6,
    tiles=None,
    control_scale=True
)

folium.GeoJson(
    uk.to_json(),
    name="United Kingdom Boundary",
    style_function=lambda feature: {
        "fillColor": "#DDEEFF",
        "color": "#003366",
        "weight": 3,
        "fillOpacity": 0.35
    }
).add_to(m)

fatal_total = 0
serious_total = 0
slight_total = 0
mapped = 0

for _, row in df.iterrows():

    lat = row.get("latitude", row.get("Latitude"))
    lon = row.get("longitude", row.get("Longitude"))

    if pd.isna(lat) or pd.isna(lon):
        continue

    fatal = int(row.get("fatal_accidents", 0) or 0)
    serious = int(row.get("serious_accidents", 0) or 0)
    slight = int(row.get("slight_accidents", 0) or 0)

    if fatal > 0:
        color = "red"
        severity = "Fatal"
    elif serious > 0:
        color = "orange"
        severity = "Serious"
    else:
        color = "yellow"
        severity = "Slight"

    popup = folium.Popup(
        f"<b>Accident Hotspot</b><br>"
        f"Cluster ID: {row.get('cluster_id', 'N/A')}<br>"
        f"Severity category: {severity}<br>"
        f"Fatal accidents: {fatal}<br>"
        f"Serious accidents: {serious}<br>"
        f"Slight accidents: {slight}",
        max_width=300
    )

    folium.CircleMarker(
        location=[float(lat), float(lon)],
        radius=6,
        color=color,
        weight=1,
        fill=True,
        fill_color=color,
        fill_opacity=0.75,
        popup=popup,
        tooltip=f"{severity} hotspot"
    ).add_to(m)

    fatal_total += fatal
    serious_total += serious
    slight_total += slight
    mapped += 1

bounds = uk.total_bounds

m.fit_bounds([
    [bounds[1], bounds[0]],
    [bounds[3], bounds[2]]
])

legend = """
<div style="
position: fixed;
bottom: 35px;
left: 35px;
width: 210px;
background: white;
border: 2px solid #555;
z-index: 9999;
padding: 12px;
font-size: 14px;
border-radius: 8px;">
<b>ACCIDENT SEVERITY</b><br><br>
<span style="color:red;">●</span> Fatal accidents<br>
<span style="color:orange;">●</span> Serious accidents<br>
<span style="color:#D6A800;">●</span> Slight accidents<br>
</div>
"""

m.get_root().html.add_child(folium.Element(legend))

folium.LayerControl().add_to(m)
m.save(output_file)

print("\nMAP SUCCESSFULLY CREATED")
print("Mapped hotspots:", mapped)
print("Fatal accidents:", fatal_total)
print("Serious accidents:", serious_total)
print("Slight accidents:", slight_total)
print("Output:", output_file)
