import json
import logging
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

from auth_youtube import get_services
from config import (
    RAW_DIR,
    LOG_DIR,
    ANALYTICS_LOOKBACK_DAYS,
    MAX_VIDEO_BATCH_SIZE,
    MAX_PLAYLIST_PAGE_SIZE,
    CRAWL_COMMENT_DETAILS,
)
from db import (
    init_db,
    upsert_channel_snapshot,
    upsert_video_catalog,
    upsert_video_daily_snapshot,
    replace_analytics_channel_daily,
    replace_analytics_video_30d,
    replace_simple_analytics,
)


def now_text():
    return datetime.now().isoformat(timespec="seconds")


def today_text():
    return datetime.now().strftime("%Y-%m-%d")


def setup_dirs():
    for p in [
        RAW_DIR / "channel",
        RAW_DIR / "catalog",
        RAW_DIR / "snapshots",
        RAW_DIR / "analytics",
        LOG_DIR,
    ]:
        p.mkdir(parents=True, exist_ok=True)


def setup_logging():
    setup_dirs()
    log_file = LOG_DIR / f"crawl_{today_text()}.log"
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[
            logging.FileHandler(log_file, encoding="utf-8"),
            logging.StreamHandler(),
        ],
    )


def save_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_csv(path: Path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    df = pd.DataFrame(rows)
    df.to_csv(path, index=False, encoding="utf-8-sig")


def chunks(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def safe_int(value):
    if value is None or value == "":
        return None
    try:
        return int(value)
    except Exception:
        return None


def get_my_channel(youtube):
    response = youtube.channels().list(
        part="id,snippet,contentDetails,statistics",
        mine=True,
        maxResults=1,
    ).execute()

    items = response.get("items", [])
    if not items:
        raise RuntimeError("Khong tim thay kenh YouTube trong tai khoan dang nhap.")

    item = items[0]
    snippet = item.get("snippet", {})
    stats = item.get("statistics", {})
    content = item.get("contentDetails", {})

    return {
        "snapshot_date": today_text(),
        "channel_id": item.get("id"),
        "channel_title": snippet.get("title"),
        "description": snippet.get("description"),
        "published_at": snippet.get("publishedAt"),
        "uploads_playlist_id": content.get("relatedPlaylists", {}).get("uploads"),
        "view_count": safe_int(stats.get("viewCount")),
        "subscriber_count": safe_int(stats.get("subscriberCount")),
        "video_count": safe_int(stats.get("videoCount")),
        "hidden_subscriber_count": stats.get("hiddenSubscriberCount"),
        "crawl_time": now_text(),
    }


def get_all_uploaded_video_ids(youtube, uploads_playlist_id):
    video_ids = []
    page_token = None

    while True:
        response = youtube.playlistItems().list(
            part="contentDetails",
            playlistId=uploads_playlist_id,
            maxResults=MAX_PLAYLIST_PAGE_SIZE,
            pageToken=page_token,
        ).execute()

        for item in response.get("items", []):
            video_id = item.get("contentDetails", {}).get("videoId")
            if video_id:
                video_ids.append(video_id)

        page_token = response.get("nextPageToken")
        if not page_token:
            break

    return video_ids


def get_video_details(youtube, video_ids):
    rows = []
    crawl_date = today_text()
    crawl_time = now_text()

    for batch in chunks(video_ids, MAX_VIDEO_BATCH_SIZE):
        response = youtube.videos().list(
            part="id,snippet,contentDetails,statistics,status",
            id=",".join(batch),
            maxResults=MAX_VIDEO_BATCH_SIZE,
        ).execute()

        for item in response.get("items", []):
            snippet = item.get("snippet", {})
            content = item.get("contentDetails", {})
            stats = item.get("statistics", {})
            status = item.get("status", {})

            thumbnails = snippet.get("thumbnails", {})
            thumbnail_url = None
            for key in ["maxres", "standard", "high", "medium", "default"]:
                if key in thumbnails:
                    thumbnail_url = thumbnails[key].get("url")
                    break

            video_id = item.get("id")
            rows.append({
                "video_id": video_id,
                "title": snippet.get("title"),
                "description": snippet.get("description"),
                "published_at": snippet.get("publishedAt"),
                "channel_id": snippet.get("channelId"),
                "channel_title": snippet.get("channelTitle"),
                "category_id": snippet.get("categoryId"),
                "tags": json.dumps(snippet.get("tags", []), ensure_ascii=False),
                "duration": content.get("duration"),
                "definition": content.get("definition"),
                "caption": content.get("caption"),
                "licensed_content": content.get("licensedContent"),
                "privacy_status": status.get("privacyStatus"),
                "made_for_kids": status.get("madeForKids"),
                "thumbnail_url": thumbnail_url,
                "url": f"https://www.youtube.com/watch?v={video_id}",
                "view_count": safe_int(stats.get("viewCount")),
                "like_count": safe_int(stats.get("likeCount")),
                "comment_count": safe_int(stats.get("commentCount")),
                "favorite_count": safe_int(stats.get("favoriteCount")),
                "crawl_date": crawl_date,
                "crawl_time": crawl_time,
            })

    return rows


def analytics_query(analytics, channel_id, start_date, end_date, metrics, dimensions=None, sort=None, filters=None, max_results=200):
    all_rows = []
    start_index = 1

    while True:
        params = {
            "ids": f"channel=={channel_id}",
            "startDate": start_date,
            "endDate": end_date,
            "metrics": metrics,
            "maxResults": max_results,
            "startIndex": start_index,
        }
        if dimensions:
            params["dimensions"] = dimensions
        if sort:
            params["sort"] = sort
        if filters:
            params["filters"] = filters

        response = analytics.reports().query(**params).execute()
        headers = [h["name"] for h in response.get("columnHeaders", [])]
        rows = [dict(zip(headers, row)) for row in response.get("rows", [])]
        all_rows.extend(rows)

        if len(rows) < max_results:
            break
        start_index += max_results

    return all_rows


def get_analytics_reports(analytics, channel_id, video_rows):
    today = datetime.now().date()
    end_date = (today - timedelta(days=1)).isoformat()
    start_date = (today - timedelta(days=ANALYTICS_LOOKBACK_DAYS)).isoformat()
    crawl_time = now_text()

    logging.info("Lay analytics tu %s den %s", start_date, end_date)

    daily_metrics = ",".join([
        "views",
        "estimatedMinutesWatched",
        "averageViewDuration",
        "averageViewPercentage",
        "subscribersGained",
        "subscribersLost",
        "likes",
        "comments",
        "shares",
    ])
    channel_daily = analytics_query(
        analytics, channel_id, start_date, end_date,
        metrics=daily_metrics,
        dimensions="day",
        sort="day",
        max_results=200,
    )

    video_metrics = ",".join([
        "views",
        "estimatedMinutesWatched",
        "averageViewDuration",
        "averageViewPercentage",
        "likes",
        "comments",
        "shares",
        "subscribersGained",
        "subscribersLost",
    ])
    video_analytics = analytics_query(
        analytics, channel_id, start_date, end_date,
        metrics=video_metrics,
        dimensions="video",
        sort="-views",
        max_results=200,
    )

    title_map = {r["video_id"]: r.get("title") for r in video_rows}
    for r in video_analytics:
        video_id = r.get("video")
        r["title"] = title_map.get(video_id)
        r["url"] = f"https://www.youtube.com/watch?v={video_id}"

    country = analytics_query(
        analytics, channel_id, start_date, end_date,
        metrics="views,estimatedMinutesWatched,averageViewDuration",
        dimensions="country",
        sort="-views",
        max_results=200,
    )

    traffic_source = analytics_query(
        analytics, channel_id, start_date, end_date,
        metrics="views,estimatedMinutesWatched",
        dimensions="insightTrafficSourceType",
        sort="-views",
        max_results=200,
    )

    device = analytics_query(
        analytics, channel_id, start_date, end_date,
        metrics="views,estimatedMinutesWatched,averageViewDuration",
        dimensions="deviceType",
        sort="-views",
        max_results=200,
    )

    return {
        "start_date": start_date,
        "end_date": end_date,
        "crawl_time": crawl_time,
        "channel_daily": channel_daily,
        "video_analytics": video_analytics,
        "country": country,
        "traffic_source": traffic_source,
        "device": device,
    }


def main():
    if CRAWL_COMMENT_DETAILS:
        raise RuntimeError("Config khong hop le: project nay khong lay comment chi tiet.")

    setup_logging()
    setup_dirs()
    init_db()

    logging.info("Bat dau crawl YouTube")
    youtube, analytics = get_services()

    channel = get_my_channel(youtube)
    logging.info("Kenh: %s", channel.get("channel_title"))
    save_json(RAW_DIR / "channel" / f"channel_snapshot_{today_text()}.json", channel)
    upsert_channel_snapshot(channel)

    uploads_playlist_id = channel.get("uploads_playlist_id")
    if not uploads_playlist_id:
        raise RuntimeError("Khong lay duoc uploads_playlist_id cua kenh.")

    video_ids = get_all_uploaded_video_ids(youtube, uploads_playlist_id)
    logging.info("Tong so video trong uploads playlist: %s", len(video_ids))

    video_rows = get_video_details(youtube, video_ids)
    logging.info("Lay duoc metadata/statistics cho %s video", len(video_rows))

    catalog_latest_csv = RAW_DIR / "catalog" / "videos_catalog_latest.csv"
    catalog_latest_json = RAW_DIR / "catalog" / "videos_catalog_latest.json"
    snapshot_csv = RAW_DIR / "snapshots" / f"video_snapshot_{today_text()}.csv"
    snapshot_json = RAW_DIR / "snapshots" / f"video_snapshot_{today_text()}.json"

    save_csv(catalog_latest_csv, video_rows)
    save_json(catalog_latest_json, video_rows)
    save_csv(snapshot_csv, video_rows)
    save_json(snapshot_json, video_rows)

    upsert_video_catalog(video_rows)
    upsert_video_daily_snapshot(video_rows)

    reports = get_analytics_reports(analytics, channel["channel_id"], video_rows)
    start_date = reports["start_date"]
    end_date = reports["end_date"]
    crawl_time = reports["crawl_time"]

    analytics_dir = RAW_DIR / "analytics"
    save_csv(analytics_dir / f"channel_daily_{start_date}_to_{end_date}.csv", reports["channel_daily"])
    save_csv(analytics_dir / f"video_analytics_{start_date}_to_{end_date}.csv", reports["video_analytics"])
    save_csv(analytics_dir / f"country_analytics_{start_date}_to_{end_date}.csv", reports["country"])
    save_csv(analytics_dir / f"traffic_source_analytics_{start_date}_to_{end_date}.csv", reports["traffic_source"])
    save_csv(analytics_dir / f"device_analytics_{start_date}_to_{end_date}.csv", reports["device"])

    save_json(analytics_dir / f"channel_daily_{start_date}_to_{end_date}.json", reports["channel_daily"])
    save_json(analytics_dir / f"video_analytics_{start_date}_to_{end_date}.json", reports["video_analytics"])
    save_json(analytics_dir / f"country_analytics_{start_date}_to_{end_date}.json", reports["country"])
    save_json(analytics_dir / f"traffic_source_analytics_{start_date}_to_{end_date}.json", reports["traffic_source"])
    save_json(analytics_dir / f"device_analytics_{start_date}_to_{end_date}.json", reports["device"])

    replace_analytics_channel_daily(reports["channel_daily"], start_date, end_date, crawl_time)
    replace_analytics_video_30d(reports["video_analytics"], start_date, end_date, crawl_time)
    replace_simple_analytics("analytics_country_30d", "country", reports["country"], start_date, end_date, crawl_time)
    replace_simple_analytics("analytics_traffic_source_30d", "insight_traffic_source_type", reports["traffic_source"], start_date, end_date, crawl_time)
    replace_simple_analytics("analytics_device_30d", "device_type", reports["device"], start_date, end_date, crawl_time)

    logging.info("Hoan tat crawl")
    logging.info("CSV catalog: %s", catalog_latest_csv)
    logging.info("CSV snapshot: %s", snapshot_csv)


if __name__ == "__main__":
    main()
