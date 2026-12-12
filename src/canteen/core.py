from datetime import date

import structlog

from canteen.models import MenuItem
from canteen.protocols import MenuScraper, SheetWriter, StatusPublisher

log = structlog.get_logger()


def next_run_ttl(today: date | None = None) -> str:
    """Return a pideck TTL that bridges cleanly to the next weekday 07:30 run (+2h buffer)."""
    current = today or date.today()
    weekday = current.weekday()
    if weekday == 4:
        return "74h"
    if weekday == 5:
        return "50h"
    return "26h"


def deduplicate(items: list[MenuItem]) -> list[MenuItem]:
    """Preserves order while removing duplicates"""
    return list(dict.fromkeys(items))


def run_sync(
    *,
    scraper: MenuScraper,
    sheets: SheetWriter,
    status: StatusPublisher,
    today: date | None = None,
) -> int:
    """Execute the full Scrape -> Process -> Sheets -> Status pipeline."""
    ttl = next_run_ttl(today)
    status.push(value="SYNC", level="info", ttl="10m")

    try:
        raw_items = scraper.fetch_menu()
        items = deduplicate(raw_items)

        if not items:
            log.warning("menu_empty", msg="0 dishes scraped; skipping sheet overwrite")
            status.push(value="0 DISH", level="warn", ttl=ttl)
            return 0

        sheets.replace_menu(items)
        log.info("menu_synced", count=len(items))
        status.push(value=f"{len(items)} OK", level="ok", ttl=ttl)
        return len(items)

    except Exception:
        log.exception("menu_sync_failed")
        status.push(value="FAIL", level="error", ttl=ttl)
        raise
