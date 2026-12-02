# Weather Data Analysis and Temperature Forecasting

## Project Overview
This project analyzes historical weather data for five Indian cities and
develops machine learning models to forecast mean temperature for seven days.

## Cities
- Bengaluru
- Chennai
- Delhi
- Hyderabad
- Mumbai

## Dataset
Source: Open-Meteo historical weather data.

Historical period: 2015-01-01 to 2024-12-31.

## Technologies
- Python
- Pandas
- NumPy
- Matplotlib
- Seaborn
- Scikit-learn
- XGBoost
- Flask
- Tableau Public
- Jupyter Notebook

## Machine Learning
- Linear Regression
- Random Forest
- XGBoost

Seven forecasting models are trained, one for each forecast horizon.

## Application
The Flask application provides city-wise temperature predictions,
forecast dates, summary information and CSV downloads.

## Run Flask Application

1. From the project root, activate: .\.venv\Scripts\Activate.ps1
2. Change directory: cd flask_app
3. Run: waitress-serve --listen=127.0.0.1:5000 app:app
4. Open: http://127.0.0.1:5000

## Tableau
Use the CSV files inside the tableau folder to create interactive dashboards.

## Important Limitation
The current forecast demonstration uses historical data ending on
2024-12-31 and produces forecasts for January 1-7, 2025.
It is not a live weather forecast. The Flask application has been tested locally using Waitress. Public production deployment has not yet been completed.

## Project Structure
- data: raw and cleaned datasets
- notebooks: Jupyter notebooks
- models: trained machine learning models
- results: model evaluation and forecasts
- visualizations: exploratory charts
- flask_app: web application
- tableau: dashboard datasets and supporting charts

## Data Source Attribution
Open-Meteo: https://open-meteo.com/
