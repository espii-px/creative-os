"""
Creative Briefs - Google Auth Helper
=====================================
Service account for reads, OAuth for writes (folder/doc creation).

First run: opens browser for Google login.
After that: reuses saved token automatically.

Usage:
    from google_auth import get_drive_service, get_docs_service
"""

import os
from pathlib import Path
from google.oauth2.service_account import Credentials as SACredentials
from google.oauth2.credentials import Credentials as OAuthCredentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

SCRIPT_DIR = Path(os.path.dirname(os.path.abspath(__file__)))
SA_CREDS = str(SCRIPT_DIR / "credentials.json")
OAUTH_CREDS = str(SCRIPT_DIR / "oauth_credentials.json")
OAUTH_TOKEN = str(SCRIPT_DIR / "oauth_token.json")

SCOPES = [
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets",
]


def _get_sa_creds():
    return SACredentials.from_service_account_file(SA_CREDS, scopes=SCOPES)


def _get_oauth_creds():
    creds = None
    if os.path.exists(OAUTH_TOKEN):
        creds = OAuthCredentials.from_authorized_user_file(OAUTH_TOKEN, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(OAUTH_CREDS, SCOPES)
            creds = flow.run_local_server(port=0)
        with open(OAUTH_TOKEN, "w") as f:
            f.write(creds.to_json())

    return creds


def get_drive_service(use_oauth=True):
    creds = _get_oauth_creds() if use_oauth else _get_sa_creds()
    return build("drive", "v3", credentials=creds)


def get_docs_service(use_oauth=True):
    creds = _get_oauth_creds() if use_oauth else _get_sa_creds()
    return build("docs", "v1", credentials=creds)


def get_sheets_service(use_oauth=True):
    creds = _get_oauth_creds() if use_oauth else _get_sa_creds()
    return build("sheets", "v4", credentials=creds)
