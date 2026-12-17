# Traffic Accident Analysis and Visualization

## Project Overview

This project analyzes UK road traffic accident data using Python, data science,
machine learning and visualization tools.

It includes data preprocessing, exploratory data analysis, accident severity
analysis, casualty analysis, geographical hotspot detection, interactive maps,
Power BI dashboards and a Flask web application.

## Main Technologies

- Python
- Pandas and NumPy
- Matplotlib and Seaborn
- GeoPandas and Folium
- Scikit-learn and DBSCAN
- Jupyter Notebook
- Power BI
- Flask
- SQLite

## Project Features

1. Accident data analysis and preprocessing.
2. Exploratory data analysis and visualizations.
3. Accident severity and casualty analysis.
4. Time-based and yearly accident analysis.
5. Geographical accident hotspot clustering.
6. Interactive UK hotspot map.
7. Top 20 accident hotspot report.
8. Power BI dashboards.
9. Flask web application.

## Latest Hotspot Updates

- UK boundary embedded in the interactive hotspot map.
- External map tiles disabled to avoid map-provider API key requirements.
- 2,304 hotspot records processed in the latest run.
- Severity-based hotspot colours:
  - Red: Fatal accidents present.
  - Orange: Serious accidents present, when no fatal accidents are present.
  - Yellow: Slight accidents only.
- Popup details include fatal, serious and slight accident counts.
- Top 20 accident hotspots CSV report generated.

Latest hotspot severity totals from the project run:

| Severity | Count |
|---|---:|
| Fatal | 1,707 |
| Serious | 44,261 |
| Slight | 164,408 |
| Total | 210,376 |

These are the totals printed by the latest hotspot script execution.

### Hotspot files

- `reports/hotspots/hotspot_summary.csv`
- `reports/hotspots/accident_hotspot_map.html`
- `reports/hotspots/top_20_accident_hotspots.csv`
- `src/create_hotspot_map.py`
- `src/create_top_hotspots_report.py`

## Jupyter Notebook Documentation

The following notebooks were detected in the project when this README was generated.

### .ipynb_checkpoints/Traffic_Accident_Analysis-checkpoint.ipynb
- Total cells: 315
- Code cells: 315
- Markdown cells: 0

### .ipynb_checkpoints/Untitled-checkpoint.ipynb
- Total cells: 0
- Code cells: 0
- Markdown cells: 0

### Traffic_Accident_Analysis.ipynb
- Total cells: 315
- Code cells: 315
- Markdown cells: 0

### Untitled.ipynb
- Total cells: 0
- Code cells: 0
- Markdown cells: 0


### How to open Jupyter Notebook

```powershell
cd C:\Users\n\Traffic_Accident_Analysis
python -m pip install notebook
python -m notebook
```

Open the required notebook in the Jupyter browser and run the cells in order.

## Power BI Dashboard Documentation

The six dashboard pages completed for this project are:

- 1. Overview
- 2. Time Analysis
- 3. Severity and Casualties
- 4. Weather and Road
- 5. Geography and Hotspots
- 6. Vehicle and Comparative Analysis

Power BI files detected in the project:

No .pbix files were detected. Add your Power BI files to the project before sharing the ZIP.

Open a `.pbix` file using Microsoft Power BI Desktop to explore and interact with its report pages.

## Flask Web Application

The following application files and supporting files were detected:

- `app.py`
- `requirements.txt`
- `static/css/london_theme.css`
- `static/css/london_theme_backup.css`
- `static/css/style.css`
- `static/js/app.js`
- `static/vendor/leaflet/leaflet.css`
- `static/vendor/leaflet/leaflet.js`
- `templates/admin/_navigation.html`
- `templates/admin/_navigation_backup_20261126_144504.html`
- `templates/admin/activity_logs.html`
- `templates/admin/dashboard.html`
- `templates/admin/dashboard_before_admin_navigation_20261126_124349.html`
- `templates/admin/dashboard_before_casualty_vehicle_chart_20261126_152558.html`
- `templates/admin/dashboard_before_charts_20261126_152328.html`
- `templates/admin/dashboard_before_colour_update_20261126_152055.html`
- `templates/admin/dashboard_before_recent_activity_20261126_152821.html`
- `templates/admin/dashboard_before_statistics.html`
- `templates/admin/datasets.html`
- `templates/admin/datasets_before_admin_navigation_20261126_124349.html`
- `templates/admin/datasets_before_validation.html`
- `templates/admin/hotspots.html`
- `templates/admin/reports.html`
- `templates/auth/login.html`
- `templates/auth/login_before_london_redesign.html`
- `templates/dashboard.html`
- `templates/dashboard_before_admin_navigation_20261126_124924.html`
- `templates/dashboard_before_authority_filter_backup.html`
- `templates/dashboard_before_casualty_vehicle_charts_20261126_154947.html`
- `templates/dashboard_before_colour_theme_20261126_162408.html`
- `templates/dashboard_before_environment_charts_backup.html`
- `templates/dashboard_before_geography_20261126_160139.html`
- `templates/dashboard_before_hourly_chart_backup.html`
- `templates/dashboard_before_severity_charts_20261126_163627.html`
- `templates/dashboard_before_top_navigation_20261126_162138.html`
- `templates/dashboard_before_user_filters_backup.html`
- `templates/dashboard_before_user_module_navigation_20261126_161014.html`
- `templates/dashboard_before_user_reports_20261126_161355.html`
- `templates/index.html`
- `templates/user/dashboard.html`
- `templates/user/dashboard_before_beautiful_redesign_20261126_170238.html`
- `templates/user/dashboard_before_navigation_backup.html`

### Run the Flask application

```powershell
cd C:\Users\n\Traffic_Accident_Analysis
python -m pip install -r requirements.txt
$env:FLASK_SECRET_KEY="local-development-secret-key"
python app.py
```

If the application starts successfully, open:

http://127.0.0.1:5000

## Project Folder Structure

The ZIP preserves the existing project folder structure, including available:

- `data/` - datasets and supporting geographical data
- `notebooks/` - Jupyter notebooks
- `src/` - Python source code
- `reports/` - analysis outputs, figures and hotspot reports
- `templates/` - Flask HTML templates
- `static/` - Flask CSS, JavaScript and static assets
- Power BI `.pbix` files
- Project documentation and configuration files

## Reproduction of Hotspot Outputs

Run these commands from the project root:

```powershell
python .\src\create_hotspot_map.py
python .\src\create_top_hotspots_report.py
```

## Notes

- The ZIP excludes virtual environments, Git history, Python cache folders and Jupyter checkpoint folders.
- Dataset files and Power BI files are included when present in the project.
- The interactive map uses an embedded UK boundary and does not use external map tiles.
- Install the dependencies listed in `requirements.txt` before running the application.

## Project Author

Developed by P. Naresh  
Saveetha University, Chennai
