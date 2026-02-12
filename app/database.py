import sqlite3
import os
from datetime import datetime

class Database:
    def __init__(self, db_name="cad_projects.db"):
        self.db_name = db_name
        self.init_db()

    def init_db(self):
        with sqlite3.connect(self.db_name) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS projects (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    path TEXT NOT NULL UNIQUE,
                    content TEXT,
                    last_opened DATETIME DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            # Simple migration: check if content column exists
            cursor = conn.execute("PRAGMA table_info(projects)")
            columns = [info[1] for info in cursor.fetchall()]
            if 'content' not in columns:
                conn.execute("ALTER TABLE projects ADD COLUMN content TEXT")

    def add_or_update_project(self, name, path, content=None):
        with sqlite3.connect(self.db_name) as conn:
            conn.execute("""
                INSERT INTO projects (name, path, content, last_opened) 
                VALUES (?, ?, ?, ?)
                ON CONFLICT(path) DO UPDATE SET 
                    last_opened = excluded.last_opened,
                    content = excluded.content,
                    name = excluded.name
            """, (name, path, content, datetime.now().isoformat()))

    def get_recent_projects(self, limit=10):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.execute(
                "SELECT name, path, last_opened FROM projects ORDER BY last_opened DESC LIMIT ?", 
                (limit,)
            )
            return cursor.fetchall()

    def delete_project(self, path):
        with sqlite3.connect(self.db_name) as conn:
            conn.execute("DELETE FROM projects WHERE path = ?", (path,))
