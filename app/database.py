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
            
            conn.execute("""
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT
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
        # Delete files from disk
        try:
            if os.path.exists(path):
                os.remove(path)
            
            bak_path = path + ".bak"
            if os.path.exists(bak_path):
                os.remove(bak_path)
                
            png_path = path + ".png"
            if os.path.exists(png_path):
                os.remove(png_path)
        except Exception as e:
            print(f"Error deleting files: {e}")

        with sqlite3.connect(self.db_name) as conn:
            conn.execute("DELETE FROM projects WHERE path = ?", (path,))

    def set_setting(self, key, value):
        with sqlite3.connect(self.db_name) as conn:
            conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))

    def get_setting(self, key, default=None):
        with sqlite3.connect(self.db_name) as conn:
            cursor = conn.execute("SELECT value FROM settings WHERE key = ?", (key,))
            row = cursor.fetchone()
            return row[0] if row else default
