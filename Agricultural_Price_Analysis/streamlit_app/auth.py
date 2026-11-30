import streamlit as st
import sqlite3
import hashlib
import secrets
import hmac
from pathlib import Path

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "users.db"


def get_connection():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    return sqlite3.connect(DB_PATH)


def initialize_database():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                full_name TEXT NOT NULL,
                username TEXT NOT NULL UNIQUE,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                salt TEXT NOT NULL
            )
        """)


def hash_password(password, salt):
    return hashlib.pbkdf2_hmac(
        "sha256",
        password.encode("utf-8"),
        bytes.fromhex(salt),
        600000
    ).hex()


def register_user(full_name, username, email, password):
    salt = secrets.token_hex(16)
    password_hash = hash_password(password, salt)

    try:
        with get_connection() as conn:
            conn.execute("""
                INSERT INTO users
                (full_name, username, email, password_hash, salt)
                VALUES (?, ?, ?, ?, ?)
            """, (full_name, username, email, password_hash, salt))
        return True, "Registration successful! Please log in."

    except sqlite3.IntegrityError:
        return False, "Username or email already registered."


def verify_user(username, password):
    with get_connection() as conn:
        user = conn.execute("""
            SELECT full_name, username, password_hash, salt
            FROM users
            WHERE username = ?
        """, (username,)).fetchone()

    if not user:
        return None

    full_name, saved_username, saved_hash, salt = user
    entered_hash = hash_password(password, salt)

    if hmac.compare_digest(entered_hash, saved_hash):
        return {
            "full_name": full_name,
            "username": saved_username
        }

    return None


def show_authentication():
    initialize_database()

    if "authenticated" not in st.session_state:
        st.session_state.authenticated = False

    if st.session_state.authenticated:
        with st.sidebar:
            st.success(
                f"Welcome, {st.session_state.full_name}"
            )

            if st.button("Logout", use_container_width=True):
                st.session_state.authenticated = False
                st.session_state.username = None
                st.session_state.full_name = None
                st.rerun()

        return True

    st.title("🌾 Agricultural Price Analysis")
    st.subheader("Welcome! Login or create your account.")

    login_tab, register_tab = st.tabs(["Login", "Register"])

    with login_tab:
        st.markdown("### Login to your account")

        with st.form("login_form"):
            username = st.text_input("Username")
            password = st.text_input(
                "Password",
                type="password"
            )
            login_submit = st.form_submit_button(
                "Login",
                use_container_width=True
            )

        if login_submit:
            user = verify_user(username.strip(), password)

            if user:
                st.session_state.authenticated = True
                st.session_state.username = user["username"]
                st.session_state.full_name = user["full_name"]
                st.success("Login successful!")
                st.rerun()
            else:
                st.error("Invalid username or password.")

    with register_tab:
        st.markdown("### Create a new account")

        with st.form("register_form"):
            full_name = st.text_input("Full Name")
            new_username = st.text_input("Choose Username")
            email = st.text_input("Email Address")
            new_password = st.text_input(
                "Create Password",
                type="password"
            )
            confirm_password = st.text_input(
                "Confirm Password",
                type="password"
            )

            register_submit = st.form_submit_button(
                "Register",
                use_container_width=True
            )

        if register_submit:
            if not all([
                full_name.strip(),
                new_username.strip(),
                email.strip(),
                new_password,
                confirm_password
            ]):
                st.error("Please fill in all fields.")

            elif "@" not in email or "." not in email:
                st.error("Please enter a valid email address.")

            elif len(new_password) < 8:
                st.error("Password must contain at least 8 characters.")

            elif new_password != confirm_password:
                st.error("Passwords do not match.")

            else:
                success, message = register_user(
                    full_name.strip(),
                    new_username.strip(),
                    email.strip().lower(),
                    new_password
                )

                if success:
                    st.success(message)
                    st.info("Open the Login tab to sign in.")
                else:
                    st.error(message)

    return False
