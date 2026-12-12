from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

StatusLevel = Literal["ok", "info", "warn", "error"]


class MenuItem(BaseModel):
    model_config = ConfigDict(frozen=True, str_strip_whitespace=True)

    date: str  # ISO format: YYYY-MM-DD
    meal_period: str  # e.g. Breakfast, Lunch
    category: str  # e.g. Mains, Sides
    dish_name: str
    calories_kcal: int | None = None
    protein_g: float | None = None
    carbs_g: float | None = None
    fat_g: float | None = None
    allergens: list[str] = Field(default_factory=list)

    def __hash__(self) -> int:
        return hash(
            (
                self.date,
                self.meal_period,
                self.category,
                self.dish_name,
                self.calories_kcal,
                self.protein_g,
                self.carbs_g,
                self.fat_g,
                tuple(self.allergens),
            )
        )

    @classmethod
    def sheet_headers(cls) -> list[str]:
        return [
            "Date",
            "Meal_Period",
            "Category",
            "Dish_Name",
            "Calories_kcal",
            "Protein_g",
            "Carbs_g",
            "Fat_g",
            "Allergens",
        ]

    def to_sheet_row(self) -> list[str | int | float]:
        return [
            str(self.date),
            self.meal_period,
            self.category,
            self.dish_name,
            self.calories_kcal if self.calories_kcal is not None else "",
            self.protein_g if self.protein_g is not None else "",
            self.carbs_g if self.carbs_g is not None else "",
            self.fat_g if self.fat_g is not None else "",
            ", ".join(self.allergens),
        ]
