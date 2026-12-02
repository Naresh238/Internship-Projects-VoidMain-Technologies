from pathlib import Path
import pandas as pd

def load_weather_dataset():
    dataset_path = Path(__file__).resolve().parents[2] / "data" / "processed" / "weather_cleaned.csv"

    if not dataset_path.exists():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    df = pd.read_csv(dataset_path)
    df.columns = df.columns.str.strip()
    return df
