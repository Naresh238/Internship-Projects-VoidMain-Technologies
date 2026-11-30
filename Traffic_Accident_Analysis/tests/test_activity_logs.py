import os
import uuid
import unittest
from datetime import datetime

os.environ.setdefault("FLASK_SECRET_KEY", "traffic-diagnostic-key")

import app
from flask import session


class ActivityLogsTests(unittest.TestCase):

    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()
        self.token = "activity_test_" + uuid.uuid4().hex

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

    def create_activity(self, action="ADMIN_LOGIN"):
        with app.app.test_request_context("/test-activity"):
            session["user_id"] = 1
            session["role"] = "admin"
            session["username"] = "TestAdmin"

            app.log_activity(
                action,
                f"Automated activity test {self.token}"
            )

    def test_guest_cannot_access_activity_logs(self):
        response = self.client.get("/admin/activity-logs")
        self.assertEqual(response.status_code, 302)

    def test_normal_user_cannot_access_activity_logs(self):
        self.login("user")

        response = self.client.get("/admin/activity-logs")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_activity_logs(self):
        self.login("admin")

        response = self.client.get("/admin/activity-logs")

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            "activity",
            response.get_data(as_text=True).lower()
        )

    def test_activity_is_saved_to_database(self):
        self.create_activity()

        connection = app.get_database_connection()

        try:
            record = connection.execute(
                """
                SELECT username, action, details
                FROM activity_logs
                WHERE details LIKE ?
                ORDER BY id DESC
                LIMIT 1
                """,
                (f"%{self.token}%",)
            ).fetchone()
        finally:
            connection.close()

        self.assertIsNotNone(record)
        self.assertEqual(record["username"], "TestAdmin")
        self.assertEqual(record["action"], "ADMIN_LOGIN")
        self.assertIn(self.token, record["details"])

    def test_action_filter_displays_matching_activity(self):
        self.login("admin")
        self.create_activity("ADMIN_LOGIN")

        response = self.client.get(
            "/admin/activity-logs?action=ADMIN_LOGIN"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.token,
            response.get_data(as_text=True)
        )

    def test_date_filter_displays_matching_activity(self):
        self.login("admin")
        self.create_activity()

        today = datetime.now().strftime("%Y-%m-%d")

        response = self.client.get(
            f"/admin/activity-logs?start_date={today}&end_date={today}"
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn(
            self.token,
            response.get_data(as_text=True)
        )

    def test_invalid_action_is_rejected(self):
        self.login("admin")

        response = self.client.get(
            "/admin/activity-logs?action=INVALID"
        )

        self.assertEqual(response.status_code, 400)

    def test_invalid_date_is_rejected(self):
        self.login("admin")

        response = self.client.get(
            "/admin/activity-logs?start_date=invalid"
        )

        self.assertEqual(response.status_code, 400)

    def test_reversed_date_range_is_rejected(self):
        self.login("admin")

        response = self.client.get(
            "/admin/activity-logs"
            "?start_date=2026-11-30&end_date=2026-11-01"
        )

        self.assertEqual(response.status_code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
