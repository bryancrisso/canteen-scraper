import re
import time
from datetime import date
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

import httpx
import structlog
from bs4 import BeautifulSoup, Tag

from canteen.models import MenuItem

log = structlog.get_logger()

_USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
_MAX_RETRIES = 2
_RETRY_BACKOFF_SECONDS = 0.5


def _parse_float(raw: str | None) -> float | None:
    if not raw:
        return None
    cleaned = raw.replace(",", "").strip()
    match = _NUMBER_RE.search(cleaned)
    if not match:
        return None
    try:
        return float(match.group(0))
    except ValueError:
        return None


def _parse_int(raw: str | None) -> int | None:
    value = _parse_float(raw)
    if value is None:
        return None
    return round(value)


def _split_top_level_commas(text: str) -> list[str]:
    """Split a comma-separated string while preserving commas inside parentheses."""
    parts: list[str] = []
    current: list[str] = []
    depth = 0
    for ch in text:
        if ch == "(":
            depth += 1
            current.append(ch)
        elif ch == ")":
            depth = max(0, depth - 1)
            current.append(ch)
        elif ch == "," and depth == 0:
            token = "".join(current).strip()
            if token:
                parts.append(token)
            current = []
        else:
            current.append(ch)
    tail = "".join(current).strip()
    if tail:
        parts.append(tail)
    return parts


def _extract_meal_period(soup: BeautifulSoup) -> str:
    selector_name = soup.select_one(".k10-menu-selector__name")
    raw_title = (
        selector_name.get_text(strip=True)
        if selector_name
        else (soup.title.get_text(strip=True) if soup.title else "")
    )
    if not raw_title:
        return "Menu"
    if "," in raw_title:
        candidate = raw_title.rsplit(",", maxsplit=1)[-1].strip()
        if candidate:
            return candidate
    return raw_title.strip()


def _extract_category(recipe_el: Tag) -> str:
    ancestors: list[str] = []
    for parent in recipe_el.parents:
        if not isinstance(parent, Tag):
            continue
        classes = parent.get("class")
        if isinstance(classes, list) and "k10-course" in classes:
            name_el = parent.find(class_="k10-course__name")
            if name_el is not None:
                name = name_el.get_text(strip=True).rstrip(":").strip()
                if name:
                    ancestors.append(name)
    if not ancestors:
        return "Uncategorized"
    return " > ".join(reversed(ancestors))


def _extract_nutrition(
    recipe_el: Tag,
) -> tuple[int | None, float | None, float | None, float | None]:
    sections = recipe_el.select(".k10-recipe-modal__nutrients")
    if not sections:
        return (None, None, None, None)

    chosen: Tag | None = None
    for section in sections:
        caption_el = section.select_one(".k10-recipe-modal__nutrients-caption")
        caption = caption_el.get_text(strip=True).lower() if caption_el else ""
        if "portion" in caption or "serving" in caption:
            chosen = section
            break
    if chosen is None:
        chosen = sections[0]

    calories: int | None = None
    protein: float | None = None
    carbs: float | None = None
    fat: float | None = None

    for row in chosen.select("tr"):
        cells = row.select("td")
        if len(cells) < 2:
            continue
        label = cells[0].get_text(strip=True).lower()
        raw_val = cells[1].get_text(strip=True)

        if ("kcal" in label or "calories" in label) and calories is None:
            calories = _parse_int(raw_val)
        elif "protein" in label and protein is None:
            protein = _parse_float(raw_val)
        elif "carb" in label and "sugar" not in label and carbs is None:
            carbs = _parse_float(raw_val)
        elif "fat" in label and "sat" not in label and fat is None:
            fat = _parse_float(raw_val)

    return (calories, protein, carbs, fat)


def _extract_allergens(recipe_el: Tag) -> list[str]:
    allergens: list[str] = []
    seen: set[str] = set()
    for val_el in recipe_el.select(
        ".k10-recipe-modal__allergens_contains .k10-recipe-modal__allergens_value"
    ):
        for token in _split_top_level_commas(val_el.get_text(strip=True)):
            if token and token not in seen:
                seen.add(token)
                allergens.append(token)
    return allergens


def extract_submenu_ids(html: str) -> list[str]:
    """Return additional Ten Kites submenu GUIDs listed in the menu selector."""
    if not html or not html.strip():
        return []
    soup = BeautifulSoup(html, "html.parser")
    menu_section = soup.select_one("section.k10-menus")
    current_id = (
        str(menu_section.get("data-menu-identifier", "")).strip()
        if menu_section is not None
        else ""
    )

    extra_ids: list[str] = []
    seen: set[str] = {current_id} if current_id else set()
    for li in soup.select(".k10-menu-selector__options-li"):
        mguid = str(li.get("data-menu-identifier", "")).strip()
        if mguid and mguid not in seen:
            seen.add(mguid)
            extra_ids.append(mguid)
    return extra_ids


def parse_menu_html(html: str, menu_date: str) -> list[MenuItem]:
    """Parse a Ten Kites / viewthe.menu HTML document into MenuItem records."""
    if not html or not html.strip():
        return []

    soup = BeautifulSoup(html, "html.parser")
    meal_period = _extract_meal_period(soup)
    items: list[MenuItem] = []

    for recipe_el in soup.select(".k10-recipe"):
        classes = recipe_el.get("class")
        if isinstance(classes, list) and (
            "k10-recipe_info" in classes or "k10-recipe_info-recipe" in classes
        ):
            continue

        name_el = recipe_el.select_one(".k10-recipe__name") or recipe_el.select_one(
            ".k10-recipe-modal__title_recipe-name"
        )
        if name_el is None:
            continue
        dish_name = name_el.get_text(strip=True)
        if not dish_name:
            continue

        category = _extract_category(recipe_el)
        calories_kcal, protein_g, carbs_g, fat_g = _extract_nutrition(recipe_el)
        allergens = _extract_allergens(recipe_el)

        items.append(
            MenuItem(
                date=menu_date,
                meal_period=meal_period,
                category=category,
                dish_name=dish_name,
                calories_kcal=calories_kcal,
                protein_g=protein_g,
                carbs_g=carbs_g,
                fat_g=fat_g,
                allergens=allergens,
            )
        )

    return items


def _with_mguid(url: str, mguid: str) -> str:
    parts = urlsplit(url)
    params = [(k, v) for k, v in parse_qsl(parts.query) if k != "mguid"]
    params.append(("mguid", mguid))
    return urlunsplit(
        (parts.scheme, parts.netloc, parts.path, urlencode(params), parts.fragment)
    )


class ViewTheMenuScraper:
    """Fetches and parses live menus from viewthe.menu (Ten Kites)."""

    def __init__(self, url: str, timeout: float = 15.0) -> None:
        self.url = url
        self.timeout = timeout

    def _get_with_retries(self, client: httpx.Client, url: str) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                response = client.get(url)
                if response.status_code >= 500:
                    response.raise_for_status()
                response.raise_for_status()
                return response
            except httpx.HTTPStatusError as exc:
                if exc.response.status_code < 500:
                    raise
                last_exc = exc
            except httpx.HTTPError as exc:
                last_exc = exc

            if attempt < _MAX_RETRIES:
                delay = _RETRY_BACKOFF_SECONDS * (attempt + 1)
                log.warning(
                    "menu_fetch_retry",
                    url=url,
                    attempt=attempt + 1,
                    delay_s=delay,
                    error=str(last_exc),
                )
                time.sleep(delay)

        assert last_exc is not None
        raise last_exc

    def fetch_menu(self) -> list[MenuItem]:
        menu_date = date.today().isoformat()
        headers = {"User-Agent": _USER_AGENT}
        with httpx.Client(
            http2=True,
            follow_redirects=True,
            timeout=self.timeout,
            headers=headers,
        ) as client:
            primary_response = self._get_with_retries(client, self.url)
            primary_html = primary_response.text
            items = parse_menu_html(primary_html, menu_date)

            for mguid in extract_submenu_ids(primary_html):
                sub_url = _with_mguid(self.url, mguid)
                sub_response = self._get_with_retries(client, sub_url)
                items.extend(parse_menu_html(sub_response.text, menu_date))

        return items


class FixtureMenuScraper:
    """Reads and parses a local HTML fixture file for offline/dry-run runs."""

    def __init__(self, path: Path, menu_date: str | None = None) -> None:
        self.path = path
        self.menu_date = menu_date

    def fetch_menu(self) -> list[MenuItem]:
        html = self.path.read_text(encoding="utf-8")
        target_date = self.menu_date or date.today().isoformat()
        return parse_menu_html(html, target_date)
