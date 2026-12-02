from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app
from database.models import db, Location, WeatherRecord
from database.init_db import initialize_database

PROJECT_ROOT = Path(__file__).resolve().parents[2]
CSV_PATH = PROJECT_ROOT / "data" / "processed" / "weather_cleaned.csv"

def import_weather_data():
    initialize_database(app)

    df = pd.read_csv(CSV_PATH)
    df["date"] = pd.to_datetime(df["date"], errors="coerce").dt.date

    with app.app_context():
        inserted = 0
        updated = 0

        for _, row in df.iterrows():
            if pd.isna(row["date"]) or pd.isna(row["City"]):
                continue

            city = str(row["City"]).strip()

            location = Location.query.filter_by(city_name=city).first()

            if location is None:
                location = Location(city_name=city)
                db.session.add(location)
                db.session.flush()

            record = WeatherRecord.query.filter_by(
                location_id=location.id,
                observation_date=row["date"]
            ).first()

            values = {
                "average_temperature": float(row["temperature_mean"]),
                "maximum_temperature": float(row["temperature_max"]),
                "minimum_temperature": float(row["temperature_min"]),
                "rainfall": float(row["rainfall"]),
                "source": str(row["Source"])
            }

            if record is None:
                record = WeatherRecord(
                    location_id=location.id,
                    observation_date=row["date"],
                    **values
                )
                db.session.add(record)
                inserted += 1
            else:
                for key, value in values.items():
                    setattr(record, key, value)
                updated += 1

        db.session.commit()

        print("WEATHER DATA IMPORT COMPLETED")
        print("Inserted records:", inserted)
        print("Updated records:", updated)
        print("Total weather records:", WeatherRecord.query.count())
        print("Total locations:", Location.query.count())

        for location in Location.query.order_by(Location.city_name).all():
            print(location.city_name, ":", len(location.weather_records), "records")

if __name__ == "__main__":
    import_weather_data()
