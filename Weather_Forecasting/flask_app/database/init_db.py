from database.models import db, User
from werkzeug.security import generate_password_hash

def initialize_database(app):
    with app.app_context():
        db.create_all()
        admin = User.query.filter_by(email="admin@weather.local").first()

        if admin is None:
            admin = User(
                name="System Administrator",
                email="admin@weather.local",
                password_hash=generate_password_hash("ChangeMe@123"),
                user_type="Admin",
                status="Active"
            )
            db.session.add(admin)
            db.session.commit()

        print("Database initialized successfully.")
