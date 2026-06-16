import json
from pathlib import Path

import google.oauth2.credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from config import CLIENT_SECRET_FILE, TOKEN_FILE, SCOPES


def get_credentials():
    if not CLIENT_SECRET_FILE.exists():
        raise FileNotFoundError(
            f"Khong thay {CLIENT_SECRET_FILE}. Hay copy client_secret.json vao thu muc project."
        )

    creds = None

    if TOKEN_FILE.exists():
        with open(TOKEN_FILE, "r", encoding="utf-8") as f:
            token_data = json.load(f)
        creds = google.oauth2.credentials.Credentials.from_authorized_user_info(
            token_data, SCOPES
        )

    if creds and creds.expired and creds.refresh_token:
        creds.refresh(Request())

    if not creds or not creds.valid:
        flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRET_FILE), SCOPES)
        creds = flow.run_local_server(port=0)

    with open(TOKEN_FILE, "w", encoding="utf-8") as f:
        f.write(creds.to_json())

    return creds


def get_services():
    creds = get_credentials()
    youtube = build("youtube", "v3", credentials=creds)
    analytics = build("youtubeAnalytics", "v2", credentials=creds)
    return youtube, analytics
