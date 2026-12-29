"""
Migration to add responsiveness_score and responsiveness_tier columns.
Run this once after updating the Lead model.

Usage: python migrate_add_responsiveness.py
"""
import sqlite3
import os

DB_PATH = "leads.db"

def migrate():
    if not os.path.exists(DB_PATH):
        print(f"Database not found at {DB_PATH}")
        return
    
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Check if columns already exist
    cursor.execute("PRAGMA table_info(leads)")
    columns = [row[1] for row in cursor.fetchall()]
    
    if "responsiveness_score" not in columns:
        cursor.execute("ALTER TABLE leads ADD COLUMN responsiveness_score INTEGER")
        print("Added responsiveness_score column")
    else:
        print("responsiveness_score already exists")
    
    if "responsiveness_tier" not in columns:
        cursor.execute("ALTER TABLE leads ADD COLUMN responsiveness_tier TEXT")
        print("Added responsiveness_tier column")
    else:
        print("responsiveness_tier already exists")
    
    conn.commit()
    conn.close()
    print("Migration complete!")

if __name__ == "__main__":
    migrate()
