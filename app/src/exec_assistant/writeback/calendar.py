from pathlib import Path

import structlog
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from exec_assistant.models import WriteBackAction

logger = structlog.get_logger(__name__)

SCOPES = [
    "https://www.googleapis.com/auth/calendar.readonly",
    "https://www.googleapis.com/auth/calendar.events",
]


def _get_credentials(credentials_path: Path, token_path: Path) -> Credentials:
    credentials: Credentials | None = None
    if token_path.exists():
        credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if not credentials or not credentials.valid:
        if credentials and credentials.expired and credentials.refresh_token:
            credentials.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), SCOPES)
            credentials = flow.run_local_server(port=0)
        token_path.write_text(credentials.to_json())
    return credentials


def create_event(
    action: WriteBackAction,
    credentials_path: Path,
    token_path: Path,
    dry_run: bool = False,
) -> str:
    """Create a Google Calendar event. Returns the event HTML link."""
    if not action.event_title or not action.event_start or not action.event_end:
        raise ValueError("create_calendar_event requires event_title, event_start, event_end")

    event_body = {
        "summary": action.event_title,
        "start": {"dateTime": action.event_start.isoformat()},
        "end": {"dateTime": action.event_end.isoformat()},
    }
    if action.event_description:
        event_body["description"] = action.event_description

    if dry_run:
        logger.info("dry_run_calendar_create", event=event_body)
        return "[dry run — event not created]"

    credentials = _get_credentials(credentials_path, token_path)
    service = build("calendar", "v3", credentials=credentials)
    created = service.events().insert(calendarId="primary", body=event_body).execute()
    link: str = created.get("htmlLink", "")
    logger.info("calendar_event_created", title=action.event_title, link=link)
    return link
