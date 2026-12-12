# Canteen Nutrition Pipeline

Scrapes daily canteen menus and per-portion nutritional data from `viewthe.menu` (Ten Kites), overwrites a single Google Sheets tab (`Menu`) for downstream Gemini / NotebookLM consumption, and pushes pipeline status updates to a local Stream Deck daemon (`pideck`).

## Architecture

- **`src/canteen/models.py`** — Frozen Pydantic `MenuItem` model and sheet row serialization.
- **`src/canteen/protocols.py`** — `MenuScraper`, `SheetWriter`, and `StatusPublisher` `Protocol` contracts.
- **`src/canteen/config.py`** — `pydantic-settings` configuration loaded from environment / `.env`.
- **`src/canteen/core.py`** — Pipeline orchestration (`run_sync`), deduplication, and weekday-aware status TTLs (`26h` Mon–Thu, `74h` Fri).
- **`src/canteen/scraper.py`** — Pure `parse_menu_html` / `extract_submenu_ids` functions, synchronous HTTP/2 `ViewTheMenuScraper` (with retries and submenu traversal), and offline `FixtureMenuScraper`.
- **`src/canteen/sheets.py`** — Headless service-account `GoogleSheetWriter` (clear + single batched update) and `StdoutSheetWriter` for dry runs.
- **`src/canteen/status.py`** — `PideckStatusPublisher` (3s timeout, swallows `httpx.HTTPError`) and `NoopStatusPublisher`.
- **`src/canteen/cli.py`** — `canteen-sync` CLI entrypoint.

## Configuration

Set the following environment variables (or place them in `.env`):

| Variable | Required | Default | Description |
| --- | --- | --- | --- |
| `CANTEEN_SHEET_ID` | Yes (live) | — | Target Google Spreadsheet ID |
| `GCP_SA_PATH` | Yes (live) | — | Path to Google Cloud Service Account JSON key |
| `MENU_URL` | No | `https://viewthe.menu/warv` | Menu URL to scrape |
| `SHEET_TAB` | No | `Menu` | Worksheet tab name to overwrite |
| `PIDECK_URL` | No | `http://127.0.0.1` | Base URL for pideck status daemon (empty disables) |
| `PIDECK_STATUS_ID` | No | `canteen` | Status tile ID sent to pideck |

## Usage

Install dependencies with [`uv`](https://docs.astral.sh/uv/):

```bash
uv sync
```

Run a live sync:

```bash
uv run canteen-sync
```

Dry run (prints formatted table to stdout, skips Google Sheets and pideck; does not require `CANTEEN_SHEET_ID` or `GCP_SA_PATH`):

```bash
uv run canteen-sync --dry-run
```

Offline dry run against the local HTML fixture:

```bash
uv run canteen-sync --dry-run --fixture tests/fixtures/menu_sample.html
```

## Development & Verification

```bash
uv run ruff check .
uv run pyright
uv run pytest
```

## Deployment (systemd)

Unit files are provided in `deploy/systemd/`:

- `canteen-scraper.service` — Oneshot service running `canteen-sync` with `EnvironmentFile=/opt/scrapers/secrets/.env`.
- `canteen-scraper.timer` — Runs weekdays at `07:30:00` (`RandomizedDelaySec=5m`, `Persistent=true`).

```bash
sudo cp deploy/systemd/canteen-scraper.{service,timer} /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now canteen-scraper.timer
```
