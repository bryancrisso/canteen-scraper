from pathlib import Path

import gspread
import structlog
from google.oauth2.service_account import Credentials

from canteen.models import MenuItem

log = structlog.get_logger()

_SHEETS_SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]


class GoogleSheetWriter:
    """Overwrites a single Google Sheets worksheet tab with today's menu."""

    def __init__(
        self,
        *,
        sa_path: Path,
        sheet_id: str,
        tab_name: str = "Menu",
    ) -> None:
        self.sa_path = sa_path
        self.sheet_id = sheet_id
        self.tab_name = tab_name

    def _get_or_create_worksheet(self) -> gspread.Worksheet:
        creds = Credentials.from_service_account_file(
            str(self.sa_path),
            scopes=_SHEETS_SCOPES,
        )
        client = gspread.authorize(creds)
        spreadsheet = client.open_by_key(self.sheet_id)
        try:
            return spreadsheet.worksheet(self.tab_name)
        except gspread.WorksheetNotFound:
            log.info("sheet_tab_creating", tab_name=self.tab_name)
            return spreadsheet.add_worksheet(title=self.tab_name, rows=200, cols=10)

    def replace_menu(self, items: list[MenuItem]) -> None:
        worksheet = self._get_or_create_worksheet()
        rows: list[list[str | int | float]] = [
            list(MenuItem.sheet_headers()),
            *(item.to_sheet_row() for item in items),
        ]
        worksheet.clear()
        worksheet.update(range_name="A1", values=rows)
        log.info(
            "sheet_updated",
            sheet_id=self.sheet_id,
            tab_name=self.tab_name,
            row_count=len(items),
        )


class StdoutSheetWriter:
    """Prints a clean formatted table of MenuItems to stdout (for --dry-run)."""

    def replace_menu(self, items: list[MenuItem]) -> None:
        headers = MenuItem.sheet_headers()
        string_rows = [[str(cell) for cell in item.to_sheet_row()] for item in items]

        widths = [len(h) for h in headers]
        for row in string_rows:
            for idx, cell in enumerate(row):
                widths[idx] = max(widths[idx], len(cell))

        def fmt_row(cols: list[str]) -> str:
            return " | ".join(col.ljust(widths[idx]) for idx, col in enumerate(cols))

        separator = "-+-".join("-" * w for w in widths)
        print(fmt_row(headers))
        print(separator)
        for row in string_rows:
            print(fmt_row(row))
