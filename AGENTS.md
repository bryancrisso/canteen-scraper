Implement the leaf modules (`scraper.py`, `sheets.py`, `status.py`, `cli.py`) and offline tests against the existing contracts in `models.py`, `protocols.py`, `config.py`, and `core.py`.

Requirements:

1. `scraper.py`:
   - Implement `MenuScraper` using synchronous `httpx` (HTTP/2 enabled, realistic User-Agent, 15s timeout, 2 retries on transient 5xx/network errors).
   - Parse the payload structure shown in `tests/fixtures/menu_sample.*`. Keep parsing in pure functions separate from HTTP fetching so `tests/test_scraper.py` runs 100% offline.
   - Flatten nested submenus into `list[MenuItem]`, normalizing missing macros to `None` and joining allergens cleanly.

2. `sheets.py`:
   - Implement `SheetWriter` using `gspread` + `google.oauth2.service_account.Credentials` from `GCP_SA_PATH` (headless, no interactive OAuth).
   - Overwrite the single `Menu` worksheet tab (`worksheet.clear()` then a single batched `worksheet.update()` with header row + flattened rows) so the attached Gemini Notebook only sees today's dishes.

3. `status.py`:
   - Implement `StatusPublisher` posting JSON to `{PIDECK_URL}/api/status` with payload:
     `{"id": status_id, "label": "CANTEEN", "value": value, "level": level, "ttl": ttl}`.
   - Use a short timeout (3s) and swallow/log `httpx.HTTPError` — a down or unreachable Stream Deck daemon must never crash the pipeline.
   - Include a `NoopStatusPublisher` when `PIDECK_URL` is empty or `--dry-run` is passed.

4. `cli.py`:
   - Thin entrypoint using `argparse` supporting `--dry-run` (prints table to stdout, skips Sheets write, uses `NoopStatusPublisher`) and `--fixture <path>` (runs end-to-end against a local fixture).

5. Verification:
   - Ensure `uv run ruff check .`, `uv run pyright`, and `uv run pytest` all pass with zero errors.
