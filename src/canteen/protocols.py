from typing import Protocol

from canteen.models import MenuItem, StatusLevel


class MenuScraper(Protocol):
    def fetch_menu(self) -> list[MenuItem]: ...


class SheetWriter(Protocol):
    def replace_menu(self, items: list[MenuItem]) -> None: ...


class StatusPublisher(Protocol):
    def push(self, *, value: str, level: StatusLevel, ttl: str) -> None: ...
