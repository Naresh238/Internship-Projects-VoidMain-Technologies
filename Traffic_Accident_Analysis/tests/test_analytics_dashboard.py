import os
import unittest

os.environ.setdefault("FLASK_SECRET_KEY", "traffic-diagnostic-key")

import app


class AnalyticsDashboardTests(unittest.TestCase):

    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()

    def login(self):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = "admin"
            user_session["username"] = "TestAdmin"

    def test_guest_cannot_access_analytics_dashboard(self):
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 302)

    def test_logged_in_user_can_access_analytics_dashboard(self):
        self.login()
        response = self.client.get("/dashboard")
        self.assertEqual(response.status_code, 200)

    def test_analytics_dashboard_contains_accident_statistics(self):
        self.login()
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        page = response.get_data(as_text=True).lower()

        self.assertIn("accidents", page)
        self.assertIn("casualties", page)
        self.assertIn("vehicles", page)

    def test_analytics_dashboard_renders_plotly_charts(self):
        self.login()
        response = self.client.get("/dashboard")

        self.assertEqual(response.status_code, 200)

        page = response.get_data(as_text=True)

        self.assertIn("plotly", page.lower())
        self.assertIn("Yearly Accident Trends", page)
        self.assertIn("Monthly Accident Trends", page)


if __name__ == "__main__":
    unittest.main()
