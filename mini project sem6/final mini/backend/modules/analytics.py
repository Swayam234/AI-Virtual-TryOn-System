"""
analytics.py — Analytics Tracking Module
=========================================
Handles recording clothing try-ons and generating usage statistics
for the Smart Fit dashboard.

Usage:
    from modules.analytics import record_tryon, get_statistics
"""

import logging
from database import get_db

log = logging.getLogger(__name__)

def record_tryon(clothing_id: str, category: str, gender: str):
    """
    Increment the try count for a specific clothing item.
    Called whenever a user applies a try-on or uses the webcam with this item.
    """
    if not clothing_id:
        return
        
    db = get_db()
    try:
        # Upsert: Insert new row if it doesn't exist, else increment try_count
        db.execute("""
            INSERT INTO analytics (clothing_id, category, gender, try_count, last_tried)
            VALUES (?, ?, ?, 1, datetime('now'))
            ON CONFLICT(clothing_id) DO UPDATE SET
                try_count = try_count + 1,
                last_tried = datetime('now')
        """, (clothing_id, category, gender))
        db.commit()
    except Exception as e:
        log.error("Failed to record analytics for %s: %s", clothing_id, e)
    finally:
        db.close()


def get_statistics() -> dict:
    """
    Retrieve aggregated usage statistics for the Analytics Dashboard.
    """
    db = get_db()
    stats = {}
    try:
        # 1. Total Try-Ons
        row = db.execute("SELECT SUM(try_count) as total FROM analytics").fetchone()
        stats['total_tryons'] = row['total'] if row['total'] else 0

        # 2. Top 5 Most Popular Items
        rows = db.execute("""
            SELECT clothing_id, category, gender, try_count 
            FROM analytics 
            ORDER BY try_count DESC 
            LIMIT 5
        """).fetchall()
        stats['top_items'] = [dict(r) for r in rows]

        # 3. Category Breakdown
        rows = db.execute("""
            SELECT category, SUM(try_count) as count 
            FROM analytics 
            GROUP BY category
        """).fetchall()
        stats['category_split'] = [dict(r) for r in rows]

        # 4. Gender Breakdown
        rows = db.execute("""
            SELECT gender, SUM(try_count) as count 
            FROM analytics 
            GROUP BY gender
        """).fetchall()
        stats['gender_split'] = [dict(r) for r in rows]

        return {"success": True, "statistics": stats}
    except Exception as e:
        log.error("Failed to fetch analytics statistics: %s", e)
        return {"success": False, "message": "Failed to load statistics."}
    finally:
        db.close()
