# UK Traffic Accident Analysis System

## Project Overview
A single Flask application for UK road accident analysis, visualization,
geographical hotspot exploration, reporting, and accident severity classification.

## Integrated Modules
1. Accident Overview
2. Historical Analysis
3. Environmental and Road Analysis
4. Severity and Vehicle Analysis
5. Geographical Analysis
6. Reports
7. UK Accident Severity Classifier

## Severity Classifier
- Model: Random Forest Pipeline
- Dataset: UK STATS19 accident records, 2023-2025
- Training records: 205,185
- Testing records: 101,525
- Input features: 12
- Output classes: Fatal, Serious, Slight

## Model Evaluation
- Accuracy: 55.38%
- Balanced accuracy: 44.77%
- Macro F1-score: 35.87%
- Fatal-class precision: approximately 4%

The classifier is educational. It classifies recorded accident severity
from collision context. It is not a guaranteed pre-crash prediction or
a safety-critical decision tool.

## Application Architecture
- Backend: Python and Flask
- Database: SQLite
- Data processing: Pandas
- Machine learning: Scikit-learn
- Visualization: Plotly
- Frontend: HTML, CSS, JavaScript

## Important Files
- app.py
- templates/dashboard.html
- templates/accident_severity.html
- models/uk_accident_severity/uk_accident_severity_model.joblib
- data/processed/accidents_processed.csv
- database/traffic_accidents.db

## Automated Verification
- Flask syntax check: Passed
- Classifier GET and POST tests: Passed
- Existing project tests: 34 passed
- Route audit: Passed
- Login protection audit: Passed
- Role access audit: Passed
- Model loading test: Passed
- Prediction probability validation: Passed
- Dashboard navigation check: Passed

## Run the Application
Set the Flask secret key and start the application:

PowerShell:
$env:FLASK_SECRET_KEY = "your-local-secret-key"
py -3.13 app.py

Open:
http://127.0.0.1:5000/login

## Manual Testing
Log in, open the dashboard, select Severity Classifier,
enter the 12 input values, and submit the form.
Verify the predicted class and three class probabilities.
