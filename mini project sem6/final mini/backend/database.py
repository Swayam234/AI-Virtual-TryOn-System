"""
database.py — SQLite Database Initializer for Smart Fit
========================================================
Creates and manages three tables:
  - users       : Authentication (username, email, hashed password)
  - favorites   : Saved clothing items per user
  - closet      : User-uploaded personal clothing items

Usage:
    from database import init_db, get_db
    init_db()          # Call once at startup
    db = get_db()      # Returns a sqlite3 connection
"""

import sqlite3
import logging
from pathlib import Path

log = logging.getLogger(__name__)

# ── Path to the database file ─────────────────────────────────────────────
DB_PATH = Path(__file__).parent / "smartfit.db"


def get_db() -> sqlite3.Connection:
    """Return a new SQLite connection with row_factory set to Row."""
    conn = sqlite3.connect(str(DB_PATH))
    conn.row_factory = sqlite3.Row   # allows dict-like access: row["column"]
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """
    Create all tables if they don't already exist.
    Safe to call multiple times (uses IF NOT EXISTS).
    """
    conn = get_db()
    with conn:
        # ── Users table ───────────────────────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                username      TEXT    NOT NULL UNIQUE COLLATE NOCASE,
                email         TEXT    NOT NULL UNIQUE COLLATE NOCASE,
                password_hash TEXT    NOT NULL,
                created_at    DATETIME DEFAULT (datetime('now'))
            )
        """)

        # ── Favorites table ───────────────────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS favorites (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id      INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                clothing_id  TEXT    NOT NULL,
                clothing_name TEXT   NOT NULL,
                gender       TEXT    NOT NULL,
                category     TEXT    NOT NULL,
                thumbnail    TEXT,
                saved_at     DATETIME DEFAULT (datetime('now')),
                UNIQUE(user_id, clothing_id)
            )
        """)

        # ── Virtual Closet table ──────────────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS closet (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                filename    TEXT    NOT NULL,
                label       TEXT    NOT NULL DEFAULT 'My Item',
                category    TEXT    NOT NULL DEFAULT 'top',
                uploaded_at DATETIME DEFAULT (datetime('now'))
            )
        """)

        # ── Analytics table ───────────────────────────────────────────────
        conn.execute("""
            CREATE TABLE IF NOT EXISTS analytics (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                clothing_id TEXT    NOT NULL,
                category    TEXT    NOT NULL,
                gender      TEXT    NOT NULL,
                try_count   INTEGER DEFAULT 1,
                last_tried  DATETIME DEFAULT (datetime('now')),
                UNIQUE(clothing_id)
            )
        """)

    conn.close()
    log.info("✅ Database initialised at %s", DB_PATH)
