from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
DB_DIR = DATA_DIR / "db"
LOG_DIR = PROJECT_ROOT / "logs"

CLIENT_SECRET_FILE = PROJECT_ROOT / "client_secret.json"
TOKEN_FILE = PROJECT_ROOT / "token.json"
SQLITE_DB_FILE = DB_DIR / "youtube_insight.sqlite"

ANALYTICS_LOOKBACK_DAYS = 30
MAX_VIDEO_BATCH_SIZE = 50
MAX_PLAYLIST_PAGE_SIZE = 50

# Tuyet doi khong lay comment chi tiet. Chi lay comment_count tu videos.list.
CRAWL_COMMENT_DETAILS = False

SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
