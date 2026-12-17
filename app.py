from datetime import datetime

import csv
import io
import os
import sqlite3
from functools import wraps

import pandas as pd
import joblib
import plotly.express as px

from flask import (
    Flask,
    render_template,
    request,
    redirect,
    url_for,
    session,
    flash,
    abort,
    render_template_string,
    send_from_directory,
    send_file
)

from markupsafe import Markup
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename


# --------------------------------
# APPLICATION CONFIGURATION
# --------------------------------

app = Flask(__name__)

app.secret_key = os.environ.get("FLASK_SECRET_KEY")

if not app.secret_key:
    raise RuntimeError(
        "Set the FLASK_SECRET_KEY environment variable before starting Flask."
    )

# Database path:
# Local development uses the project database.
# Render can use a persistent disk through DATABASE_PATH.
DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join("database", "traffic_accidents.db")
)

os.makedirs(os.path.dirname(os.path.abspath(DATABASE)), exist_ok=True)

POWERBI_EXPORT_FOLDER = os.path.join("exports", "powerbi")
PROCESSED_DATA_FOLDER = os.path.join("data", "processed")
UPLOAD_FOLDER = "uploads"

DATASET_FOLDERS = {
    "Processed Notebook Datasets": PROCESSED_DATA_FOLDER,
    "Power BI Exports": POWERBI_EXPORT_FOLDER,
    "Uploaded Datasets": UPLOAD_FOLDER
}

os.makedirs(POWERBI_EXPORT_FOLDER, exist_ok=True)
os.makedirs(PROCESSED_DATA_FOLDER, exist_ok=True)
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024


# --------------------------------
# DATABASE CONNECTION
# --------------------------------

def get_database_connection():
    connection = sqlite3.connect(DATABASE, timeout=30)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA busy_timeout = 30000")
    return connection
# --------------------------------
# AUTHENTICATION DATABASE
# --------------------------------

def initialize_auth_database():

    connection = get_database_connection()

    try:

        connection.execute("""
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL CHECK(role IN ('admin', 'user'))
            )
        """)

        connection.commit()

    finally:
        connection.close()


initialize_auth_database()


# --------------------------------
# ADMIN ACTIVITY LOGGING
# --------------------------------

def initialize_activity_logs():

    connection = get_database_connection()

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                username TEXT NOT NULL,
                action TEXT NOT NULL,
                details TEXT,
                ip_address TEXT,
                created_at TEXT NOT NULL
            )
        """)

        connection.commit()

    finally:
        connection.close()


def log_activity(action, details=""):

    connection = None

    try:
        connection = get_database_connection()

        connection.execute("""
            INSERT INTO activity_logs (
                user_id,
                username,
                action,
                details,
                ip_address,
                created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
        """, (
            session.get("user_id"),
            session.get("username", "Unknown"),
            action,
            str(details)[:1000],
            request.remote_addr,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))

        connection.commit()

    except Exception as error:
        app.logger.exception("Activity logging failed: %s", error)

    finally:
        if connection is not None:
            connection.close()


initialize_activity_logs()


# --------------------------------
# LOGIN REQUIRED DECORATOR
# --------------------------------

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:

            flash("Please log in to continue.")

            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# --------------------------------
# ROLE REQUIRED DECORATOR
# --------------------------------

def role_required(required_role):

    def decorator(function):

        @wraps(function)
        @login_required
        def wrapper(*args, **kwargs):

            if session.get("role") != required_role:
                abort(403)

            return function(*args, **kwargs)

        return wrapper

    return decorator


# --------------------------------
# HOME PAGE
# --------------------------------

@app.route("/")
def home():

    if "user_id" in session:

        if session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))

        return redirect(url_for("user_dashboard"))

    return redirect(url_for("login"))


# --------------------------------
# LOGIN
# --------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if "user_id" in session:
        return redirect(url_for("home"))

    if request.method == "POST":

        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")

        connection = get_database_connection()

        try:

            user = connection.execute("""
                SELECT id, username, password_hash, role
                FROM app_users
                WHERE username = ?
            """, (username,)).fetchone()

        finally:
            connection.close()

        if user and check_password_hash(
            user["password_hash"], password
        ):

            session.clear()

            session["user_id"] = user["id"]
            session["username"] = user["username"]
            session["role"] = user["role"]

            if user["role"] == "admin":
                log_activity(
                    "ADMIN_LOGIN",
                    "Successful admin login"
                )

            flash("Login successful.")

            if user["role"] == "admin":
                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("user_dashboard"))

        flash("Invalid username or password.")

    return render_template("auth/login.html")


# --------------------------------
# LOGOUT
# --------------------------------

@app.route("/logout")
@login_required
def logout():

    if session.get("role") == "admin":
        log_activity(
            "ADMIN_LOGOUT",
            "Admin logged out"
        )

    session.clear()

    flash("You have logged out successfully.")

    return redirect(url_for("login"))


# --------------------------------
# CHANGE PASSWORD
# --------------------------------

@app.route("/change-password", methods=["GET", "POST"])
@login_required
def change_password():

    if request.method == "POST":

        current_password = request.form.get("current_password", "")
        new_password = request.form.get("new_password", "")
        confirm_password = request.form.get("confirm_password", "")

        if len(new_password) < 8:

            flash("New password must contain at least 8 characters.")

        elif new_password != confirm_password:

            flash("New passwords do not match.")

        else:

            connection = get_database_connection()

            try:

                user = connection.execute("""
                    SELECT password_hash
                    FROM app_users
                    WHERE id = ?
                """, (session["user_id"],)).fetchone()

                if not user or not check_password_hash(
                    user["password_hash"], current_password
                ):

                    flash("Current password is incorrect.")

                else:

                    new_hash = generate_password_hash(new_password)

                    connection.execute("""
                        UPDATE app_users
                        SET password_hash = ?
                        WHERE id = ?
                    """, (new_hash, session["user_id"]))

                    connection.commit()

                    flash("Password changed successfully.")

                    return redirect(url_for("home"))

            finally:
                connection.close()

    return render_template_string("""
    <!DOCTYPE html>
    <html>
    <head>
        <title>Change Password</title>

        <style>
            body {
                font-family: Arial;
                background: #f0f4f8;
                padding: 0;
            }

            .container {
                max-width: 400px;
                margin: 40px auto;
                background: white;
                padding: 25px;
                border-radius: 10px;
            }

            input {
                width: 100%;
                padding: 10px;
                margin: 10px 0;
                box-sizing: border-box;
            }

            button {
                width: 100%;
                padding: 12px;
                background: #173b6c;
                color: white;
                border: none;
                cursor: pointer;
            }

            a {
                display: block;
                margin-top: 15px;
            }

            .message {
                color: #c0392b;
            }
        </style>
    </head>

    <body>

        {% if session.get('role') == 'admin' %}
            {% include 'admin/_navigation.html' %}
        {% endif %}

        <div class="container">

            <h2>Change Password</h2>

            {% with messages = get_flashed_messages() %}
                {% for message in messages %}
                    <p class="message">{{ message }}</p>
                {% endfor %}
            {% endwith %}

            <form method="POST">

                <input
                    type="password"
                    name="current_password"
                    placeholder="Current password"
                    required
                >

                <input
                    type="password"
                    name="new_password"
                    placeholder="New password (minimum 8 characters)"
                    required
                >

                <input
                    type="password"
                    name="confirm_password"
                    placeholder="Confirm new password"
                    required
                >

                <button type="submit">Update Password</button>

            </form>

            <a href="{{ url_for('home') }}">
                Back to Dashboard
            </a>

        </div>

    </body>
    </html>
    """)


# --------------------------------
# ADMIN DASHBOARD
# --------------------------------

@app.route("/admin/dashboard")
@role_required("admin")
def admin_dashboard():

    connection = get_database_connection()

    try:
        row = connection.execute("""
            SELECT
                COUNT(*) AS total_accidents,
                COALESCE(SUM(CASE WHEN collision_severity = 1 THEN 1 ELSE 0 END), 0) AS fatal_accidents,
                COALESCE(SUM(CASE WHEN collision_severity = 2 THEN 1 ELSE 0 END), 0) AS serious_accidents,
                COALESCE(SUM(CASE WHEN collision_severity = 3 THEN 1 ELSE 0 END), 0) AS slight_accidents,
                COUNT(DISTINCT collision_year) AS dataset_year_count,
                MAX(collision_year) AS latest_dataset_year
            FROM accidents
        """).fetchone()

        total_casualties = connection.execute(
            "SELECT COUNT(*) FROM casualties"
        ).fetchone()[0]

        total_vehicles = connection.execute(
            "SELECT COUNT(*) FROM vehicles"
        ).fetchone()[0]

        years = [
            row["collision_year"]
            for row in connection.execute("""
                SELECT DISTINCT collision_year
                FROM accidents
                ORDER BY collision_year
            """).fetchall()
        ]

        yearly_accidents = [
            {
                "year": row["collision_year"],
                "total": row["total_accidents"]
            }
            for row in connection.execute("""
                SELECT collision_year, COUNT(*) AS total_accidents
                FROM accidents
                GROUP BY collision_year
                ORDER BY collision_year
            """).fetchall()
        ]

        yearly_casualties_vehicles = [
            {
                "year": row["year"],
                "casualties": row["total_casualties"],
                "vehicles": row["total_vehicles"]
            }
            for row in connection.execute("""
                SELECT
                    years.year AS year,
                    COALESCE(c.total_casualties, 0) AS total_casualties,
                    COALESCE(v.total_vehicles, 0) AS total_vehicles
                FROM (
                    SELECT collision_year AS year
                    FROM casualties
                    WHERE collision_year IS NOT NULL

                    UNION

                    SELECT collision_year AS year
                    FROM vehicles
                    WHERE collision_year IS NOT NULL
                ) AS years

                LEFT JOIN (
                    SELECT collision_year, COUNT(*) AS total_casualties
                    FROM casualties
                    GROUP BY collision_year
                ) AS c
                    ON years.year = c.collision_year

                LEFT JOIN (
                    SELECT collision_year, COUNT(*) AS total_vehicles
                    FROM vehicles
                    GROUP BY collision_year
                ) AS v
                    ON years.year = v.collision_year

                ORDER BY CAST(years.year AS INTEGER)
            """).fetchall()
        ]



        recent_activities = [
            dict(activity)
            for activity in connection.execute("""
                SELECT username, action, details, created_at
                FROM activity_logs
                ORDER BY id DESC
                LIMIT 5
            """).fetchall()
        ]

        stats = {
            "total_accidents": row["total_accidents"],
            "fatal_accidents": row["fatal_accidents"],
            "serious_accidents": row["serious_accidents"],
            "slight_accidents": row["slight_accidents"],
            "total_casualties": total_casualties,
            "total_vehicles": total_vehicles,
            "dataset_year_count": row["dataset_year_count"],
            "latest_dataset_year": row["latest_dataset_year"]
        }

    finally:
        connection.close()

    # Find the most recently modified CSV dataset
    import time

    dataset_files = []

    for folder, source in [
        (POWERBI_EXPORT_FOLDER, "Power BI Exports"),
        (UPLOAD_FOLDER, "Uploaded Datasets")
    ]:
        if os.path.isdir(folder):
            for filename in os.listdir(folder):
                full_path = os.path.join(folder, filename)

                if os.path.isfile(full_path) and filename.lower().endswith(".csv"):
                    dataset_files.append({
                        "name": filename,
                        "source": source,
                        "modified": os.path.getmtime(full_path)
                    })

    latest_dataset = None

    if dataset_files:
        latest = max(dataset_files, key=lambda item: item["modified"])
        latest_dataset = {
            "name": latest["name"],
            "source": latest["source"],
            "modified": time.strftime(
                "%d %b %Y, %I:%M %p",
                time.localtime(latest["modified"])
            )
        }

    return render_template(
        "admin/dashboard.html",
        username=session["username"],
        stats=stats,
        years=years,
        yearly_accidents=yearly_accidents,
        yearly_casualties_vehicles=yearly_casualties_vehicles,
        recent_activities=recent_activities,
        latest_dataset=latest_dataset
    )
# --------------------------------
# USER DASHBOARD
# --------------------------------

@app.route("/user/dashboard")
@role_required("user")
def user_dashboard():

    return render_template(
        "user/dashboard.html",
        username=session["username"]
    )


# --------------------------------
# EXISTING ACCIDENT ANALYTICS
# --------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    # --------------------------------
    # USER DASHBOARD FILTERS
    # --------------------------------

    selected_year = request.args.get("year", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    selected_severity = request.args.get("severity", "").strip()
    selected_authority = request.args.get("authority", "").strip()

    connection = get_database_connection()

    try:
        year_options = [
            str(row["collision_year"])
            for row in connection.execute("""
                SELECT DISTINCT collision_year
                FROM accidents
                WHERE collision_year IS NOT NULL
                ORDER BY collision_year
            """).fetchall()
        ]

        authority_options = [
            row["local_authority_highway"]
            for row in connection.execute("""
                SELECT DISTINCT local_authority_highway
                FROM accidents
                WHERE local_authority_highway IS NOT NULL
                  AND TRIM(local_authority_highway) != ''
                ORDER BY local_authority_highway
            """).fetchall()
        ]

        if selected_authority and selected_authority not in authority_options:
            abort(400, description="Invalid local authority selected.")

        if selected_year and selected_year not in year_options:
            abort(400, description="Invalid year selected.")

        for date_value in (start_date, end_date):
            if date_value:
                try:
                    datetime.strptime(date_value, "%Y-%m-%d")
                except ValueError:
                    abort(400, description="Invalid date format.")

        if start_date and end_date and start_date > end_date:
            abort(400, description="Start date cannot be after end date.")

        if selected_severity and selected_severity not in ("1", "2", "3"):
            abort(400, description="Invalid accident severity.")

        conditions = []
        parameters = []

        if selected_year:
            conditions.append("a.collision_year = ?")
            parameters.append(int(selected_year))

        if start_date:
            conditions.append("date(a.date) >= date(?)")
            parameters.append(start_date)

        if end_date:
            conditions.append("date(a.date) <= date(?)")
            parameters.append(end_date)

        if selected_severity:
            conditions.append("a.collision_severity = ?")
            parameters.append(int(selected_severity))

        if selected_authority:
            conditions.append("a.local_authority_highway = ?")
            parameters.append(selected_authority)

        where_sql = (
            " WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        # 1. Overall filtered statistics
        total_accidents = connection.execute(
            "SELECT COUNT(DISTINCT a.collision_index) FROM accidents a"
            + where_sql,
            parameters
        ).fetchone()[0]

        total_vehicles = connection.execute(
            """
            SELECT COUNT(*)
            FROM vehicles v
            INNER JOIN accidents a
                ON a.collision_index = v.collision_index
            """
            + where_sql,
            parameters
        ).fetchone()[0]

        total_casualties = connection.execute(
            """
            SELECT COUNT(*)
            FROM casualties c
            INNER JOIN accidents a
                ON a.collision_index = c.collision_index
            """
            + where_sql,
            parameters
        ).fetchone()[0]

        # 2. Severity statistics
        severity_rows = connection.execute("""
            SELECT a.collision_severity,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + """
            GROUP BY a.collision_severity
            ORDER BY a.collision_severity
        """, parameters).fetchall()

        # 3. Yearly accident statistics
        yearly_rows = connection.execute("""
            SELECT a.collision_year,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + """
            GROUP BY a.collision_year
            ORDER BY a.collision_year
        """, parameters).fetchall()

        # 4. Monthly accident statistics
        monthly_rows = connection.execute("""
            SELECT a.month,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + """
            AND a.month BETWEEN 1 AND 12
            GROUP BY a.month
            ORDER BY a.month
        """ if where_sql else """
            SELECT a.month,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
            WHERE a.month BETWEEN 1 AND 12
            GROUP BY a.month
            ORDER BY a.month
        """, parameters).fetchall()

        # 5. Day of week statistics
        weekday_rows = connection.execute("""
            SELECT a.day_of_week,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.day_of_week BETWEEN 1 AND 7
            GROUP BY a.day_of_week
            ORDER BY a.day_of_week
        """, parameters).fetchall()

        # 6. Hourly accident statistics
        hourly_rows = connection.execute("""
            SELECT a.hour,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.hour BETWEEN 0 AND 23
            GROUP BY a.hour
            ORDER BY a.hour
        """, parameters).fetchall()

        # 6. Weather statistics
        weather_rows = connection.execute("""
            SELECT a.weather_conditions,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.weather_conditions IS NOT NULL
            GROUP BY a.weather_conditions
            ORDER BY a.weather_conditions
        """, parameters).fetchall()

        # 7. Road surface statistics
        road_surface_rows = connection.execute("""
            SELECT a.road_surface_conditions,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.road_surface_conditions IS NOT NULL
            GROUP BY a.road_surface_conditions
            ORDER BY a.road_surface_conditions
        """, parameters).fetchall()


        # 8. Lighting condition statistics
        lighting_rows = connection.execute("""
            SELECT a.light_conditions,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.light_conditions IS NOT NULL
            GROUP BY a.light_conditions
            ORDER BY a.light_conditions
        """, parameters).fetchall()

        # 9. Road type statistics
        road_type_rows = connection.execute("""
            SELECT a.road_type,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.road_type IS NOT NULL
            GROUP BY a.road_type
            ORDER BY a.road_type
        """, parameters).fetchall()

        # 10. Speed limit statistics
        speed_limit_rows = connection.execute("""
            SELECT a.speed_limit,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.speed_limit IS NOT NULL
            GROUP BY a.speed_limit
            ORDER BY a.speed_limit
        """, parameters).fetchall()



        # 11. Severity comparison by weather
        weather_severity_rows = connection.execute("""
            SELECT a.weather_conditions AS category,
                   a.collision_severity,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.weather_conditions IS NOT NULL
            AND a.collision_severity IN (1, 2, 3)
            GROUP BY a.weather_conditions, a.collision_severity
            ORDER BY a.weather_conditions, a.collision_severity
        """, parameters).fetchall()

        # 12. Severity comparison by lighting
        lighting_severity_rows = connection.execute("""
            SELECT a.light_conditions AS category,
                   a.collision_severity,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.light_conditions IS NOT NULL
            AND a.collision_severity IN (1, 2, 3)
            GROUP BY a.light_conditions, a.collision_severity
            ORDER BY a.light_conditions, a.collision_severity
        """, parameters).fetchall()

        # 13. Severity comparison by road type
        road_type_severity_rows = connection.execute("""
            SELECT a.road_type AS category,
                   a.collision_severity,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.road_type IS NOT NULL
            AND a.collision_severity IN (1, 2, 3)
            GROUP BY a.road_type, a.collision_severity
            ORDER BY a.road_type, a.collision_severity
        """, parameters).fetchall()

        # 14. Severity comparison by speed limit
        speed_limit_severity_rows = connection.execute("""
            SELECT a.speed_limit AS category,
                   a.collision_severity,
                   COUNT(DISTINCT a.collision_index) AS total
            FROM accidents a
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            a.speed_limit IS NOT NULL
            AND a.collision_severity IN (1, 2, 3)
            GROUP BY a.speed_limit, a.collision_severity
            ORDER BY a.speed_limit, a.collision_severity
        """, parameters).fetchall()

        # 11. Casualty distribution by age group
        casualty_age_rows = connection.execute("""
            SELECT c.age_band_of_casualty AS category,
                   COUNT(*) AS total
            FROM casualties c
            INNER JOIN accidents a
                ON a.collision_index = c.collision_index
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            c.age_band_of_casualty IS NOT NULL
            GROUP BY c.age_band_of_casualty
            ORDER BY c.age_band_of_casualty
        """, parameters).fetchall()

        # 12. Casualty distribution by gender
        casualty_gender_rows = connection.execute("""
            SELECT c.sex_of_casualty AS category,
                   COUNT(*) AS total
            FROM casualties c
            INNER JOIN accidents a
                ON a.collision_index = c.collision_index
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            c.sex_of_casualty IS NOT NULL
            GROUP BY c.sex_of_casualty
            ORDER BY c.sex_of_casualty
        """, parameters).fetchall()

        # 13. Vehicle type distribution
        vehicle_type_rows = connection.execute("""
            SELECT v.vehicle_type AS category,
                   COUNT(*) AS total
            FROM vehicles v
            INNER JOIN accidents a
                ON a.collision_index = v.collision_index
        """ + where_sql + (
            " AND " if where_sql else " WHERE "
        ) + """
            v.vehicle_type IS NOT NULL
            GROUP BY v.vehicle_type
            ORDER BY v.vehicle_type
        """, parameters).fetchall()

    finally:
        connection.close()

    # --------------------------------
    # PREPARE SEVERITY DATA
    # --------------------------------

    severity_data = {
        1: {"name": "Fatal", "count": 0},
        2: {"name": "Serious", "count": 0},
        3: {"name": "Slight", "count": 0}
    }

    for row in severity_rows:

        code = row["collision_severity"]

        if code in severity_data:
            severity_data[code]["count"] = row["total"]

    # --------------------------------
    # CHART 1: ACCIDENT SEVERITY
    # --------------------------------

    severity_names = [
        severity_data[1]["name"],
        severity_data[2]["name"],
        severity_data[3]["name"]
    ]

    severity_counts = [
        severity_data[1]["count"],
        severity_data[2]["count"],
        severity_data[3]["count"]
    ]

    severity_fig = px.pie(
        names=severity_names,
        values=severity_counts,
        title="Accidents by Severity",
        hole=0.45
    )

    severity_fig.update_traces(
        textinfo="label+percent",
        hovertemplate="%{label}: %{value:,} accidents<extra></extra>"
    )

    severity_fig.update_layout(height=450)

    # Plotly PNG download settings for all dashboard charts
    traffic_accident_chart_config = {
        "displayModeBar": True,
        "displaylogo": False,
        "toImageButtonOptions": {
            "format": "png",
            "filename": "traffic_accident_chart",
            "height": 900,
            "width": 1400,
            "scale": 2
        }
    }

    severity_chart = Markup(
        severity_fig.to_html(
            full_html=False,
            include_plotlyjs=True,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 2: YEARLY ACCIDENT TRENDS
    # --------------------------------

    years = [
        str(row["collision_year"])
        for row in yearly_rows
    ]

    yearly_counts = [
        row["total"]
        for row in yearly_rows
    ]

    yearly_fig = px.bar(
        x=years,
        y=yearly_counts,
        title="Yearly Accident Trends",
        labels={
            "x": "Year",
            "y": "Number of Accidents"
        },
        text=yearly_counts
    )

    yearly_fig.update_traces(
        textposition="outside",
        hovertemplate="Year: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    yearly_fig.update_layout(height=450)

    yearly_chart = Markup(
        yearly_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 3: MONTHLY ACCIDENT TRENDS
    # --------------------------------

    month_names = {
        1: "January",
        2: "February",
        3: "March",
        4: "April",
        5: "May",
        6: "June",
        7: "July",
        8: "August",
        9: "September",
        10: "October",
        11: "November",
        12: "December"
    }

    monthly_labels = [
        month_names[row["month"]]
        for row in monthly_rows
    ]

    monthly_counts = [
        row["total"]
        for row in monthly_rows
    ]

    monthly_fig = px.line(
        x=monthly_labels,
        y=monthly_counts,
        title="Monthly Accident Trends",
        markers=True,
        labels={
            "x": "Month",
            "y": "Number of Accidents"
        }
    )

    monthly_fig.update_traces(
        hovertemplate="Month: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    monthly_fig.update_layout(height=450)

    monthly_chart = Markup(
        monthly_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 4: ACCIDENTS BY DAY OF WEEK
    # --------------------------------

    weekday_names = {
        1: "Sunday",
        2: "Monday",
        3: "Tuesday",
        4: "Wednesday",
        5: "Thursday",
        6: "Friday",
        7: "Saturday"
    }

    weekday_data = {
        row["day_of_week"]: row["total"]
        for row in weekday_rows
    }

    weekday_order = [2, 3, 4, 5, 6, 7, 1]

    weekday_labels = [
        weekday_names[day]
        for day in weekday_order
        if day in weekday_data
    ]

    weekday_counts = [
        weekday_data[day]
        for day in weekday_order
        if day in weekday_data
    ]

    weekday_fig = px.bar(
        x=weekday_labels,
        y=weekday_counts,
        title="Accidents by Day of Week",
        labels={
            "x": "Day of Week",
            "y": "Number of Accidents"
        },
        text=weekday_counts
    )

    weekday_fig.update_traces(
        textposition="outside",
        hovertemplate="Day: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    weekday_fig.update_layout(height=450)

    weekday_chart = Markup(
        weekday_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # --------------------------------
    # CHART 5: HOURLY ACCIDENT PATTERNS
    # --------------------------------

    hourly_labels = [
        f"{int(row['hour']):02d}:00"
        for row in hourly_rows
    ]

    hourly_counts = [
        row["total"]
        for row in hourly_rows
    ]

    hourly_fig = px.line(
        x=hourly_labels,
        y=hourly_counts,
        title="Hourly Accident Patterns",
        markers=True,
        labels={
            "x": "Hour of Day",
            "y": "Number of Accidents"
        }
    )

    hourly_fig.update_traces(
        hovertemplate="Time: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    hourly_fig.update_layout(
        height=450,
        xaxis=dict(
            title="Hour of Day",
            tickangle=-45
        )
    )

    hourly_chart = Markup(
        hourly_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 6: ACCIDENTS BY WEATHER

    # --------------------------------

    weather_labels = [
        f"Condition {row['weather_conditions']}"
        for row in weather_rows
    ]

    weather_counts = [
        row["total"]
        for row in weather_rows
    ]

    weather_fig = px.bar(
        x=weather_labels,
        y=weather_counts,
        title="Accidents by Weather Conditions",
        labels={
            "x": "Weather Condition Code",
            "y": "Number of Accidents"
        },
        text=weather_counts
    )

    weather_fig.update_traces(
        textposition="outside",
        hovertemplate="Weather: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    weather_fig.update_layout(height=450)

    weather_chart = Markup(
        weather_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 6: ROAD SURFACE CONDITIONS
    # --------------------------------

    road_surface_labels = [
        f"Condition {row['road_surface_conditions']}"
        for row in road_surface_rows
    ]

    road_surface_counts = [
        row["total"]
        for row in road_surface_rows
    ]

    road_surface_fig = px.bar(
        x=road_surface_labels,
        y=road_surface_counts,
        title="Accidents by Road Surface Conditions",
        labels={
            "x": "Road Surface Condition Code",
            "y": "Number of Accidents"
        },
        text=road_surface_counts
    )

    road_surface_fig.update_traces(
        textposition="outside",
        hovertemplate="Road Surface: %{x}<br>Accidents: %{y:,}<extra></extra>"
    )

    road_surface_fig.update_layout(height=450)

    road_surface_chart = Markup(
        road_surface_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )


    # --------------------------------
    # CHART 7: LIGHTING CONDITIONS
    # --------------------------------

    lighting_names = {
        -1: "Unknown / Missing",
        1: "Daylight",
        4: "Darkness - Lights Lit",
        5: "Darkness - Lights Unlit",
        6: "Darkness - No Lighting",
        7: "Darkness - Lighting Unknown"
    }

    lighting_labels = [
        lighting_names.get(row["light_conditions"],
                           f"Other ({row['light_conditions']})")
        for row in lighting_rows
    ]

    lighting_counts = [row["total"] for row in lighting_rows]

    lighting_fig = px.bar(
        x=lighting_labels,
        y=lighting_counts,
        title="Accidents by Lighting Conditions",
        labels={"x": "Lighting Condition", "y": "Number of Accidents"},
        text=lighting_counts
    )

    lighting_fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Accidents: %{y:,}<extra></extra>"
    )
    lighting_fig.update_layout(height=500, xaxis_tickangle=-30)

    lighting_chart = Markup(
        lighting_fig.to_html(full_html=False, include_plotlyjs=False,
            config=traffic_accident_chart_config)
    )

    # --------------------------------
    # CHART 8: ROAD TYPE ANALYSIS
    # --------------------------------

    road_type_names = {
        1: "Roundabout",
        2: "One-way Street",
        3: "Dual Carriageway",
        6: "Single Carriageway",
        7: "Slip Road",
        9: "Unknown"
    }

    road_type_labels = [
        road_type_names.get(row["road_type"],
                            f"Other ({row['road_type']})")
        for row in road_type_rows
    ]

    road_type_counts = [row["total"] for row in road_type_rows]

    road_type_fig = px.bar(
        x=road_type_labels,
        y=road_type_counts,
        title="Accidents by Road Type",
        labels={"x": "Road Type", "y": "Number of Accidents"},
        text=road_type_counts
    )

    road_type_fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Accidents: %{y:,}<extra></extra>"
    )
    road_type_fig.update_layout(height=500, xaxis_tickangle=-30)

    road_type_chart = Markup(
        road_type_fig.to_html(full_html=False, include_plotlyjs=False,
            config=traffic_accident_chart_config)
    )

    # --------------------------------
    # CHART 9: SPEED LIMIT ANALYSIS
    # --------------------------------

    speed_limit_labels = [
        "Unknown / Missing" if row["speed_limit"] == -1
        else f"{row['speed_limit']} mph"
        for row in speed_limit_rows
    ]

    speed_limit_counts = [row["total"] for row in speed_limit_rows]

    speed_limit_fig = px.bar(
        x=speed_limit_labels,
        y=speed_limit_counts,
        title="Accidents by Speed Limit",
        labels={"x": "Speed Limit", "y": "Number of Accidents"},
        text=speed_limit_counts
    )

    speed_limit_fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Accidents: %{y:,}<extra></extra>"
    )
    speed_limit_fig.update_layout(height=450)

    speed_limit_chart = Markup(
        speed_limit_fig.to_html(full_html=False, include_plotlyjs=False,
            config=traffic_accident_chart_config)
    )

    # --------------------------------

    # --------------------------------

    # --------------------------------
    # SEVERITY COMPARISON CHARTS
    # --------------------------------

    severity_chart_names = {
        1: "Fatal",
        2: "Serious",
        3: "Slight"
    }

    def build_severity_comparison_chart(rows, label_function, title, x_title):
        categories = [
            label_function(row["category"])
            for row in rows
        ]

        severity_values = [
            severity_chart_names.get(row["collision_severity"], "Unknown")
            for row in rows
        ]

        totals = [
            row["total"]
            for row in rows
        ]

        comparison_fig = px.bar(
            x=categories,
            y=totals,
            color=severity_values,
            barmode="group",
            title=title,
            labels={
                "x": x_title,
                "y": "Number of Accidents",
                "color": "Accident Severity"
            },
            category_orders={
                "color": ["Fatal", "Serious", "Slight"]
            }
        )

        comparison_fig.update_layout(
            height=500,
            xaxis_tickangle=-30,
            legend_title_text="Accident Severity"
        )

        comparison_fig.update_traces(
            hovertemplate=(
                "%{x}<br>"
                "Accidents: %{y:,}"
                "<extra>%{fullData.name}</extra>"
            )
        )

        return Markup(
            comparison_fig.to_html(
                full_html=False,
                include_plotlyjs=False,
                config=traffic_accident_chart_config
            )
        )

    # 1. Severity by weather
    weather_severity_chart = build_severity_comparison_chart(
        weather_severity_rows,
        lambda code: f"Condition {code}",
        "Fatal, Serious and Slight Accidents by Weather",
        "Weather Condition"
    )

    # 2. Severity by lighting
    lighting_severity_chart = build_severity_comparison_chart(
        lighting_severity_rows,
        lambda code: lighting_names.get(
            code, f"Other ({code})"
        ),
        "Fatal, Serious and Slight Accidents by Lighting",
        "Lighting Condition"
    )

    # 3. Severity by road type
    road_type_severity_chart = build_severity_comparison_chart(
        road_type_severity_rows,
        lambda code: road_type_names.get(
            code, f"Other ({code})"
        ),
        "Fatal, Serious and Slight Accidents by Road Type",
        "Road Type"
    )

    # 4. Severity by speed limit
    speed_limit_severity_chart = build_severity_comparison_chart(
        speed_limit_severity_rows,
        lambda code: (
            "Unknown / Missing" if code == -1
            else f"{code} mph"
        ),
        "Fatal, Serious and Slight Accidents by Speed Limit",
        "Speed Limit"
    )

    # CHART 11: CASUALTIES BY AGE GROUP
    # --------------------------------

    age_group_names = {
        -1: "Unknown / Missing",
        1: "0-5 years",
        2: "6-10 years",
        3: "11-15 years",
        4: "16-20 years",
        5: "21-25 years",
        6: "26-35 years",
        7: "36-45 years",
        8: "46-55 years",
        9: "56-65 years",
        10: "66-75 years",
        11: "Over 75 years"
    }

    casualty_age_labels = [
        age_group_names.get(row["category"], f"Code {row['category']}")
        for row in casualty_age_rows
    ]

    casualty_age_counts = [
        row["total"] for row in casualty_age_rows
    ]

    casualty_age_fig = px.bar(
        x=casualty_age_labels,
        y=casualty_age_counts,
        title="Casualty Distribution by Age Group",
        labels={"x": "Age Group", "y": "Number of Casualties"},
        text=casualty_age_counts
    )

    casualty_age_fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Casualties: %{y:,}<extra></extra>"
    )
    casualty_age_fig.update_layout(height=450)

    casualty_age_chart = Markup(
        casualty_age_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 12: CASUALTIES BY GENDER
    # --------------------------------

    gender_names = {
        -1: "Unknown / Missing",
        1: "Male",
        2: "Female",
        9: "Not known"
    }

    casualty_gender_labels = [
        gender_names.get(row["category"], f"Code {row['category']}")
        for row in casualty_gender_rows
    ]

    casualty_gender_counts = [
        row["total"] for row in casualty_gender_rows
    ]

    casualty_gender_fig = px.pie(
        names=casualty_gender_labels,
        values=casualty_gender_counts,
        title="Casualty Distribution by Gender",
        hole=0.45
    )

    casualty_gender_fig.update_traces(
        textinfo="label+percent",
        hovertemplate="%{label}<br>Casualties: %{value:,}<extra></extra>"
    )
    casualty_gender_fig.update_layout(height=450)

    casualty_gender_chart = Markup(
        casualty_gender_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # --------------------------------
    # CHART 13: VEHICLE TYPE ANALYSIS
    # --------------------------------

    vehicle_type_labels = [
        f"Vehicle Code {row['category']}"
        for row in vehicle_type_rows
    ]

    vehicle_type_counts = [
        row["total"] for row in vehicle_type_rows
    ]

    vehicle_type_fig = px.bar(
        x=vehicle_type_labels,
        y=vehicle_type_counts,
        title="Vehicles Involved by Vehicle Type",
        labels={"x": "Vehicle Type Code", "y": "Number of Vehicles"},
        text=vehicle_type_counts
    )

    vehicle_type_fig.update_traces(
        textposition="outside",
        hovertemplate="%{x}<br>Vehicles: %{y:,}<extra></extra>"
    )
    vehicle_type_fig.update_layout(
        height=500,
        xaxis_tickangle=-45
    )

    vehicle_type_chart = Markup(
        vehicle_type_fig.to_html(
            full_html=False,
            include_plotlyjs=False,
            config=traffic_accident_chart_config
        )
    )

    # DISPLAY EXISTING ANALYTICS
    # --------------------------------

    return render_template(
        "dashboard.html",
        total_accidents=total_accidents,
        total_vehicles=total_vehicles,
        total_casualties=total_casualties,
        severity_data=severity_data,
        severity_chart=severity_chart,
        yearly_chart=yearly_chart,
        monthly_chart=monthly_chart,
        weekday_chart=weekday_chart,
        hourly_chart=hourly_chart,
        weather_chart=weather_chart,
        road_surface_chart=road_surface_chart,
        lighting_chart=lighting_chart,
        road_type_chart=road_type_chart,
        speed_limit_chart=speed_limit_chart,
        casualty_age_chart=casualty_age_chart,
        casualty_gender_chart=casualty_gender_chart,
        vehicle_type_chart=vehicle_type_chart,
        weather_severity_chart=weather_severity_chart,
        lighting_severity_chart=lighting_severity_chart,
        road_type_severity_chart=road_type_severity_chart,
        speed_limit_severity_chart=speed_limit_severity_chart,
        username=session.get("username"),
        role=session.get("role"),
        year_options=year_options,
        selected_year=selected_year,
        start_date=start_date,
        end_date=end_date,
        selected_severity=selected_severity,
        authority_options=authority_options,
        selected_authority=selected_authority
    )



# --------------------------------


# --------------------------------

# --------------------------------
# UK ACCIDENT SEVERITY CLASSIFIER
# --------------------------------

_uk_severity_model = None

@app.route("/accident-severity", methods=["GET", "POST"])
@login_required
def accident_severity_classifier():
    global _uk_severity_model

    import pandas as pd

    feature_options = {
        "day_of_week": [1, 2, 3, 4, 5, 6, 7],
        "first_road_class": [-1, 1, 2, 3, 4, 5, 6],
        "road_type": [1, 2, 3, 6, 7, 9],
        "speed_limit": [-1, 20, 30, 40, 50, 60, 70],
        "junction_detail": [-1, 0, 13, 16, 17, 18, 19, 99],
        "junction_control": [-1, 1, 2, 3, 4, 9],
        "light_conditions": [-1, 1, 4, 5, 6, 7],
        "weather_conditions": [1, 2, 3, 4, 5, 6, 7, 8, 9],
        "road_surface_conditions": [-1, 1, 2, 3, 4, 5, 9],
        "urban_or_rural_area": [-1, 1, 2, 3],
        "month": list(range(1, 13)),
        "hour": list(range(24))
    }

    form_values = {
        feature: str(values[0])
        for feature, values in feature_options.items()
    }

    prediction = None
    prediction_label = None
    probabilities = {}
    error = None

    if request.method == "POST":
        try:
            input_values = {}

            for feature, allowed_values in feature_options.items():
                raw_value = request.form.get(feature, "").strip()

                if not raw_value:
                    raise ValueError(f"Please select a value for {feature}.")

                value = int(raw_value)

                if value not in allowed_values:
                    raise ValueError(f"Invalid value for {feature}.")

                input_values[feature] = value
                form_values[feature] = str(value)

            if _uk_severity_model is None:
                model_path = os.path.join(
                    app.root_path,
                    "models",
                    "uk_accident_severity",
                    "uk_accident_severity_model.joblib"
                )
                _uk_severity_model = joblib.load(model_path)

            features = list(_uk_severity_model.feature_names_in_)
            sample = pd.DataFrame([input_values], columns=features)

            prediction = int(_uk_severity_model.predict(sample)[0])

            labels = {
                1: "Fatal",
                2: "Serious",
                3: "Slight"
            }

            prediction_label = labels.get(
                prediction,
                f"Unknown ({prediction})"
            )

            class_probabilities = _uk_severity_model.predict_proba(sample)[0]

            probabilities = {
                labels[int(class_value)]: float(probability)
                for class_value, probability in zip(
                    _uk_severity_model.classes_,
                    class_probabilities
                )
            }

        except (ValueError, TypeError) as exc:
            error = str(exc)

        except Exception:
            app.logger.exception("Accident severity classification failed.")
            error = "The prediction could not be completed. Check the model installation and application logs."

    return render_template(
        "accident_severity.html",
        feature_options=feature_options,
        form_values=form_values,
        prediction=prediction,
        prediction_label=prediction_label,
        probabilities=probabilities,
        error=error
    )


# USER FILTERED REPORT DOWNLOADS
# --------------------------------

@app.route("/dashboard/reports/<file_format>")
@login_required
def export_user_report(file_format):

    if file_format not in ("csv", "pdf"):
        abort(404)

    selected_year = request.args.get("year", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    selected_severity = request.args.get("severity", "").strip()
    selected_authority = request.args.get("authority", "").strip()

    connection = get_database_connection()

    try:
        year_options = [
            str(row["collision_year"])
            for row in connection.execute("""
                SELECT DISTINCT collision_year
                FROM accidents
                WHERE collision_year IS NOT NULL
                ORDER BY collision_year
            """).fetchall()
        ]

        authority_options = [
            row["local_authority_highway"]
            for row in connection.execute("""
                SELECT DISTINCT local_authority_highway
                FROM accidents
                WHERE local_authority_highway IS NOT NULL
                  AND TRIM(local_authority_highway) != ''
                ORDER BY local_authority_highway
            """).fetchall()
        ]

        if selected_year and selected_year not in year_options:
            abort(400, description="Invalid report year.")

        if selected_authority and selected_authority not in authority_options:
            abort(400, description="Invalid report authority.")

        if selected_severity and selected_severity not in ("1", "2", "3"):
            abort(400, description="Invalid report severity.")

        for value in (start_date, end_date):
            if value:
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    abort(400, description="Invalid report date.")

        if start_date and end_date and start_date > end_date:
            abort(400, description="Start date cannot be after end date.")

        conditions = []
        parameters = []

        if selected_year:
            conditions.append("a.collision_year = ?")
            parameters.append(int(selected_year))

        if start_date:
            conditions.append("date(a.date) >= date(?)")
            parameters.append(start_date)

        if end_date:
            conditions.append("date(a.date) <= date(?)")
            parameters.append(end_date)

        if selected_severity:
            conditions.append("a.collision_severity = ?")
            parameters.append(int(selected_severity))

        if selected_authority:
            conditions.append("a.local_authority_highway = ?")
            parameters.append(selected_authority)

        where_sql = (
            " WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        summary = connection.execute("""
            SELECT
                COUNT(*) AS total_accidents,
                COALESCE(SUM(CASE WHEN a.collision_severity = 1
                    THEN 1 ELSE 0 END), 0) AS fatal,
                COALESCE(SUM(CASE WHEN a.collision_severity = 2
                    THEN 1 ELSE 0 END), 0) AS serious,
                COALESCE(SUM(CASE WHEN a.collision_severity = 3
                    THEN 1 ELSE 0 END), 0) AS slight,
                COALESCE(SUM(a.number_of_casualties), 0) AS casualties,
                COALESCE(SUM(a.number_of_vehicles), 0) AS vehicles
            FROM accidents a
        """ + where_sql, parameters).fetchone()

        query = """
            SELECT
                a.collision_index,
                a.collision_year,
                a.date,
                a.collision_severity,
                a.number_of_casualties,
                a.number_of_vehicles,
                a.local_authority_highway
            FROM accidents a
        """ + where_sql + """
            ORDER BY a.date, a.collision_index
        """

        filter_description = []

        if selected_year:
            filter_description.append("Year: " + selected_year)
        if start_date:
            filter_description.append("From: " + start_date)
        if end_date:
            filter_description.append("To: " + end_date)
        if selected_severity:
            severity_names = {
                "1": "Fatal",
                "2": "Serious",
                "3": "Slight"
            }
            filter_description.append(
                "Severity: " + severity_names[selected_severity]
            )
        if selected_authority:
            filter_description.append(
                "Authority: " + selected_authority
            )

        if file_format == "csv":
            rows = connection.execute(query, parameters).fetchall()

            output = io.StringIO()
            writer = csv.writer(output)

            writer.writerow([
                "Collision Index",
                "Year",
                "Date",
                "Severity Code",
                "Casualties",
                "Vehicles",
                "Local Authority"
            ])

            for row in rows:
                writer.writerow(list(row))

            memory_file = io.BytesIO(
                output.getvalue().encode("utf-8-sig")
            )
            memory_file.seek(0)

            return send_file(
                memory_file,
                mimetype="text/csv",
                as_attachment=True,
                download_name="traffic_accident_filtered_report.csv"
            )

        # PDF report: summary plus up to 100 matching records.
        sample_rows = connection.execute(
            query + " LIMIT 100",
            parameters
        ).fetchall()

    finally:
        connection.close()

    memory_file = io.BytesIO()

    document = SimpleDocTemplate(
        memory_file,
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()

    elements = [
        Paragraph("Traffic Accident Analysis", styles["Title"]),
        Spacer(1, 10),
        Paragraph("Filtered User Analytical Report", styles["Heading2"]),
        Spacer(1, 10)
    ]

    if filter_description:
        elements.append(
            Paragraph(
                "Applied Filters: " + " | ".join(filter_description),
                styles["Normal"]
            )
        )
        elements.append(Spacer(1, 12))
    else:
        elements.append(
            Paragraph("Applied Filters: All available records", styles["Normal"])
        )
        elements.append(Spacer(1, 12))

    summary_data = [
        ["Metric", "Value"],
        ["Total Accidents", summary["total_accidents"]],
        ["Fatal Accidents", summary["fatal"]],
        ["Serious Accidents", summary["serious"]],
        ["Slight Accidents", summary["slight"]],
        ["Total Casualties", summary["casualties"]],
        ["Total Vehicles", summary["vehicles"]]
    ]

    summary_table = Table(summary_data, colWidths=[220, 150])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173b6c")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#eef3f8")]),
        ("PADDING", (0, 0), (-1, -1), 7)
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1, 18))

    elements.append(
        Paragraph("Matching Accident Records (first 100)", styles["Heading2"])
    )
    elements.append(Spacer(1, 8))

    table_data = [[
        "Collision Index",
        "Year",
        "Date",
        "Severity",
        "Casualties",
        "Vehicles",
        "Authority"
    ]]

    severity_names = {
        1: "Fatal",
        2: "Serious",
        3: "Slight"
    }

    for row in sample_rows:
        table_data.append([
            str(row["collision_index"]),
            str(row["collision_year"] or ""),
            str(row["date"] or ""),
            severity_names.get(row["collision_severity"], "Unknown"),
            str(row["number_of_casualties"] or 0),
            str(row["number_of_vehicles"] or 0),
            str(row["local_authority_highway"] or "")
        ])

    records_table = Table(
        table_data,
        repeatRows=1,
        colWidths=[100, 45, 75, 65, 65, 55, 100]
    )

    records_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173b6c")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, colors.HexColor("#eef3f8")]),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("PADDING", (0, 0), (-1, -1), 5)
    ]))

    elements.append(records_table)

    document.build(elements)
    memory_file.seek(0)

    return send_file(
        memory_file,
        mimetype="application/pdf",
        as_attachment=True,
        download_name="traffic_accident_filtered_report.pdf"
    )



# FILTERED USER GEOGRAPHICAL ANALYSIS
# --------------------------------

@app.route("/dashboard/geography/map")
@login_required
def dashboard_geography_map():

    import folium
    from folium.plugins import HeatMap, MarkerCluster
    from pathlib import Path as FilePath

    selected_year = request.args.get("year", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()
    selected_severity = request.args.get("severity", "").strip()
    selected_authority = request.args.get("authority", "").strip()

    connection = get_database_connection()

    try:

        available_years = [
            str(row["collision_year"])
            for row in connection.execute("""
                SELECT DISTINCT collision_year
                FROM accidents
                WHERE collision_year IS NOT NULL
                ORDER BY collision_year
            """).fetchall()
        ]

        authority_options = [
            row["local_authority_highway"]
            for row in connection.execute("""
                SELECT DISTINCT local_authority_highway
                FROM accidents
                WHERE local_authority_highway IS NOT NULL
                ORDER BY local_authority_highway
            """).fetchall()
        ]

        if selected_year and selected_year not in available_years:
            abort(400, description="Invalid map year.")

        if selected_severity and selected_severity not in ("1", "2", "3"):
            abort(400, description="Invalid map severity.")

        if selected_authority and selected_authority not in authority_options:
            abort(400, description="Invalid map authority.")

        for value in (start_date, end_date):
            if value:
                try:
                    datetime.strptime(value, "%Y-%m-%d")
                except ValueError:
                    abort(400, description="Invalid map date format.")

        if start_date and end_date and start_date > end_date:
            abort(400, description="Start date cannot be after end date.")

        conditions = [
            "a.latitude BETWEEN -90 AND 90",
            "a.longitude BETWEEN -180 AND 180",
            "a.latitude IS NOT NULL",
            "a.longitude IS NOT NULL"
        ]

        parameters = []

        if selected_year:
            conditions.append("a.collision_year = ?")
            parameters.append(int(selected_year))

        if start_date:
            conditions.append("date(a.date) >= date(?)")
            parameters.append(start_date)

        if end_date:
            conditions.append("date(a.date) <= date(?)")
            parameters.append(end_date)

        if selected_severity:
            conditions.append("a.collision_severity = ?")
            parameters.append(int(selected_severity))

        if selected_authority:
            conditions.append("a.local_authority_highway = ?")
            parameters.append(selected_authority)

        where_sql = " WHERE " + " AND ".join(conditions)

        accident_df = pd.read_sql_query(
            """
            SELECT
                a.collision_index,
                a.collision_year,
                a.latitude,
                a.longitude,
                a.collision_severity
            FROM accidents a
            """
            + where_sql,
            connection,
            params=parameters
        )

    finally:
        connection.close()

    accident_df = accident_df.drop_duplicates(
        subset=["collision_index"]
    ).copy()

    if not accident_df.empty:
        accident_df = accident_df.dropna(
            subset=["latitude", "longitude"]
        )

    if accident_df.empty:
        center = [54.5, -3.0]
    else:
        center = [
            float(accident_df["latitude"].mean()),
            float(accident_df["longitude"].mean())
        ]

    map_object = folium.Map(
        location=center,
        zoom_start=6,
        tiles="OpenStreetMap",
        control_scale=True
    )

    total_accidents = len(accident_df)

    folium.Marker(
        center,
        tooltip="Map centre",
        popup=f"Filtered accidents: {total_accidents:,}",
        icon=folium.Icon(color="blue", icon="info-sign")
    ).add_to(map_object)

    if not accident_df.empty:

        # ACCIDENT DENSITY HEATMAP

        heatmap_data = accident_df[
            ["latitude", "longitude"]
        ]

        if len(heatmap_data) > 20000:
            heatmap_data = heatmap_data.sample(
                n=20000,
                random_state=42
            )

        heat_layer = folium.FeatureGroup(
            name="Accident Density Heatmap",
            show=True
        )

        HeatMap(
            heatmap_data.values.tolist(),
            radius=13,
            blur=18,
            min_opacity=0.35
        ).add_to(heat_layer)

        heat_layer.add_to(map_object)

        # INDIVIDUAL ACCIDENT LOCATION MARKERS

        marker_layer = folium.FeatureGroup(
            name="Accident Location Markers",
            show=False
        )

        marker_cluster = MarkerCluster(
            name="Accident Locations"
        )

        marker_data = accident_df

        if len(marker_data) > 1500:
            marker_data = marker_data.sample(
                n=1500,
                random_state=42
            )

        severity_names = {
            1: "Fatal",
            2: "Serious",
            3: "Slight"
        }

        for _, row in marker_data.iterrows():

            severity = severity_names.get(
                int(row["collision_severity"]),
                "Unknown"
            )

            popup = (
                f"Accident ID: {row['collision_index']}<br>"
                f"Year: {int(row['collision_year'])}<br>"
                f"Severity: {severity}"
            )

            folium.Marker(
                location=[
                    float(row["latitude"]),
                    float(row["longitude"])
                ],
                popup=folium.Popup(popup, max_width=280),
                tooltip=f"{severity} Accident"
            ).add_to(marker_cluster)

        marker_cluster.add_to(marker_layer)
        marker_layer.add_to(map_object)

        # FILTERED DBSCAN HOTSPOT CLUSTERS

        hotspot_file = FilePath(
            "reports/hotspots/accident_hotspots.csv"
        )

        if hotspot_file.exists():

            hotspot_df = pd.read_csv(
                hotspot_file,
                usecols=[
                    "collision_index",
                    "cluster_id",
                    "latitude",
                    "longitude",
                    "collision_severity"
                ]
            )

            filtered_ids = set(
                accident_df["collision_index"].astype(str)
            )

            hotspot_df["collision_index"] = (
                hotspot_df["collision_index"].astype(str)
            )

            hotspot_df = hotspot_df[
                hotspot_df["collision_index"].isin(filtered_ids)
                & (hotspot_df["cluster_id"] != -1)
            ].copy()

            if not hotspot_df.empty:

                cluster_summary = (
                    hotspot_df.groupby("cluster_id")
                    .agg(
                        accident_count=("collision_index", "nunique"),
                        latitude=("latitude", "mean"),
                        longitude=("longitude", "mean"),
                        fatal=("collision_severity", lambda x: (x == 1).sum()),
                        serious=("collision_severity", lambda x: (x == 2).sum()),
                        slight=("collision_severity", lambda x: (x == 3).sum())
                    )
                    .reset_index()
                    .sort_values("accident_count", ascending=False)
                )

                hotspot_layer = folium.FeatureGroup(
                    name="Filtered DBSCAN Hotspot Clusters",
                    show=True
                )

                for _, row in cluster_summary.iterrows():

                    count = int(row["accident_count"])

                    popup = (
                        f"Cluster: {int(row['cluster_id'])}<br>"
                        f"Filtered accidents: {count:,}<br>"
                        f"Fatal: {int(row['fatal']):,}<br>"
                        f"Serious: {int(row['serious']):,}<br>"
                        f"Slight: {int(row['slight']):,}"
                    )

                    folium.CircleMarker(
                        location=[
                            float(row["latitude"]),
                            float(row["longitude"])
                        ],
                        radius=max(5, min(18, count ** 0.5)),
                        popup=folium.Popup(popup, max_width=300),
                        tooltip=f"Hotspot: {count:,} accidents",
                        color="red",
                        fill=True,
                        fill_color="red",
                        fill_opacity=0.65
                    ).add_to(hotspot_layer)

                hotspot_layer.add_to(map_object)

    folium.LayerControl(collapsed=False).add_to(map_object)

    title = folium.Element(
        """
        <div style="
            position: fixed;
            top: 10px;
            left: 50px;
            z-index: 9999;
            background: white;
            padding: 10px 15px;
            border-radius: 7px;
            box-shadow: 0 2px 8px rgba(0,0,0,.25);
            font-family: Arial;
            font-size: 14px;
            font-weight: bold;">
            Filtered Traffic Accident Geographical Analysis
        </div>
        """
    )

    map_object.get_root().html.add_child(title)

    return (
        map_object.get_root().render(),
        200,
        {"Content-Type": "text/html; charset=utf-8"}
    )



# --------------------------------
# ADMIN DATASET MANAGEMENT
# --------------------------------


@app.route("/admin/datasets", methods=["GET", "POST"])
@role_required("admin")
def admin_datasets():

    # UPLOAD CSV DATASET - EXISTING VALIDATION PRESERVED

    if request.method == "POST":

        uploaded_file = request.files.get("dataset")

        if not uploaded_file or not uploaded_file.filename:
            flash("Please select a CSV file.")
            return redirect(url_for("admin_datasets"))

        if not uploaded_file.filename.lower().endswith(".csv"):
            flash("Only CSV files are allowed.")
            return redirect(url_for("admin_datasets"))

        filename = secure_filename(uploaded_file.filename)

        if not filename:
            flash("Invalid filename.")
            return redirect(url_for("admin_datasets"))

        save_path = os.path.join(UPLOAD_FOLDER, filename)

        if os.path.exists(save_path):
            flash("A dataset with this filename already exists.")
            return redirect(url_for("admin_datasets"))

        try:
            uploaded_file.stream.seek(0, os.SEEK_END)
            file_size = uploaded_file.stream.tell()
            uploaded_file.stream.seek(0)

            if file_size == 0:
                raise ValueError("The uploaded CSV file is empty.")

            if file_size > 100 * 1024 * 1024:
                raise ValueError("File exceeds the 100 MB upload limit.")

            uploaded_file.stream.seek(0)

            text_stream = io.TextIOWrapper(
                uploaded_file.stream,
                encoding="utf-8-sig",
                newline=""
            )

            try:
                original_headers = next(csv.reader(text_stream), [])
            finally:
                text_stream.detach()

            uploaded_file.stream.seek(0)

            normalized_headers = [
                str(header).strip()
                for header in original_headers
            ]

            if len(normalized_headers) != len(set(normalized_headers)):
                raise ValueError("The CSV contains duplicate column names.")

            validation_df = pd.read_csv(
                uploaded_file.stream,
                encoding="utf-8-sig",
                low_memory=False
            )

            if validation_df.empty:
                raise ValueError(
                    "The CSV contains column headers but no data rows."
                )

            if len(validation_df.columns) == 0:
                raise ValueError(
                    "The CSV does not contain valid column headers."
                )

            if any(
                str(column).strip() == ""
                or str(column).startswith("Unnamed:")
                for column in validation_df.columns
            ):
                raise ValueError(
                    "The CSV contains empty or invalid column names."
                )

            if validation_df.columns.duplicated().any():
                raise ValueError("The CSV contains duplicate column names.")

            uploaded_file.stream.seek(0)
            uploaded_file.save(save_path)

            log_activity(
                "DATASET_UPLOAD",
                f"Uploaded {filename}; "
                f"rows={len(validation_df)}; "
                f"columns={len(validation_df.columns)}"
            )

            flash(
                f"Dataset uploaded successfully. "
                f"{len(validation_df):,} rows and "
                f"{len(validation_df.columns)} columns validated."
            )

        except Exception as error:
            flash(f"CSV upload failed: {error}")

        return redirect(url_for("admin_datasets"))

    # LIST DATASETS FROM ALL THREE SOURCES

    datasets = []

    for source, folder in DATASET_FOLDERS.items():

        if not os.path.isdir(folder):
            continue

        for filename in sorted(os.listdir(folder)):

            if not filename.lower().endswith(".csv"):
                continue

            full_path = os.path.join(folder, filename)

            if not os.path.isfile(full_path):
                continue

            file_bytes = os.path.getsize(full_path)

            if file_bytes >= 1024 * 1024:
                file_size = f"{file_bytes / (1024 * 1024):.2f} MB"
            else:
                file_size = f"{file_bytes / 1024:.2f} KB"

            datasets.append({
                "name": filename,
                "source": source,
                "size": file_size,
                "modified": pd.Timestamp.fromtimestamp(
                    os.path.getmtime(full_path)
                ).strftime("%d-%m-%Y %I:%M %p"),
                "download_url": url_for(
                    "download_dataset",
                    source=source,
                    filename=filename
                )
            })

    # SELECTED DATASET INFORMATION

    preview_html = None
    preview_error = None
    dataset_info = None
    missing_values = []

    selected_file = request.args.get("file", "")
    selected_source = request.args.get("source", "")

    if selected_file:

        folder = DATASET_FOLDERS.get(selected_source)

        if (
            folder
            and selected_file == os.path.basename(selected_file)
            and selected_file.lower().endswith(".csv")
        ):

            full_path = os.path.join(folder, selected_file)

            if os.path.isfile(full_path):

                try:
                    file_bytes = os.path.getsize(full_path)

                    preview_df = pd.read_csv(
                        full_path,
                        nrows=10,
                        encoding="utf-8-sig"
                    )

                    preview_html = preview_df.fillna("").to_html(
                        classes="data-table",
                        index=False,
                        border=0,
                        escape=True
                    )

                    # CHUNKED ANALYSIS FOR LARGE CSV FILES

                    total_rows = 0
                    missing_counts = pd.Series(
                        0,
                        index=preview_df.columns,
                        dtype="int64"
                    )

                    date_column = next(
                        (
                            column for column in preview_df.columns
                            if str(column).strip().lower() in (
                                "date",
                                "collision_date",
                                "accident_date"
                            )
                        ),
                        None
                    )

                    year_column = next(
                        (
                            column for column in preview_df.columns
                            if str(column).strip().lower() in (
                                "collision_year",
                                "data_year",
                                "year"
                            )
                        ),
                        None
                    )

                    date_min = None
                    date_max = None
                    year_min = None
                    year_max = None

                    for chunk in pd.read_csv(
                        full_path,
                        encoding="utf-8-sig",
                        chunksize=100000
                    ):

                        total_rows += len(chunk)

                        chunk_missing = chunk.isna().sum()

                        missing_counts = missing_counts.add(
                            chunk_missing,
                            fill_value=0
                        )

                        if date_column and date_column in chunk.columns:

                            parsed_dates = pd.to_datetime(
                                chunk[date_column],
                                errors="coerce"
                            ).dropna()

                            if not parsed_dates.empty:
                                current_min = parsed_dates.min()
                                current_max = parsed_dates.max()

                                date_min = (
                                    current_min if date_min is None
                                    else min(date_min, current_min)
                                )

                                date_max = (
                                    current_max if date_max is None
                                    else max(date_max, current_max)
                                )

                        if year_column and year_column in chunk.columns:

                            years = pd.to_numeric(
                                chunk[year_column],
                                errors="coerce"
                            ).dropna()

                            if not years.empty:
                                current_min = years.min()
                                current_max = years.max()

                                year_min = (
                                    current_min if year_min is None
                                    else min(year_min, current_min)
                                )

                                year_max = (
                                    current_max if year_max is None
                                    else max(year_max, current_max)
                                )

                    for column, count in missing_counts.items():

                        percentage = (
                            (count / total_rows) * 100
                            if total_rows else 0
                        )

                        missing_values.append({
                            "column": column,
                            "count": int(count),
                            "percentage": round(percentage, 2)
                        })

                    if date_min is not None:
                        date_range = (
                            f"{date_min.strftime('%Y-%m-%d')} to "
                            f"{date_max.strftime('%Y-%m-%d')}"
                        )
                    else:
                        date_range = "Not available"

                    if year_min is not None:
                        year_range = (
                            f"{int(year_min)} to {int(year_max)}"
                        )
                    else:
                        year_range = "Not available"

                    dataset_info = {
                        "name": selected_file,
                        "source": selected_source,
                        "size": (
                            f"{file_bytes / (1024 * 1024):.2f} MB"
                            if file_bytes >= 1024 * 1024
                            else f"{file_bytes / 1024:.2f} KB"
                        ),
                        "modified": pd.Timestamp.fromtimestamp(
                            os.path.getmtime(full_path)
                        ).strftime("%d-%m-%Y %I:%M %p"),
                        "rows": total_rows,
                        "columns": len(preview_df.columns),
                        "date_range": date_range,
                        "year_range": year_range
                    }

                except Exception as error:
                    preview_error = str(error)

    return render_template(
        "admin/datasets.html",
        datasets=datasets,
        preview_html=Markup(preview_html) if preview_html else None,
        selected_file=selected_file,
        selected_source=selected_source,
        preview_error=preview_error,
        dataset_info=dataset_info,
        missing_values=missing_values
    )


@app.route(
    "/admin/datasets/download/<source>/<path:filename>"
)
@role_required("admin")
def download_dataset(source, filename):

    folder = DATASET_FOLDERS.get(source)

    if (
        not folder
        or filename != os.path.basename(filename)
        or not filename.lower().endswith(".csv")
    ):
        abort(404)

    full_path = os.path.join(folder, filename)

    if not os.path.isfile(full_path):
        abort(404)

    log_activity(
        "DATASET_DOWNLOAD",
        f"Downloaded {filename} from {source}"
    )

    return send_from_directory(
        folder,
        filename,
        as_attachment=True
    )





# --------------------------------

# ADMIN ACTIVITY LOGS

@app.route("/admin/activity-logs")
@role_required("admin")
def admin_activity_logs():

    allowed_actions = [
        "ADMIN_LOGIN",
        "ADMIN_LOGOUT",
        "DATASET_UPLOAD",
        "DATASET_DOWNLOAD",
        "REPORT_EXPORT"
    ]

    selected_action = request.args.get("action", "ALL").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    if selected_action != "ALL" and selected_action not in allowed_actions:
        abort(400, description="Invalid activity action.")

    for date_value in (start_date, end_date):
        if date_value:
            try:
                datetime.strptime(date_value, "%Y-%m-%d")
            except ValueError:
                abort(400, description="Invalid date format.")

    if start_date and end_date and start_date > end_date:
        abort(400, description="Start date cannot be after end date.")

    conditions = []
    parameters = []

    if selected_action != "ALL":
        conditions.append("action = ?")
        parameters.append(selected_action)

    if start_date:
        conditions.append("date(created_at) >= date(?)")
        parameters.append(start_date)

    if end_date:
        conditions.append("date(created_at) <= date(?)")
        parameters.append(end_date)

    query = """
        SELECT id, user_id, username, action, details,
               ip_address, created_at
        FROM activity_logs
    """

    if conditions:
        query += " WHERE " + " AND ".join(conditions)

    query += " ORDER BY id DESC LIMIT 500"

    connection = get_database_connection()

    try:
        activities = connection.execute(
            query, parameters
        ).fetchall()

        total_activities = connection.execute(
            "SELECT COUNT(*) FROM activity_logs"
        ).fetchone()[0]

    finally:
        connection.close()

    return render_template(
        "admin/activity_logs.html",
        activities=activities,
        total_activities=total_activities,
        allowed_actions=allowed_actions,
        selected_action=selected_action,
        start_date=start_date,
        end_date=end_date
    )


# --------------------------------
# ADMIN REPORTS AND EXPORTS

def get_report_filters():

    connection = get_database_connection()

    try:
        available_years = [
            row["collision_year"]
            for row in connection.execute("""
                SELECT DISTINCT collision_year
                FROM accidents
                WHERE collision_year IS NOT NULL
                ORDER BY collision_year
            """).fetchall()
        ]
    finally:
        connection.close()

    selected_year = request.args.get("year", "").strip()
    start_date = request.args.get("start_date", "").strip()
    end_date = request.args.get("end_date", "").strip()

    if selected_year:
        try:
            selected_year = int(selected_year)
        except ValueError:
            abort(400, description="Invalid year.")

        if selected_year not in available_years:
            abort(400, description="Selected year is unavailable.")

    for value in (start_date, end_date):
        if value:
            try:
                datetime.strptime(value, "%Y-%m-%d")
            except ValueError:
                abort(400, description="Invalid date format.")

    if start_date and end_date and start_date > end_date:
        abort(400, description="Start date cannot be after end date.")

    return {
        "year": selected_year,
        "start_date": start_date,
        "end_date": end_date,
        "available_years": available_years
    }


def build_admin_reports(filters):

    connection = get_database_connection()

    try:

        reports = {}

        conditions = []
        parameters = []

        if filters["year"]:
            conditions.append("a.collision_year = ?")
            parameters.append(filters["year"])

        if filters["start_date"]:
            conditions.append("date(a.date) >= date(?)")
            parameters.append(filters["start_date"])

        if filters["end_date"]:
            conditions.append("date(a.date) <= date(?)")
            parameters.append(filters["end_date"])

        where_clause = (
            " WHERE " + " AND ".join(conditions)
            if conditions else ""
        )

        # 1. Accident summary

        row = connection.execute(f"""
            SELECT
                COUNT(*) AS total_accidents,
                COALESCE(SUM(CASE WHEN a.collision_severity = 1 THEN 1 ELSE 0 END), 0) AS fatal,
                COALESCE(SUM(CASE WHEN a.collision_severity = 2 THEN 1 ELSE 0 END), 0) AS serious,
                COALESCE(SUM(CASE WHEN a.collision_severity = 3 THEN 1 ELSE 0 END), 0) AS slight,
                COALESCE(SUM(a.number_of_casualties), 0) AS casualties,
                COALESCE(SUM(a.number_of_vehicles), 0) AS vehicles,
                MIN(a.collision_year) AS first_year,
                MAX(a.collision_year) AS latest_year
            FROM accidents a
            {where_clause}
        """, parameters).fetchone()

        reports["summary"] = {
            "title": "Accident Summary",
            "headers": ["Metric", "Value"],
            "rows": [
                ["Total Accidents", row["total_accidents"]],
                ["Fatal Accidents", row["fatal"]],
                ["Serious Accidents", row["serious"]],
                ["Slight Accidents", row["slight"]],
                ["Total Casualties", row["casualties"]],
                ["Total Vehicles Involved", row["vehicles"]],
                ["First Dataset Year", row["first_year"] or "N/A"],
                ["Latest Dataset Year", row["latest_year"] or "N/A"]
            ]
        }

        # 2. Year-wise report

        yearly = connection.execute(f"""
            SELECT
                a.collision_year,
                COUNT(*) AS total_accidents,
                SUM(CASE WHEN a.collision_severity = 1 THEN 1 ELSE 0 END) AS fatal,
                SUM(CASE WHEN a.collision_severity = 2 THEN 1 ELSE 0 END) AS serious,
                SUM(CASE WHEN a.collision_severity = 3 THEN 1 ELSE 0 END) AS slight,
                SUM(a.number_of_casualties) AS casualties,
                SUM(a.number_of_vehicles) AS vehicles
            FROM accidents a
            {where_clause}
            GROUP BY a.collision_year
            ORDER BY a.collision_year
        """, parameters).fetchall()

        reports["yearly"] = {
            "title": "Year-wise Accident Report",
            "headers": [
                "Year", "Accidents", "Fatal",
                "Serious", "Slight", "Casualties", "Vehicles"
            ],
            "rows": [
                [
                    r["collision_year"], r["total_accidents"],
                    r["fatal"], r["serious"], r["slight"],
                    r["casualties"], r["vehicles"]
                ]
                for r in yearly
            ]
        }

        # 3. Severity report

        severity = connection.execute(f"""
            SELECT
                a.collision_severity,
                COUNT(*) AS total
            FROM accidents a
            {where_clause}
            GROUP BY a.collision_severity
            ORDER BY a.collision_severity
        """, parameters).fetchall()

        severity_names = {
            1: "Fatal",
            2: "Serious",
            3: "Slight"
        }

        reports["severity"] = {
            "title": "Accident Severity Distribution",
            "headers": ["Severity", "Accident Count"],
            "rows": [
                [
                    severity_names.get(r["collision_severity"], "Unknown"),
                    r["total"]
                ]
                for r in severity
            ]
        }

        # 4. Casualty report, linked to filtered accidents

        casualty = connection.execute(f"""
            SELECT
                c.casualty_severity,
                COUNT(*) AS total
            FROM casualties c
            INNER JOIN accidents a
                ON c.collision_index = a.collision_index
            {where_clause}
            GROUP BY c.casualty_severity
            ORDER BY c.casualty_severity
        """, parameters).fetchall()

        reports["casualties"] = {
            "title": "Casualty Analysis",
            "headers": ["Casualty Severity Code", "Casualties"],
            "rows": [
                [r["casualty_severity"], r["total"]]
                for r in casualty
            ]
        }

        # 5. Vehicle report, linked to filtered accidents

        vehicle = connection.execute(f"""
            SELECT
                v.vehicle_type,
                COUNT(*) AS total
            FROM vehicles v
            INNER JOIN accidents a
                ON v.collision_index = a.collision_index
            {where_clause}
            GROUP BY v.vehicle_type
            ORDER BY total DESC
            LIMIT 20
        """, parameters).fetchall()

        reports["vehicles"] = {
            "title": "Vehicle Type Analysis",
            "headers": ["Vehicle Type Code", "Vehicle Count"],
            "rows": [
                [r["vehicle_type"], r["total"]]
                for r in vehicle
            ]
        }

        return reports

    finally:
        connection.close()


@app.route("/admin/reports")
@role_required("admin")
def admin_reports():

    filters = get_report_filters()
    reports = build_admin_reports(filters)

    filter_args = {
        key: value
        for key, value in filters.items()
        if key in ("year", "start_date", "end_date") and value
    }

    return render_template(
        "admin/reports.html",
        reports=reports,
        filters=filters,
        filter_args=filter_args
    )


@app.route("/admin/reports/export/<report_type>/<file_format>")
@role_required("admin")
def export_admin_report(report_type, file_format):

    if report_type not in (
        "summary", "yearly", "severity", "casualties", "vehicles"
    ):
        abort(404)

    if file_format not in ("csv", "pdf"):
        abort(404)

    filters = get_report_filters()
    reports = build_admin_reports(filters)
    report = reports[report_type]

    filename = report_type + "_report"

    if file_format == "csv":

        output = io.StringIO()
        writer = csv.writer(output)

        writer.writerow(report["headers"])
        writer.writerows(report["rows"])

        memory_file = io.BytesIO(
            output.getvalue().encode("utf-8-sig")
        )

        log_activity(
            "REPORT_EXPORT",
            f"Exported {report_type} report as CSV; "
            f"year={filters['year']}; "
            f"start={filters['start_date']}; "
            f"end={filters['end_date']}"
        )

        return send_file(
            memory_file,
            mimetype="text/csv",
            as_attachment=True,
            download_name=filename + ".csv"
        )

    memory_file = io.BytesIO()

    document = SimpleDocTemplate(
        memory_file,
        pagesize=landscape(A4),
        rightMargin=30,
        leftMargin=30,
        topMargin=35,
        bottomMargin=35
    )

    styles = getSampleStyleSheet()

    elements = [
        Paragraph("Traffic Accident Analysis", styles["Title"]),
        Spacer(1, 10),
        Paragraph(report["title"], styles["Heading2"]),
        Spacer(1, 10)
    ]

    filter_description = []

    if filters["year"]:
        filter_description.append("Year: " + str(filters["year"]))

    if filters["start_date"]:
        filter_description.append("From: " + filters["start_date"])

    if filters["end_date"]:
        filter_description.append("To: " + filters["end_date"])

    if filter_description:
        elements.append(
            Paragraph(" | ".join(filter_description), styles["Normal"])
        )
        elements.append(Spacer(1, 10))

    table_data = [report["headers"]] + report["rows"]

    pdf_table = Table(table_data, repeatRows=1)

    pdf_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#173b6c")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#eef3f8")
        ]),
        ("PADDING", (0, 0), (-1, -1), 7),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE")
    ]))

    elements.append(pdf_table)

    document.build(elements)
    memory_file.seek(0)

    log_activity(
        "REPORT_EXPORT",
        f"Exported {report_type} report as PDF; "
        f"year={filters['year']}; "
        f"start={filters['start_date']}; "
        f"end={filters['end_date']}"
    )

    return send_file(
        memory_file,
        mimetype="application/pdf",
        as_attachment=True,
        download_name=filename + ".pdf"
    )




@app.route("/hotspots")
@login_required
def hotspots():

    map_folder = os.path.abspath("reports/hotspots")
    map_file = os.path.join(map_folder, "accident_hotspot_map.html")

    if not os.path.isfile(map_file):
        abort(404, description="Hotspot map has not been generated.")

    return render_template("admin/hotspots.html")


@app.route("/hotspots/map")
@login_required
def hotspot_map_file():

    map_folder = os.path.abspath("reports/hotspots")
    map_file = os.path.join(map_folder, "accident_hotspot_map.html")

    if not os.path.isfile(map_file):
        abort(404, description="Hotspot map has not been generated.")

    return send_from_directory(
        map_folder,
        "accident_hotspot_map.html"
    )





# --------------------------------
# ADVANCED ANALYTICS
# --------------------------------

@app.route("/advanced-analytics")
@login_required
def advanced_analytics():

    forecast_path = os.path.join(
        "reports", "accident_forecasting",
        "accident_forecast_2027.csv"
    )

    forecast_metrics_path = os.path.join(
        "reports", "accident_forecasting",
        "forecast_accuracy_metrics.csv"
    )

    model_metrics_path = os.path.join(
        "reports", "accident_prediction",
        "model_metrics.csv"
    )

    classification_path = os.path.join(
        "reports", "accident_prediction",
        "classification_report.csv"
    )

    weather_path = os.path.join(
        "reports", "weather",
        "yearly_weather_summary.csv"
    )

    traffic_metrics_path = os.path.join(
        "reports", "traffic_flow",
        "traffic_flow_metrics.csv"
    )

    traffic_predictions_path = os.path.join(
        "reports", "traffic_flow",
        "traffic_flow_predictions.csv"
    )

    def read_csv_if_available(path, **kwargs):
        if os.path.isfile(path):
            return pd.read_csv(path, **kwargs)
        return pd.DataFrame()

    forecast_df = read_csv_if_available(forecast_path)
    forecast_metrics_df = read_csv_if_available(forecast_metrics_path)
    model_metrics_df = read_csv_if_available(model_metrics_path)
    classification_df = read_csv_if_available(
        classification_path, index_col=0
    )
    weather_df = read_csv_if_available(weather_path)

    # Bengaluru historical weather reports
    bengaluru_yearly_path = os.path.join(
        "reports", "bengaluru",
        "bengaluru_weather_yearly.csv"
    )

    bengaluru_monthly_path = os.path.join(
        "reports", "bengaluru",
        "bengaluru_weather_monthly.csv"
    )

    bengaluru_yearly_df = read_csv_if_available(
        bengaluru_yearly_path
    )

    bengaluru_monthly_df = read_csv_if_available(
        bengaluru_monthly_path
    )

    bengaluru_yearly = []
    if not bengaluru_yearly_df.empty:
        bengaluru_yearly = (
            bengaluru_yearly_df.tail(15)
            .fillna("")
            .to_dict(orient="records")
        )

    bengaluru_monthly = []
    if not bengaluru_monthly_df.empty:
        bengaluru_monthly = (
            bengaluru_monthly_df.fillna("")
            .to_dict(orient="records")
        )

    traffic_metrics_df = read_csv_if_available(traffic_metrics_path)
    traffic_predictions_df = read_csv_if_available(
        traffic_predictions_path
    )

    forecast = []
    if not forecast_df.empty:
        forecast = forecast_df.fillna("").to_dict(orient="records")

    forecast_metrics = {}
    if not forecast_metrics_df.empty:
        forecast_metrics = dict(zip(
            forecast_metrics_df["Metric"],
            forecast_metrics_df["Value"]
        ))

    model_metrics = {}
    if not model_metrics_df.empty:
        model_metrics = dict(zip(
            model_metrics_df["Metric"],
            model_metrics_df["Value"]
        ))

    classification = []
    if not classification_df.empty:
        classification = [
            {
                "class_name": str(index),
                "precision": row.get("precision", ""),
                "recall": row.get("recall", ""),
                "f1_score": row.get("f1-score", ""),
                "support": row.get("support", "")
            }
            for index, row in classification_df.iterrows()
            if str(index).strip() in {"1", "2", "3"}
        ]

    weather_summary = []
    if not weather_df.empty:
        weather_df["Year"] = pd.to_numeric(
            weather_df["Year"], errors="coerce"
        )
        weather_df = weather_df.dropna(subset=["Year"])
        weather_summary = (
            weather_df.sort_values(["City", "Year"])
            .groupby("City", group_keys=False)
            .tail(5)
            .to_dict(orient="records")
        )

    traffic_flow_metrics = {}
    if not traffic_metrics_df.empty:
        traffic_flow_metrics = dict(zip(
            traffic_metrics_df["Metric"],
            traffic_metrics_df["Value"]
        ))

    traffic_flow_predictions = []
    if not traffic_predictions_df.empty:
        traffic_predictions_df = traffic_predictions_df.tail(30).copy()
        traffic_flow_predictions = (
            traffic_predictions_df.fillna("").to_dict(orient="records")
        )

    return render_template(
        "advanced_analytics.html",
        forecast=forecast,
        forecast_metrics=forecast_metrics,
        model_metrics=model_metrics,
        classification=classification,
        weather_summary=weather_summary,
        bengaluru_yearly=bengaluru_yearly,
        bengaluru_monthly=bengaluru_monthly,
        traffic_flow_metrics=traffic_flow_metrics,
        traffic_flow_predictions=traffic_flow_predictions
    )


# --------------------------------
# APPLICATION START
# --------------------------------

if __name__ == "__main__":

    app.run(debug=True)
