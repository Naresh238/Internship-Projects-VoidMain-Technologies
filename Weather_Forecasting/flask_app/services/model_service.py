from pathlib import Path
import joblib

def load_forecast_models():
    models_dir = Path(__file__).resolve().parents[2] / "models"
    loaded_models = {}

    for horizon in range(1, 8):
        model_path = models_dir / f"corrected_temperature_forecast_day_{horizon}.pkl"

        if model_path.exists():
            loaded_models[horizon] = joblib.load(model_path)

    return loaded_models
