from datetime import date

import pytest

from canteen.core import run_sync
from canteen.models import MenuItem, StatusLevel


class FakeScraper:
    def __init__(
        self,
        items: list[MenuItem] | None = None,
        error: Exception | None = None,
    ) -> None:
        self._items = items or []
        self._error = error

    def fetch_menu(self) -> list[MenuItem]:
        if self._error is not None:
            raise self._error
        return list(self._items)


class FakeSheetWriter:
    def __init__(self) -> None:
        self.calls: list[list[MenuItem]] = []

    def replace_menu(self, items: list[MenuItem]) -> None:
        self.calls.append(list(items))


class FakeStatusPublisher:
    def __init__(self) -> None:
        self.events: list[tuple[str, StatusLevel, str]] = []

    def push(self, *, value: str, level: StatusLevel, ttl: str) -> None:
        self.events.append((value, level, ttl))


def _sample_item(name: str = "Grilled Chicken") -> MenuItem:
    return MenuItem(
        date="2026-12-14",
        meal_period="Lunch",
        category="Mains",
        dish_name=name,
        calories_kcal=450,
        protein_g=42.0,
        carbs_g=10.5,
        fat_g=15.0,
        allergens=["Soya"],
    )


@pytest.mark.parametrize(
    ("run_date", "expected_ttl"),
    [
        (date(2026, 12, 14), "26h"),  # Monday
        (date(2026, 12, 15), "26h"),  # Tuesday
        (date(2026, 12, 16), "26h"),  # Wednesday
        (date(2026, 12, 17), "26h"),  # Thursday
        (date(2026, 12, 18), "74h"),  # Friday
    ],
)
def test_run_sync_normal_flow_and_ttl(run_date: date, expected_ttl: str) -> None:
    item1 = _sample_item("Dish A")
    item2 = _sample_item("Dish B")
    scraper = FakeScraper(items=[item1, item2, item1])
    sheets = FakeSheetWriter()
    status = FakeStatusPublisher()

    count = run_sync(
        scraper=scraper,
        sheets=sheets,
        status=status,
        today=run_date,
    )

    assert count == 2
    assert len(sheets.calls) == 1
    assert sheets.calls[0] == [item1, item2]
    assert status.events == [
        ("SYNC", "info", "10m"),
        ("2 OK", "ok", expected_ttl),
    ]


def test_run_sync_empty_menu_skips_sheet_write() -> None:
    scraper = FakeScraper(items=[])
    sheets = FakeSheetWriter()
    status = FakeStatusPublisher()

    count = run_sync(
        scraper=scraper,
        sheets=sheets,
        status=status,
        today=date(2026, 12, 15),  # Tuesday
    )

    assert count == 0
    assert sheets.calls == []
    assert status.events == [
        ("SYNC", "info", "10m"),
        ("0 DISH", "warn", "26h"),
    ]


def test_run_sync_scraper_exception_pushes_fail_and_reraises() -> None:
    scraper = FakeScraper(error=RuntimeError("network down"))
    sheets = FakeSheetWriter()
    status = FakeStatusPublisher()

    with pytest.raises(RuntimeError, match="network down"):
        run_sync(
            scraper=scraper,
            sheets=sheets,
            status=status,
            today=date(2026, 12, 18),  # Friday
        )

    assert sheets.calls == []
    assert status.events == [
        ("SYNC", "info", "10m"),
        ("FAIL", "error", "74h"),
    ]
