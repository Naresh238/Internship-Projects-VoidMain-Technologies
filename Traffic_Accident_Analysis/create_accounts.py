
import os
import sqlite3
from getpass import getpass
from werkzeug.security import generate_password_hash

DATABASE = os.environ.get(
    "DATABASE_PATH",
    os.path.join("database", "traffic_accidents.db")
)


def create_account(username, password, role):

    connection = sqlite3.connect(DATABASE)

    try:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS app_users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL
                    CHECK(role IN ('admin', 'user'))
            )
        """)

        connection.execute("""
            INSERT INTO app_users (username, password_hash, role)
            VALUES (?, ?, ?)
        """, (
            username,
            generate_password_hash(password),
            role
        ))

        connection.commit()
        print(f"{role.capitalize()} account created successfully.")

    except sqlite3.IntegrityError:
        print(f"Username '{username}' already exists.")

    finally:
        connection.close()


def main():

    print("\nTRAFFIC ACCIDENT ANALYSIS")
    print("ACCOUNT CREATION")
    print("--------------------------")

    for role in ["admin", "user"]:

        print(f"\nCreate {role.upper()} account")

        username = input("Enter username: ").strip()

        if not username:
            print("Username cannot be empty.")
            return

        password = getpass("Enter password: ")

        if len(password) < 8:
            print("Password must contain at least 8 characters.")
            return

        confirm_password = getpass("Confirm password: ")

        if password != confirm_password:
            print("Passwords do not match.")
            return

        create_account(username, password, role)


if __name__ == "__main__":
    main()
