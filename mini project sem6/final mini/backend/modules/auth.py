"""
auth.py — User Authentication Module for Smart Fit
====================================================
Provides:
  - UserManager : register, authenticate, fetch user
  - SmartFitUser : Flask-Login compatible User class

Uses werkzeug password hashing (no extra dependency beyond Flask).
All data stored in SQLite via database.py.

Usage:
    from modules.auth import UserManager, SmartFitUser
    manager = UserManager()
    user = manager.register("alice", "alice@example.com", "secret123")
    user = manager.login("alice", "secret123")
"""

import logging
from dataclasses import dataclass
from typing import Optional

from werkzeug.security import generate_password_hash, check_password_hash
from flask_login import UserMixin

from database import get_db

log = logging.getLogger(__name__)


# ── Flask-Login compatible user class ────────────────────────────────────────

class SmartFitUser(UserMixin):
    """Represents an authenticated user, compatible with Flask-Login."""

    def __init__(self, id: int, username: str, email: str):
        self.id       = id
        self.username = username
        self.email    = email

    @property
    def display_name(self) -> str:
        """Short display name for the UI."""
        return self.username.capitalize()

    def to_dict(self) -> dict:
        return {
            "id"      : self.id,
            "username": self.username,
            "email"   : self.email,
        }


# ── User Manager ─────────────────────────────────────────────────────────────

class UserManager:
    """Handles user creation, authentication, and lookup against SQLite."""

    # ── Registration ─────────────────────────────────────────────────────

    def register(self, username: str, email: str, password: str) -> dict:
        """
        Create a new user account.

        Returns:
            { success: bool, user: SmartFitUser | None, message: str }
        """
        username = username.strip()
        email    = email.strip().lower()

        # ── Basic validation ──────────────────────────────────────────────
        if len(username) < 3:
            return {"success": False, "message": "Username must be at least 3 characters."}
        if len(password) < 6:
            return {"success": False, "message": "Password must be at least 6 characters."}
        if "@" not in email:
            return {"success": False, "message": "Invalid email address."}

        pw_hash = generate_password_hash(password)

        db = get_db()
        try:
            cursor = db.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, pw_hash),
            )
            db.commit()
            user = SmartFitUser(id=cursor.lastrowid, username=username, email=email)
            log.info("New user registered: %s (id=%s)", username, user.id)
            return {"success": True, "user": user, "message": f"Welcome, {username}!"}
        except Exception as e:
            error_msg = str(e)
            if "UNIQUE constraint failed: users.username" in error_msg:
                return {"success": False, "message": "Username already taken."}
            if "UNIQUE constraint failed: users.email" in error_msg:
                return {"success": False, "message": "Email already registered."}
            log.error("Registration error: %s", e)
            return {"success": False, "message": "Registration failed. Please try again."}
        finally:
            db.close()

    # ── Login ─────────────────────────────────────────────────────────────

    def authenticate(self, username_or_email: str, password: str) -> dict:
        """
        Verify credentials.

        Returns:
            { success: bool, user: SmartFitUser | None, message: str }
        """
        identifier = username_or_email.strip()

        db = get_db()
        try:
            # Allow login by username OR email
            row = db.execute(
                "SELECT id, username, email, password_hash FROM users "
                "WHERE username = ? OR email = ?",
                (identifier, identifier.lower()),
            ).fetchone()

            if row is None:
                return {"success": False, "message": "User not found."}

            if not check_password_hash(row["password_hash"], password):
                return {"success": False, "message": "Incorrect password."}

            user = SmartFitUser(id=row["id"], username=row["username"], email=row["email"])
            return {"success": True, "user": user, "message": f"Welcome back, {user.display_name}!"}
        finally:
            db.close()

    # ── Lookup ────────────────────────────────────────────────────────────

    def get_by_id(self, user_id: int) -> Optional[SmartFitUser]:
        """Load a user by primary key (used by Flask-Login loader)."""
        db = get_db()
        try:
            row = db.execute(
                "SELECT id, username, email FROM users WHERE id = ?", (user_id,)
            ).fetchone()
            if row is None:
                return None
            return SmartFitUser(id=row["id"], username=row["username"], email=row["email"])
        finally:
            db.close()
