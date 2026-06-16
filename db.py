import sqlite3
from pathlib import Path
from typing import Iterable, Dict, Any

from config import SQLITE_DB_FILE, DB_DIR


def get_conn():
    DB_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(SQLITE_DB_FILE)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS channel_snapshot (
        snapshot_date TEXT NOT NULL,
        channel_id TEXT NOT NULL,
        channel_title TEXT,
        description TEXT,
        published_at TEXT,
        view_count INTEGER,
        subscriber_count INTEGER,
        video_count INTEGER,
        hidden_subscriber_count INTEGER,
        crawl_time TEXT,
        PRIMARY KEY (snapshot_date, channel_id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS video_catalog (
        video_id TEXT PRIMARY KEY,
        channel_id TEXT,
        channel_title TEXT,
        title TEXT,
        description TEXT,
        published_at TEXT,
        category_id TEXT,
        tags TEXT,
        duration TEXT,
        definition TEXT,
        caption TEXT,
        licensed_content TEXT,
        privacy_status TEXT,
        made_for_kids TEXT,
        thumbnail_url TEXT,
        url TEXT,
        first_seen_date TEXT,
        last_seen_date TEXT,
        last_crawl_time TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS video_daily_snapshot (
        snapshot_date TEXT NOT NULL,
        video_id TEXT NOT NULL,
        view_count INTEGER,
        like_count INTEGER,
        comment_count INTEGER,
        favorite_count INTEGER,
        crawl_time TEXT,
        PRIMARY KEY (snapshot_date, video_id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS analytics_channel_daily (
        day TEXT PRIMARY KEY,
        views INTEGER,
        estimated_minutes_watched REAL,
        average_view_duration REAL,
        average_view_percentage REAL,
        subscribers_gained INTEGER,
        subscribers_lost INTEGER,
        likes INTEGER,
        comments INTEGER,
        shares INTEGER,
        report_start_date TEXT,
        report_end_date TEXT,
        crawl_time TEXT
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS analytics_video_30d (
        report_start_date TEXT NOT NULL,
        report_end_date TEXT NOT NULL,
        video_id TEXT NOT NULL,
        title TEXT,
        url TEXT,
        views INTEGER,
        estimated_minutes_watched REAL,
        average_view_duration REAL,
        average_view_percentage REAL,
        likes INTEGER,
        comments INTEGER,
        shares INTEGER,
        subscribers_gained INTEGER,
        subscribers_lost INTEGER,
        crawl_time TEXT,
        PRIMARY KEY (report_start_date, report_end_date, video_id)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS analytics_country_30d (
        report_start_date TEXT NOT NULL,
        report_end_date TEXT NOT NULL,
        country TEXT NOT NULL,
        views INTEGER,
        estimated_minutes_watched REAL,
        average_view_duration REAL,
        crawl_time TEXT,
        PRIMARY KEY (report_start_date, report_end_date, country)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS analytics_traffic_source_30d (
        report_start_date TEXT NOT NULL,
        report_end_date TEXT NOT NULL,
        insight_traffic_source_type TEXT NOT NULL,
        views INTEGER,
        estimated_minutes_watched REAL,
        crawl_time TEXT,
        PRIMARY KEY (report_start_date, report_end_date, insight_traffic_source_type)
    )
    """)

    cur.execute("""
    CREATE TABLE IF NOT EXISTS analytics_device_30d (
        report_start_date TEXT NOT NULL,
        report_end_date TEXT NOT NULL,
        device_type TEXT NOT NULL,
        views INTEGER,
        estimated_minutes_watched REAL,
        average_view_duration REAL,
        crawl_time TEXT,
        PRIMARY KEY (report_start_date, report_end_date, device_type)
    )
    """)

    conn.commit()
    conn.close()


def to_int(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except Exception:
        return None


def to_float(value):
    if value is None or value == "":
        return None
    try:
        return float(value)
    except Exception:
        return None


def upsert_channel_snapshot(row: Dict[str, Any]):
    conn = get_conn()
    conn.execute("""
        INSERT OR REPLACE INTO channel_snapshot (
            snapshot_date, channel_id, channel_title, description, published_at,
            view_count, subscriber_count, video_count, hidden_subscriber_count, crawl_time
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        row.get("snapshot_date"), row.get("channel_id"), row.get("channel_title"),
        row.get("description"), row.get("published_at"), to_int(row.get("view_count")),
        to_int(row.get("subscriber_count")), to_int(row.get("video_count")),
        1 if row.get("hidden_subscriber_count") else 0, row.get("crawl_time")
    ))
    conn.commit()
    conn.close()


def upsert_video_catalog(rows: Iterable[Dict[str, Any]]):
    conn = get_conn()
    for row in rows:
        existing = conn.execute(
            "SELECT first_seen_date FROM video_catalog WHERE video_id = ?",
            (row.get("video_id"),)
        ).fetchone()
        first_seen = existing["first_seen_date"] if existing else row.get("crawl_date")
        conn.execute("""
            INSERT OR REPLACE INTO video_catalog (
                video_id, channel_id, channel_title, title, description, published_at,
                category_id, tags, duration, definition, caption, licensed_content,
                privacy_status, made_for_kids, thumbnail_url, url,
                first_seen_date, last_seen_date, last_crawl_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get("video_id"), row.get("channel_id"), row.get("channel_title"),
            row.get("title"), row.get("description"), row.get("published_at"),
            row.get("category_id"), row.get("tags"), row.get("duration"),
            row.get("definition"), row.get("caption"), str(row.get("licensed_content")),
            row.get("privacy_status"), str(row.get("made_for_kids")), row.get("thumbnail_url"),
            row.get("url"), first_seen, row.get("crawl_date"), row.get("crawl_time")
        ))
    conn.commit()
    conn.close()


def upsert_video_daily_snapshot(rows: Iterable[Dict[str, Any]]):
    conn = get_conn()
    for row in rows:
        conn.execute("""
            INSERT OR REPLACE INTO video_daily_snapshot (
                snapshot_date, video_id, view_count, like_count, comment_count, favorite_count, crawl_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get("crawl_date"), row.get("video_id"), to_int(row.get("view_count")),
            to_int(row.get("like_count")), to_int(row.get("comment_count")),
            to_int(row.get("favorite_count")), row.get("crawl_time")
        ))
    conn.commit()
    conn.close()


def replace_analytics_channel_daily(rows: Iterable[Dict[str, Any]], start_date: str, end_date: str, crawl_time: str):
    conn = get_conn()
    for row in rows:
        conn.execute("""
            INSERT OR REPLACE INTO analytics_channel_daily (
                day, views, estimated_minutes_watched, average_view_duration,
                average_view_percentage, subscribers_gained, subscribers_lost,
                likes, comments, shares, report_start_date, report_end_date, crawl_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            row.get("day"), to_int(row.get("views")), to_float(row.get("estimatedMinutesWatched")),
            to_float(row.get("averageViewDuration")), to_float(row.get("averageViewPercentage")),
            to_int(row.get("subscribersGained")), to_int(row.get("subscribersLost")),
            to_int(row.get("likes")), to_int(row.get("comments")), to_int(row.get("shares")),
            start_date, end_date, crawl_time
        ))
    conn.commit()
    conn.close()


def replace_analytics_video_30d(rows: Iterable[Dict[str, Any]], start_date: str, end_date: str, crawl_time: str):
    conn = get_conn()
    conn.execute("DELETE FROM analytics_video_30d WHERE report_start_date = ? AND report_end_date = ?", (start_date, end_date))
    for row in rows:
        conn.execute("""
            INSERT INTO analytics_video_30d (
                report_start_date, report_end_date, video_id, title, url,
                views, estimated_minutes_watched, average_view_duration, average_view_percentage,
                likes, comments, shares, subscribers_gained, subscribers_lost, crawl_time
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            start_date, end_date, row.get("video"), row.get("title"), row.get("url"),
            to_int(row.get("views")), to_float(row.get("estimatedMinutesWatched")),
            to_float(row.get("averageViewDuration")), to_float(row.get("averageViewPercentage")),
            to_int(row.get("likes")), to_int(row.get("comments")), to_int(row.get("shares")),
            to_int(row.get("subscribersGained")), to_int(row.get("subscribersLost")), crawl_time
        ))
    conn.commit()
    conn.close()


def replace_simple_analytics(table: str, key_col: str, rows: Iterable[Dict[str, Any]], start_date: str, end_date: str, crawl_time: str):
    allowed = {
        "analytics_country_30d": "country",
        "analytics_traffic_source_30d": "insightTrafficSourceType",
        "analytics_device_30d": "deviceType",
    }
    if table not in allowed:
        raise ValueError("Bang analytics khong hop le")

    source_key = allowed[table]
    db_key = key_col

    conn = get_conn()
    conn.execute(f"DELETE FROM {table} WHERE report_start_date = ? AND report_end_date = ?", (start_date, end_date))

    for row in rows:
        if table == "analytics_traffic_source_30d":
            conn.execute(f"""
                INSERT INTO {table} (
                    report_start_date, report_end_date, {db_key}, views, estimated_minutes_watched, crawl_time
                ) VALUES (?, ?, ?, ?, ?, ?)
            """, (
                start_date, end_date, row.get(source_key), to_int(row.get("views")),
                to_float(row.get("estimatedMinutesWatched")), crawl_time
            ))
        else:
            conn.execute(f"""
                INSERT INTO {table} (
                    report_start_date, report_end_date, {db_key}, views, estimated_minutes_watched,
                    average_view_duration, crawl_time
                ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                start_date, end_date, row.get(source_key), to_int(row.get("views")),
                to_float(row.get("estimatedMinutesWatched")), to_float(row.get("averageViewDuration")), crawl_time
            ))

    conn.commit()
    conn.close()
