from pathlib import Path
import sys
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app import app
from database.models import db, Location, MLModel

ROOT = Path(__file__).resolve().parents[2]
MODEL_DIR = ROOT / "models"
METRICS_PATH = ROOT / "results" / "corrected_final_test_metrics.csv"

def register_models():
    metrics = pd.read_csv(METRICS_PATH)

    with app.app_context():
        for _, row in metrics.iterrows():
            horizon = int(row["Forecast_Day"])
            model_path = MODEL_DIR / f"corrected_temperature_forecast_day_{horizon}.pkl"

            if not model_path.exists():
                print("Missing:", model_path)
                continue

            existing = MLModel.query.filter_by(
                model_name=str(row["Selected_Model"]),
                forecast_horizon=horizon,
                location_id=None
            ).first()

            if existing is None:
                existing = MLModel(
                    model_name=str(row["Selected_Model"]),
                    forecast_horizon=horizon,
                    model_path=str(model_path),
                    evaluation_rmse=float(row["RMSE"]),
                    status="Available"
                )
                db.session.add(existing)
            else:
                existing.model_path = str(model_path)
                existing.evaluation_rmse = float(row["RMSE"])
                existing.status = "Available"

        db.session.commit()

        print("MODEL REGISTRATION COMPLETED")
        for model in MLModel.query.order_by(MLModel.forecast_horizon).all():
            print(
                model.model_name,
                "Day:", model.forecast_horizon,
                "RMSE:", model.evaluation_rmse
            )

if __name__ == "__main__":
    register_models()
