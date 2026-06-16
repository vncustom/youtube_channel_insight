import sqlite3
from pathlib import Path

import pandas as pd
import streamlit as st

from config import SQLITE_DB_FILE

st.set_page_config(page_title="YouTube Channel Insight", layout="wide")


def read_sql(query, params=None):
    if not SQLITE_DB_FILE.exists():
        return pd.DataFrame()
    conn = sqlite3.connect(SQLITE_DB_FILE)
    try:
        return pd.read_sql_query(query, conn, params=params or [])
    finally:
        conn.close()


def fmt_int(x):
    if pd.isna(x):
        return "-"
    try:
        return f"{int(x):,}"
    except Exception:
        return str(x)


st.title("YouTube Channel Insight")
st.caption("Dashboard noi bo doc du lieu tu SQLite. Khong lay comment chi tiet.")

if not SQLITE_DB_FILE.exists():
    st.warning("Chua co database. Hay chay: python crawl_youtube.py")
    st.stop()

latest_channel = read_sql("""
SELECT * FROM channel_snapshot
ORDER BY snapshot_date DESC, crawl_time DESC
LIMIT 1
""")

if latest_channel.empty:
    st.warning("Database chua co du lieu channel. Hay chay: python crawl_youtube.py")
    st.stop()

channel = latest_channel.iloc[0]

c1, c2, c3, c4 = st.columns(4)
c1.metric("Channel", channel.get("channel_title", "-"))
c2.metric("Subscribers", fmt_int(channel.get("subscriber_count")))
c3.metric("Total views", fmt_int(channel.get("view_count")))
c4.metric("Video count", fmt_int(channel.get("video_count")))

st.divider()

tab1, tab2, tab3, tab4, tab5, tab6, tab7 = st.tabs([
    "Overview",
    "Top videos 30d",
    "Video growth",
    "Traffic source",
    "Country",
    "Device",
    "Raw video catalog",
])

with tab1:
    st.subheader("Channel analytics by day")
    df_daily = read_sql("""
    SELECT day, views, estimated_minutes_watched, average_view_duration,
           average_view_percentage, subscribers_gained, subscribers_lost,
           likes, comments, shares
    FROM analytics_channel_daily
    ORDER BY day
    """)

    if df_daily.empty:
        st.info("Chua co analytics daily.")
    else:
        total_views = int(df_daily["views"].fillna(0).sum())
        total_watch = float(df_daily["estimated_minutes_watched"].fillna(0).sum())
        gained = int(df_daily["subscribers_gained"].fillna(0).sum())
        lost = int(df_daily["subscribers_lost"].fillna(0).sum())

        a, b, c, d = st.columns(4)
        a.metric("Views", f"{total_views:,}")
        b.metric("Watch time minutes", f"{total_watch:,.0f}")
        c.metric("Subscribers gained", f"{gained:,}")
        d.metric("Net subscribers", f"{gained - lost:,}")

        st.line_chart(df_daily.set_index("day")[["views"]])
        st.line_chart(df_daily.set_index("day")[["estimated_minutes_watched"]])
        st.dataframe(df_daily, use_container_width=True, hide_index=True)

with tab2:
    st.subheader("Top videos trong report 30 ngay gan nhat")
    df_video = read_sql("""
    SELECT report_start_date, report_end_date, video_id, title, url, views,
           estimated_minutes_watched, average_view_duration, average_view_percentage,
           likes, comments, shares, subscribers_gained, subscribers_lost
    FROM analytics_video_30d
    ORDER BY views DESC
    """)

    if df_video.empty:
        st.info("Chua co analytics theo video.")
    else:
        metric = st.selectbox(
            "Sap xep theo",
            ["views", "estimated_minutes_watched", "average_view_percentage", "subscribers_gained", "likes", "comments", "shares"],
        )
        topn = st.slider("So video hien thi", 10, 100, 30)
        show = df_video.sort_values(metric, ascending=False).head(topn)
        st.bar_chart(show.set_index("title")[[metric]])
        st.dataframe(show, use_container_width=True, hide_index=True)

with tab3:
    st.subheader("Tang truong video theo snapshot")
    df_growth = read_sql("""
    WITH latest AS (
        SELECT * FROM video_daily_snapshot
        WHERE snapshot_date = (SELECT MAX(snapshot_date) FROM video_daily_snapshot)
    ), prev AS (
        SELECT * FROM video_daily_snapshot
        WHERE snapshot_date = (
            SELECT MAX(snapshot_date) FROM video_daily_snapshot
            WHERE snapshot_date < (SELECT MAX(snapshot_date) FROM video_daily_snapshot)
        )
    )
    SELECT
        l.snapshot_date AS latest_date,
        c.title,
        c.url,
        l.video_id,
        l.view_count AS latest_views,
        p.view_count AS previous_views,
        (l.view_count - p.view_count) AS view_delta_1d,
        l.like_count AS latest_likes,
        p.like_count AS previous_likes,
        (l.like_count - p.like_count) AS like_delta_1d,
        l.comment_count AS latest_comment_count,
        p.comment_count AS previous_comment_count,
        (l.comment_count - p.comment_count) AS comment_count_delta_1d
    FROM latest l
    LEFT JOIN prev p ON l.video_id = p.video_id
    LEFT JOIN video_catalog c ON l.video_id = c.video_id
    ORDER BY view_delta_1d DESC
    """)

    if df_growth.empty:
        st.info("Can it nhat 2 ngay snapshot de tinh tang truong 1 ngay.")
    else:
        topn = st.slider("So video hien thi trong tang truong", 10, 100, 30)
        show = df_growth.head(topn)
        st.bar_chart(show.set_index("title")[["view_delta_1d"]])
        st.dataframe(show, use_container_width=True, hide_index=True)

with tab4:
    st.subheader("Traffic source 30 ngay")
    df = read_sql("""
    SELECT insight_traffic_source_type, views, estimated_minutes_watched
    FROM analytics_traffic_source_30d
    ORDER BY views DESC
    """)
    if df.empty:
        st.info("Chua co traffic source analytics.")
    else:
        st.bar_chart(df.set_index("insight_traffic_source_type")[["views"]])
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab5:
    st.subheader("Country 30 ngay")
    df = read_sql("""
    SELECT country, views, estimated_minutes_watched, average_view_duration
    FROM analytics_country_30d
    ORDER BY views DESC
    """)
    if df.empty:
        st.info("Chua co country analytics.")
    else:
        st.bar_chart(df.set_index("country")[["views"]])
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab6:
    st.subheader("Device 30 ngay")
    df = read_sql("""
    SELECT device_type, views, estimated_minutes_watched, average_view_duration
    FROM analytics_device_30d
    ORDER BY views DESC
    """)
    if df.empty:
        st.info("Chua co device analytics.")
    else:
        st.bar_chart(df.set_index("device_type")[["views"]])
        st.dataframe(df, use_container_width=True, hide_index=True)

with tab7:
    st.subheader("Video catalog")
    q = st.text_input("Tim title / video_id")
    if q:
        df = read_sql("""
        SELECT video_id, title, published_at, duration, privacy_status, view_count, like_count, comment_count, url
        FROM (
            SELECT c.video_id, c.title, c.published_at, c.duration, c.privacy_status,
                   s.view_count, s.like_count, s.comment_count, c.url,
                   ROW_NUMBER() OVER (PARTITION BY c.video_id ORDER BY s.snapshot_date DESC) AS rn
            FROM video_catalog c
            LEFT JOIN video_daily_snapshot s ON c.video_id = s.video_id
            WHERE c.title LIKE ? OR c.video_id LIKE ?
        ) WHERE rn = 1
        ORDER BY published_at DESC
        """, [f"%{q}%", f"%{q}%"])
    else:
        df = read_sql("""
        SELECT video_id, title, published_at, duration, privacy_status, view_count, like_count, comment_count, url
        FROM (
            SELECT c.video_id, c.title, c.published_at, c.duration, c.privacy_status,
                   s.view_count, s.like_count, s.comment_count, c.url,
                   ROW_NUMBER() OVER (PARTITION BY c.video_id ORDER BY s.snapshot_date DESC) AS rn
            FROM video_catalog c
            LEFT JOIN video_daily_snapshot s ON c.video_id = s.video_id
        ) WHERE rn = 1
        ORDER BY published_at DESC
        LIMIT 500
        """)
    st.dataframe(df, use_container_width=True, hide_index=True)
