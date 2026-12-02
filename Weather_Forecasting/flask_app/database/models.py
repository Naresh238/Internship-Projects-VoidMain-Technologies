from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from flask_login import UserMixin

db = SQLAlchemy()

class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    user_type = db.Column(db.String(20), nullable=False, default="User")
    registered_date = db.Column(db.DateTime, default=datetime.utcnow)
    status = db.Column(db.String(20), default="Active")

class Location(db.Model):
    __tablename__ = "locations"
    id = db.Column(db.Integer, primary_key=True)
    city_name = db.Column(db.String(100), unique=True, nullable=False)
    state_name = db.Column(db.String(100))
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    grid_latitude = db.Column(db.Float)
    grid_longitude = db.Column(db.Float)

class WeatherRecord(db.Model):
    __tablename__ = "weather_records"
    id = db.Column(db.Integer, primary_key=True)
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"), nullable=False)
    observation_date = db.Column(db.Date, nullable=False, index=True)
    maximum_temperature = db.Column(db.Float)
    minimum_temperature = db.Column(db.Float)
    average_temperature = db.Column(db.Float)
    rainfall = db.Column(db.Float)
    source = db.Column(db.String(100))
    location = db.relationship("Location", backref="weather_records")
    __table_args__ = (db.UniqueConstraint("location_id", "observation_date"),)

class MLModel(db.Model):
    __tablename__ = "ml_models"
    id = db.Column(db.Integer, primary_key=True)
    model_name = db.Column(db.String(150), nullable=False)
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"))
    forecast_horizon = db.Column(db.Integer, nullable=False)
    model_path = db.Column(db.String(500), nullable=False)
    preprocessing_path = db.Column(db.String(500))
    evaluation_rmse = db.Column(db.Float)
    status = db.Column(db.String(30), default="Available")
    location = db.relationship("Location", backref="ml_models")

class TemperatureForecast(db.Model):
    __tablename__ = "temperature_forecasts"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    location_id = db.Column(db.Integer, db.ForeignKey("locations.id"), nullable=False)
    model_id = db.Column(db.Integer, db.ForeignKey("ml_models.id"), nullable=False)
    forecast_origin_date = db.Column(db.Date, nullable=False)
    forecast_date = db.Column(db.Date, nullable=False)
    predicted_temperature = db.Column(db.Float, nullable=False)
    generated_date = db.Column(db.DateTime, default=datetime.utcnow)
    user = db.relationship("User")
    location = db.relationship("Location")
    model = db.relationship("MLModel")
