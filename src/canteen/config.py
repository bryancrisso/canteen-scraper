from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Required (no default -> crashes on startup if missing)
    canteen_sheet_id: str
    gcp_sa_path: Path

    # Optional (sensible defaults)
    menu_url: str = "https://viewthe.menu/warv"
    sheet_tab: str = "Menu"
    pideck_url: str = "http://127.0.0.1"
    pideck_status_id: str = "canteen"
