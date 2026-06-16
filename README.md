# YouTube Channel Insight

Project lay du lieu kenh YouTube cua chinh ban bang YouTube Data API v3 va YouTube Analytics API.

Project nay **khong lay comment chi tiet**. No chi lay `comment_count` tu `videos.list`.

## 1. Dat file OAuth

Copy file ban da tai tu Google Cloud vao thu muc nay va doi ten thanh:

```text
client_secret.json
```

## 2. Tao virtual environment

Windows:

```bat
python -m venv .venv
.venv\Scripts\activate
```

macOS/Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 3. Cai thu vien

```bash
pip install -r requirements.txt
```

## 4. Khoi tao database

```bash
python init_db.py
```

## 5. Chay crawl lan dau

```bash
python crawl_youtube.py
```

Lan dau chay, trinh duyet se mo ra de ban dang nhap Google va cap quyen. Sau do project se tao file `token.json`.

## 6. Mo dashboard

```bash
streamlit run dashboard.py
```

## 7. Du lieu dau ra

Sau khi crawl, du lieu nam trong:

```text
data/raw/channel/
data/raw/catalog/
data/raw/snapshots/
data/raw/analytics/
data/db/youtube_insight.sqlite
logs/
```

## 8. Lich chay hang ngay

Nen chay moi ngay 1 lan, vi du 02:00 sang.

Windows Task Scheduler:

```text
Program: C:\duong-dan\youtube_channel_insight\.venv\Scripts\python.exe
Arguments: C:\duong-dan\youtube_channel_insight\crawl_youtube.py
Start in: C:\duong-dan\youtube_channel_insight
```

Linux cron:

```bash
0 2 * * * /path/to/youtube_channel_insight/.venv/bin/python /path/to/youtube_channel_insight/crawl_youtube.py
```

## 9. Cac file chinh

```text
config.py              Cau hinh
init_db.py             Tao SQLite database
auth_youtube.py        Dang nhap OAuth va tao service API
crawl_youtube.py       Crawl channel, video, analytics
db.py                  Ghi du lieu vao SQLite
dashboard.py           Streamlit dashboard
requirements.txt       Thu vien Python can cai
```
