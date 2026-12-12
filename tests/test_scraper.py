from pathlib import Path

from canteen.models import MenuItem
from canteen.scraper import (
    FixtureMenuScraper,
    extract_submenu_ids,
    parse_menu_html,
)

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "menu_sample.html"


def test_parse_menu_html_from_fixture() -> None:
    html = FIXTURE_PATH.read_text(encoding="utf-8")
    items = parse_menu_html(html, "2026-12-14")

    assert len(items) == 22
    assert all(isinstance(item, MenuItem) for item in items)

    for item in items:
        assert item.date == "2026-12-14"
        assert item.meal_period == "Cold Breakfast"
        assert item.category == "Daily > Cold breakfast items*"
        assert item.dish_name == item.dish_name.strip()
        assert item.dish_name
        assert not item.dish_name.startswith("*Please note")

    by_name = {item.dish_name: item for item in items}

    soya = by_name["Soya yoghurt"]
    assert soya.calories_kcal == 50
    assert soya.protein_g == 4.0
    assert soya.carbs_g == 2.1
    assert soya.fat_g == 2.3
    assert soya.allergens == ["Soya"]

    bircher = by_name["Bircher muesli"]
    assert bircher.calories_kcal == 30
    assert bircher.allergens == ["Milk", "Cereals with Gluten (Oats)"]

    coconut = by_name["Coconut yoghurt"]
    assert coconut.calories_kcal == 124
    assert coconut.allergens == []


def test_extract_submenu_ids_from_fixture() -> None:
    html = FIXTURE_PATH.read_text(encoding="utf-8")
    submenus = extract_submenu_ids(html)

    assert len(submenus) == 5
    assert "f61937d2-5725-483e-b729-0090cd8e7824" not in submenus
    assert "73bd4278-43e0-427a-82ee-bc7f28c9e052" in submenus


def test_parse_menu_html_empty_returns_empty_list() -> None:
    assert parse_menu_html("", "2026-12-14") == []
    assert parse_menu_html("   \n\t  ", "2026-12-14") == []
    assert parse_menu_html("<html><body><p>No menu</p></body></html>", "2026-12-14") == []


def test_parse_menu_html_missing_and_formatted_macros() -> None:
    html = """
    <html>
      <head><title>14th - 18th Dec, Lunch</title></head>
      <body>
        <div class="k10-course k10-course_level_1">
          <div class="k10-course__name">Monday</div>
          <div class="k10-course k10-course_level_2">
            <div class="k10-course__name">Mains:</div>
            <div class="k10-recipe">
              <span class="k10-recipe__name">  Pork Carnitas  </span>
              <div class="k10-recipe-modal__allergens_contains">
                <div class="k10-recipe-modal__allergens_value">
                  Milk, Tree Nuts (Almonds, Walnuts), Soya
                </div>
              </div>
              <div class="k10-recipe-modal__nutrients">
                <div class="k10-recipe-modal__nutrients-caption">Nutrition (per portion)</div>
                <table>
                  <tr><td>Energy (kCal)</td><td>1,459 kcal</td></tr>
                  <tr><td>Protein (g)</td><td>12.5g</td></tr>
                  <tr><td>Carb (g)</td><td>N/A</td></tr>
                  <tr><td>Fat (g)</td><td>-</td></tr>
                </table>
              </div>
            </div>
            <div class="k10-recipe">
              <span class="k10-recipe__name">Mystery Soup</span>
            </div>
          </div>
        </div>
      </body>
    </html>
    """
    items = parse_menu_html(html, "2026-12-14")
    assert len(items) == 2

    pork = items[0]
    assert pork.meal_period == "Lunch"
    assert pork.category == "Monday > Mains"
    assert pork.dish_name == "Pork Carnitas"
    assert pork.calories_kcal == 1459
    assert pork.protein_g == 12.5
    assert pork.carbs_g is None
    assert pork.fat_g is None
    assert pork.allergens == ["Milk", "Tree Nuts (Almonds, Walnuts)", "Soya"]

    soup = items[1]
    assert soup.dish_name == "Mystery Soup"
    assert soup.calories_kcal is None
    assert soup.protein_g is None
    assert soup.carbs_g is None
    assert soup.fat_g is None
    assert soup.allergens == []


def test_fixture_menu_scraper() -> None:
    scraper = FixtureMenuScraper(FIXTURE_PATH, menu_date="2026-12-14")
    items = scraper.fetch_menu()
    assert len(items) == 22
    assert items[0].date == "2026-12-14"
