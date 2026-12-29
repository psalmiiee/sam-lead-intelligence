#!/usr/bin/env python3
"""
Migration: Add screenshot_history table for timeline/comparison feature.

Stores every screenshot taken on reassessment with metadata.
Idempotent — safe to run multiple times.
"""
import sqlite3
import sys
from pathlib import Path

DB_PATH = Path(__file__).parent / "leads.db"

def main():
    if not DB_PATH.exists():
        print(f"Database not found at {DB_PATH}")
        sys.exit(1)

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()

    # Create screenshot_history table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS screenshot_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            lead_id INTEGER NOT NULL,
            website_screenshot TEXT NOT NULL,
            assessed_at TEXT NOT NULL,
            performance_score INTEGER,
            has_ssl BOOLEAN,
            has_viewport BOOLEAN,
            mobile_friendly BOOLEAN,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            FOREIGN KEY (lead_id) REFERENCES leads(id) ON DELETE CASCADE
        )
    """)

    # Create index for fast lookups
    cursor.execute("""
        CREATE INDEX IF NOT EXISTS ix_screenshot_history_lead_id
        ON screenshot_history (lead_id, assessed_at DESC)
    """)

    # Migrate existing screenshots from leads table into history
    cursor.execute("""
        SELECT id, website_screenshot, assessed_at, performance_score, has_ssl, has_viewport, mobile_friendly
        FROM leads
        WHERE website_screenshot IS NOT NULL
    """)

    existing = cursor.fetchall()
    if existing:
        print(f"Migrating {len(existing)} existing screenshots to history...")
        for row in existing:
            lead_id, screenshot, assessed_at, perf, ssl, viewport, mobile = row
            if screenshot:
                # Use assessed_at or a fallback
                assessed = assessed_at if assessed_at else "2026-01-01T00:00:00"
                cursor.execute("""
                    INSERT INTO screenshot_history
                    (lead_id, website_screenshot, assessed_at, performance_score, has_ssl, has_viewport, mobile_friendly)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (lead_id, screenshot, assessed, perf, ssl, viewport, mobile))
        print("Migration complete.")

    conn.commit()
    conn.close()
    print("Screenshot history table created and populated.")

if __name__ == "__main__":
    main()