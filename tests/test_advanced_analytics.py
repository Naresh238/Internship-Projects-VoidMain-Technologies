import os
import unittest

os.environ.setdefault("FLASK_SECRET_KEY", "traffic-diagnostic-key")

import app


class AdvancedAnalyticsTests(unittest.TestCase):

    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()

    def login(self, role):
        with self.client.session_transaction() as user_session:
            user_session["user_id"] = 1
            user_session["role"] = role
            user_session["username"] = "TestUser"

    def test_guest_cannot_access_advanced_analytics(self):
        response = self.client.get("/advanced-analytics")

        self.assertEqual(response.status_code, 302)
        self.assertIn("/login", response.location)

    def test_normal_user_can_access_advanced_analytics(self):
        self.login("user")

        response = self.client.get("/advanced-analytics")

        self.assertEqual(response.status_code, 200)

    def test_admin_can_access_advanced_analytics(self):
        self.login("admin")

        response = self.client.get("/advanced-analytics")

        self.assertEqual(response.status_code, 200)

    def test_forecast_section_is_displayed(self):
        self.login("user")

        response = self.client.get("/advanced-analytics")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("2027 Accident Count Forecast", page)

    def test_severity_classification_is_displayed(self):
        self.login("user")

        response = self.client.get("/advanced-analytics")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Accident Severity Classification", page)
        self.assertIn("54.96%", page)
        self.assertNotIn("macro avg", page)

    def test_weather_analysis_is_displayed(self):
        self.login("user")

        response = self.client.get("/advanced-analytics")
        page = response.get_data(as_text=True)

        self.assertEqual(response.status_code, 200)
        self.assertIn("Historical Weather Analysis", page)
        self.assertIn("Bengaluru", page)
        self.assertIn("Chennai", page)


if __name__ == "__main__":
    unittest.main()
