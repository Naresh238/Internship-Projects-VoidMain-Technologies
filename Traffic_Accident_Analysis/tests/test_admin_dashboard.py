import os
import uuid
import unittest

os.environ.setdefault("FLASK_SECRET_KEY", "traffic-diagnostic-key")

import app
from flask import session


class AdminDashboardTests(unittest.TestCase):

    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()
        self.token = "dashboard_test_" + uuid.uuid4().hex

    def tearDown(self):
        connection = app.get_database_connection()
        try:
            connection.execute(
                "DELETE FROM activity_logs WHERE details LIKE ?",
                (f"%{self.token}%",)
            )
            connection.commit()
        finally:
            connection.close()

    def login(self, role):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1 if role == "admin" else 2
            user_session["role"] = role
            user_session["username"] = (
                "TestAdmin" if role == "admin" else "TestUser"
            )

    def create_activity(self):
        with app.app.test_request_context("/test-dashboard"):
            session["user_id"] = 1
            session["role"] = "admin"
            session["username"] = "TestAdmin"

            app.log_activity(
                "ADMIN_LOGIN",
                f"Dashboard test activity {self.token}"
            )

    def test_guest_cannot_access_admin_dashboard(self):
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 302)

    def test_normal_user_cannot_access_admin_dashboard(self):
        self.login("user")
        response = self.client.get("/admin/dashboard")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_dashboard(self):
        self.login("admin")
        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 200)

    def test_dashboard_renders_charts_and_recent_activity_panel(self):
        self.login("admin")
        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 200)

        page = response.get_data(as_text=True)

        self.assertIn("casualtyVehicleChart", page)
        self.assertIn("Recent Admin Activities", page)
        self.assertIn("View All Activities", page)

    def test_dashboard_displays_recent_admin_activity(self):
        self.login("admin")
        self.create_activity()

        response = self.client.get("/admin/dashboard")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.token,
            response.get_data(as_text=True)
        )


if __name__ == "__main__":
    unittest.main()
