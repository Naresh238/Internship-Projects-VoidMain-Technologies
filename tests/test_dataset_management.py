import io
import os
import uuid
import unittest

os.environ.setdefault("FLASK_SECRET_KEY", "traffic-diagnostic-key")

import app


class DatasetManagementTests(unittest.TestCase):

    def setUp(self):
        app.app.config["TESTING"] = True
        self.client = app.app.test_client()
        self.created_files = []

    def tearDown(self):
        for path in self.created_files:
            if os.path.exists(path):
                os.remove(path)

    def login(self, role):
        with self.client.session_transaction() as session:
            session["user_id"] = 1 if role == "admin" else 2
            session["role"] = role
            session["username"] = "TestAdmin" if role == "admin" else "TestUser"

    def upload_file(self, filename, content):
        path = os.path.join(app.UPLOAD_FOLDER, filename)
        self.created_files.append(path)

        return self.client.post(
            "/admin/datasets",
            data={"dataset": (io.BytesIO(content), filename)},
            content_type="multipart/form-data",
            follow_redirects=True
        )

    def test_guest_cannot_access_dataset_page(self):
        response = self.client.get("/admin/datasets")
        self.assertEqual(response.status_code, 302)

    def test_normal_user_cannot_access_dataset_page(self):
        self.login("user")
        response = self.client.get("/admin/datasets")
        self.assertEqual(response.status_code, 403)

    def test_admin_can_access_dataset_page(self):
        self.login("admin")
        response = self.client.get("/admin/datasets")
        self.assertEqual(response.status_code, 200)

    def test_valid_csv_upload(self):
        self.login("admin")
        filename = f"automated_valid_{uuid.uuid4().hex}.csv"
        content = b"year,location,severity\n2024,London,2\n2025,Manchester,1\n"

        response = self.upload_file(filename, content)
        html = response.get_data(as_text=True).lower()

        self.assertEqual(response.status_code, 200)
        self.assertIn("uploaded successfully", html)

    def test_invalid_csv_is_rejected(self):
        self.login("admin")
        filename = f"automated_invalid_{uuid.uuid4().hex}.csv"
        content = b'year,location\n2024,"unterminated\n'

        response = self.upload_file(filename, content)
        html = response.get_data(as_text=True).lower()

        self.assertEqual(response.status_code, 200)
        self.assertIn("csv upload failed", html)

    def test_non_csv_file_is_rejected(self):
        self.login("admin")
        filename = f"automated_wrong_{uuid.uuid4().hex}.txt"
        content = b"name,value\nTest,10\n"

        response = self.upload_file(filename, content)
        html = response.get_data(as_text=True).lower()

        self.assertEqual(response.status_code, 200)
        self.assertIn("only csv files are allowed", html)

    def test_empty_csv_is_rejected(self):
        self.login("admin")
        filename = f"automated_empty_{uuid.uuid4().hex}.csv"

        response = self.upload_file(filename, b"")
        html = response.get_data(as_text=True).lower()

        self.assertIn("csv upload failed", html)

    def test_headers_only_csv_is_rejected(self):
        self.login("admin")
        filename = f"automated_headers_{uuid.uuid4().hex}.csv"

        response = self.upload_file(filename, b"name,value\n")
        html = response.get_data(as_text=True).lower()

        self.assertIn("csv upload failed", html)

    def test_duplicate_column_names_are_rejected(self):
        self.login("admin")
        filename = f"automated_duplicate_columns_{uuid.uuid4().hex}.csv"
        content = b"name,name\nAlice,25\nBob,30\n"

        response = self.upload_file(filename, content)
        html = response.get_data(as_text=True).lower()

        self.assertIn("csv upload failed", html)
        self.assertIn("duplicate column names", html)

    def test_duplicate_filename_is_rejected(self):
        self.login("admin")

        filename = f"automated_existing_{uuid.uuid4().hex}.csv"
        path = os.path.join(app.UPLOAD_FOLDER, filename)
        self.created_files.append(path)

        with open(path, "w", encoding="utf-8") as file:
            file.write("name,value\nExisting,10\n")

        response = self.upload_file(
            filename,
            b"name,value\nNew,20\n"
        )
        html = response.get_data(as_text=True).lower()

        self.assertIn("already exists", html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
