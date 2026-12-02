
from pathlib import Path
import joblib
import pandas as pd
from flask import Flask, render_template, request, make_response

app = Flask(__name__)

BASE_DIR = Path(__file__).resolve().parent
PROJECT_DIR = BASE_DIR.parent
MODEL_DIR = PROJECT_DIR / "models"

CITIES = ["Bengaluru", "Chennai", "Delhi", "Hyderabad", "Mumbai"]

FEATURE_COLUMNS = [
    "City", "Year", "Month", "Day", "DayOfYear", "DayOfWeek",
    "Month_Sin", "Month_Cos", "DayOfYear_Sin", "DayOfYear_Cos",
    "Temp_Lag_1", "Temp_Lag_2", "Temp_Lag_3", "Temp_Lag_7",
    "Temp_Rolling_3", "Temp_Rolling_7", "Rainfall_Lag_1", "Rainfall_Lag_7"
]

MODELS = {
    horizon: joblib.load(
        MODEL_DIR / f"corrected_temperature_forecast_day_{horizon}.pkl"
    )
    for horizon in range(1, 8)
}

LATEST_INPUTS = pd.read_csv(BASE_DIR / "latest_city_inputs.csv")
HISTORICAL_DATA = pd.read_csv(
    PROJECT_DIR / "data" / "processed" / "weather_cleaned.csv"
)

HISTORICAL_DATA["date"] = pd.to_datetime(HISTORICAL_DATA["date"])

def calculate_forecast_summary(forecast):
    temperatures = [item["temperature"] for item in forecast]

    return {
        "average": round(sum(temperatures) / len(temperatures), 2),
        "maximum": round(max(temperatures), 2),
        "minimum": round(min(temperatures), 2),
        "days": len(temperatures)
    }


@app.route("/download", methods=["POST"])
def download_forecast():
    city = request.form.get("city", "").strip()

    if city not in CITIES:
        return "Invalid city", 400

    city_rows = LATEST_INPUTS[LATEST_INPUTS["City"] == city]
    history_rows = HISTORICAL_DATA[HISTORICAL_DATA["City"] == city]

    if city_rows.empty or history_rows.empty:
        return "Forecast input data unavailable", 404

    input_data = city_rows[FEATURE_COLUMNS]
    last_date = history_rows["date"].max()

    records = []

    for horizon in range(1, 8):
        prediction = MODELS[horizon].predict(input_data)[0]

        records.append({
            "City": city,
            "Forecast_Day": horizon,
            "Forecast_Date": (
                last_date + pd.Timedelta(days=horizon)
            ).strftime("%Y-%m-%d"),
            "Predicted_Temperature_C": round(float(prediction), 2)
        })

    output = pd.DataFrame(records).to_csv(index=False)

    response = make_response(output)
    response.headers["Content-Type"] = "text/csv"
    response.headers["Content-Disposition"] = (
        f"attachment; filename={city.lower()}_weather_forecast.csv"
    )

    return response

@app.route("/", methods=["GET", "POST"])

def home():
    forecast = None
    error = None
    summary = None
    selected_city = ""

    if request.method == "POST":
        selected_city = request.form.get("city", "").strip()

        if selected_city not in CITIES:
            error = "Please select a supported city."
        else:
            city_rows = LATEST_INPUTS[
                LATEST_INPUTS["City"] == selected_city
            ]

            history_rows = HISTORICAL_DATA[
                HISTORICAL_DATA["City"] == selected_city
            ]

            if city_rows.empty or history_rows.empty:
                error = "Historical input data is unavailable."
            else:
                input_data = city_rows[FEATURE_COLUMNS]
                last_date = history_rows["date"].max()

                forecast = []

                for horizon in range(1, 8):
                    prediction = MODELS[horizon].predict(input_data)[0]
                    forecast_date = last_date + pd.Timedelta(days=horizon)

                    forecast.append({
                        "day": horizon,
                        "date": forecast_date.strftime("%d-%m-%Y"),
                        "temperature": round(float(prediction), 2)
                    })

                summary = calculate_forecast_summary(forecast)

    chart_labels = [
        item["date"] for item in forecast
    ] if forecast else []

    chart_values = [
        item["temperature"] for item in forecast
    ] if forecast else []

    return render_template(
        "index.html",
        cities=CITIES,
        forecast=forecast,
        error=error,
        summary=summary,
        selected_city=selected_city,
        chart_labels=chart_labels,
        chart_values=chart_values
    )



@app.route("/health", methods=["GET"])
def health():
    return {
        "status": "healthy",
        "application": "Weather Forecasting System",
        "loaded_models": len(MODELS),
        "supported_cities": CITIES
    }, 200


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False, use_reloader=False)
