import argparse
import os
from collections.abc import Sequence
from pathlib import Path

from canteen import core
from canteen.config import Settings
from canteen.protocols import MenuScraper, SheetWriter, StatusPublisher
from canteen.scraper import FixtureMenuScraper, ViewTheMenuScraper
from canteen.sheets import GoogleSheetWriter, StdoutSheetWriter
from canteen.status import NoopStatusPublisher, PideckStatusPublisher

_DEFAULT_MENU_URL = "https://viewthe.menu/warv"


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="canteen-sync",
        description="Scrape canteen menus and sync nutrition data to Google Sheets.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print scraped menu table to stdout, skip Google Sheets and pideck.",
    )
    parser.add_argument(
        "--fixture",
        type=Path,
        default=None,
        help="Path to a local HTML menu fixture file for offline runs.",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> None:
    args = _build_parser().parse_args(argv)

    scraper: MenuScraper
    sheets: SheetWriter
    status: StatusPublisher

    if args.dry_run:
        menu_url = os.environ.get("MENU_URL", _DEFAULT_MENU_URL)
        scraper = (
            FixtureMenuScraper(args.fixture)
            if args.fixture is not None
            else ViewTheMenuScraper(menu_url)
        )
        sheets = StdoutSheetWriter()
        status = NoopStatusPublisher()
    else:
        settings = Settings()  # type: ignore[call-arg]
        scraper = (
            FixtureMenuScraper(args.fixture)
            if args.fixture is not None
            else ViewTheMenuScraper(settings.menu_url)
        )
        sheets = GoogleSheetWriter(
            sa_path=settings.gcp_sa_path,
            sheet_id=settings.canteen_sheet_id,
            tab_name=settings.sheet_tab,
        )
        status = (
            PideckStatusPublisher(
                base_url=settings.pideck_url,
                status_id=settings.pideck_status_id,
            )
            if settings.pideck_url.strip()
            else NoopStatusPublisher()
        )

    core.run_sync(scraper=scraper, sheets=sheets, status=status)


if __name__ == "__main__":
    main()
