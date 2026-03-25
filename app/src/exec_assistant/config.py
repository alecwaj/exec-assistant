from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Anthropic
    anthropic_api_key: str
    anthropic_model: str = "claude-opus-4-6"

    # Google Calendar
    google_credentials_path: Path = Path("credentials.json")
    google_token_path: Path = Path("token.json")

    # Obsidian
    obsidian_vault_path: Path

    # Telegram
    telegram_bot_token: str

    # Gmail
    email_address: str
    email_app_password: str
    email_smtp_host: str = "smtp.gmail.com"
    email_smtp_port: int = 587
    email_imap_host: str = "imap.gmail.com"
    email_imap_port: int = 993

    # Behaviour
    default_time_window: str = "today"
    log_level: str = "INFO"
    dry_run: bool = False

    # Paths
    goals_file: Path = Field(default=Path(__file__).parent.parent.parent.parent / "context" / "goals.md")
    history_dir: Path = Field(default=Path(__file__).parent.parent.parent.parent / "reports")


_settings: Settings | None = None


def get_settings() -> Settings:
    global _settings
    if _settings is None:
        _settings = Settings()
    return _settings
