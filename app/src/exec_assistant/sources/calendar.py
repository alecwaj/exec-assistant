import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import structlog
from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

from exec_assistant.models import CalendarEvent, RunContext
from exec_assistant.sources.base import BaseSource

logger = structlog.get_logger(__name__)

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]

_WINDOW_PATTERN = re.compile(
    r"(?:next\s+)?(\d+)\s*(minute|hour|day|week)s?|today|tomorrow|this\s+week",
    re.IGNORECASE,
)


def _parse_time_window(window: str, now: datetime) -> tuple[datetime, datetime]:
    """Parse a natural-language time window into (start, end) datetimes."""
    window_lower = window.lower().strip()

    if window_lower == "today":
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        return start, end

    if window_lower == "tomorrow":
        start = (now + timedelta(days=1)).replace(hour=0, minute=0, second=0, microsecond=0)
        end = start + timedelta(days=1)
        return start, end

    if window_lower in ("this week", "week"):
        start = now
        end = now + timedelta(weeks=1)
        return start, end

    match = _WINDOW_PATTERN.search(window_lower)
    if match:
        amount = int(match.group(1))
        unit = match.group(2).lower()
        delta_map = {
            "minute": timedelta(minutes=amount),
            "hour": timedelta(hours=amount),
            "day": timedelta(days=amount),
            "week": timedelta(weeks=amount),
        }
        return now, now + delta_map[unit]

    # Default: next 24 hours
    logger.warning("could_not_parse_time_window", window=window)
    return now, now + timedelta(hours=24)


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


class CalendarSource(BaseSource):
    def __init__(self, credentials_path: Path, token_path: Path) -> None:
        self._credentials_path = credentials_path
        self._token_path = token_path

    async def load(self, context: RunContext) -> list[CalendarEvent]:
        now = datetime.now(tz=timezone.utc)
        start, end = _parse_time_window(context.time_window, now)

        credentials = _get_credentials(self._credentials_path, self._token_path)
        service = build("calendar", "v3", credentials=credentials)

        result = (
            service.events()
            .list(
                calendarId="primary",
                timeMin=start.isoformat(),
                timeMax=end.isoformat(),
                singleEvents=True,
                orderBy="startTime",
                maxResults=50,
            )
            .execute()
        )

        events: list[CalendarEvent] = []
        for item in result.get("items", []):
            start_raw = item["start"].get("dateTime", item["start"].get("date"))
            end_raw = item["end"].get("dateTime", item["end"].get("date"))
            events.append(
                CalendarEvent(
                    title=item.get("summary", "(no title)"),
                    start=datetime.fromisoformat(start_raw),
                    end=datetime.fromisoformat(end_raw),
                    description=item.get("description"),
                    location=item.get("location"),
                    calendar_id=item.get("id"),
                )
            )

        logger.info("calendar_loaded", event_count=len(events), window=context.time_window)
        return events
