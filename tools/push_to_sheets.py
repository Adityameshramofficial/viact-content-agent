"""Append generated content rows to a Google Sheet."""
import json
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
from utils import get_env

SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]
BASE_DIR = os.path.join(os.path.dirname(__file__), "..")
CREDENTIALS_PATH = os.path.join(BASE_DIR, "credentials.json")
TOKEN_PATH = os.path.join(BASE_DIR, "token.json")

COLUMNS = ["Date", "Platform", "Post Copy", "Hashtags", "Image URL", "Input Source", "Status"]


def get_sheets_service():
    from google.oauth2.credentials import Credentials
    from google.auth.transport.requests import Request
    from google_auth_oauthlib.flow import InstalledAppFlow
    from googleapiclient.discovery import build

    creds = None
    if os.path.exists(TOKEN_PATH):
        creds = Credentials.from_authorized_user_file(TOKEN_PATH, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(CREDENTIALS_PATH, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(TOKEN_PATH, "w") as f:
            f.write(creds.to_json())

    return build("sheets", "v4", credentials=creds)


def ensure_header(service, sheet_id: str):
    result = service.spreadsheets().values().get(
        spreadsheetId=sheet_id, range="Sheet1!A1:G1"
    ).execute()
    existing = result.get("values", [])
    if not existing or existing[0] != COLUMNS:
        service.spreadsheets().values().update(
            spreadsheetId=sheet_id,
            range="Sheet1!A1",
            valueInputOption="RAW",
            body={"values": [COLUMNS]},
        ).execute()


def content_to_rows(content: dict, input_source: str, image_url: str) -> list:
    today = date.today().isoformat()
    rows = []

    for platform in ["linkedin", "twitter", "instagram"]:
        p = content.get(platform, {})
        copy = p.get("copy", "")
        hashtags = " ".join(f"#{h.lstrip('#')}" for h in p.get("hashtags", []))
        rows.append([today, platform.capitalize(), copy, hashtags, image_url, input_source, "Draft"])

    blog = content.get("blog", {})
    blog_copy = f"{blog.get('title', '')}\n\n{blog.get('copy', '')}"
    rows.append([today, "Blog", blog_copy, "", image_url, input_source, "Draft"])

    return rows


def push(content: dict, input_source: str = "", image_url: str = "") -> int:
    sheet_id = get_env("SHEET_ID")
    service = get_sheets_service()
    ensure_header(service, sheet_id)

    rows = content_to_rows(content, input_source, image_url)

    service.spreadsheets().values().append(
        spreadsheetId=sheet_id,
        range="Sheet1!A1",
        valueInputOption="RAW",
        insertDataOption="INSERT_ROWS",
        body={"values": rows},
    ).execute()

    return len(rows)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Push content rows to Google Sheets")
    parser.add_argument("--source", default="", help="Input source label (url/topic/file)")
    parser.add_argument("--image-url", default="", help="Image URL to attach to rows")
    args = parser.parse_args()

    try:
        content = json.load(sys.stdin)
        count = push(content, input_source=args.source, image_url=args.image_url)
        print(json.dumps({"rows_written": count}))
    except Exception as e:
        print(json.dumps({"error": str(e)}), file=sys.stderr)
        sys.exit(1)
