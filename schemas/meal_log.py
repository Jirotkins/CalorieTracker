from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Optional, Literal, Self
from datetime import datetime, date

# Povolené typy jídel dne (stejné pořadí jako v UI)
MealType = Literal["breakfast", "morning_snack", "lunch", "afternoon_snack", "dinner"]

# Rychlý zápis: jídlo mimo katalog (restaurace, kino…) — název + hodnoty na 100 g
# Stejný tvar bude vracet i AI odhad, aby šel rovnou předvyplnit do formuláře
class QuickEntry(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    calories_per_100g: int = Field(ge=0, le=1000)
    fat_per_100g: float = Field(default=0, ge=0, le=100)
    saturates_per_100g: float = Field(default=0, ge=0, le=100)
    carbs_per_100g: float = Field(default=0, ge=0, le=100)
    sugar_per_100g: float = Field(default=0, ge=0, le=100)
    protein_per_100g: float = Field(default=0, ge=0, le=100)
    salt_per_100g: float = Field(default=0, ge=0, le=100)

class MealLogCreate(BaseModel):
    meal_type: MealType
    food_id: Optional[int] = None
    recipe_id: Optional[int] = None
    custom: Optional[QuickEntry] = None
    amount_grams: Optional[int] = None
    date_consumed: Optional[datetime] = None
    portion_id: Optional[int] = None
    recipe_portion_id: Optional[int] = None

    @model_validator(mode="after")
    def check_single_source(self) -> Self:
        # Záznam je právě jedno z: jídlo, recept, rychlý zápis
        sources = [self.food_id, self.recipe_id, self.custom]
        if sum(source is not None for source in sources) != 1:
            raise ValueError("Záznam musí mít právě jedno z: food_id, recipe_id, custom")
        # Rychlý zápis nemá porce → gramy jsou povinné
        if self.custom is not None and not self.amount_grams:
            raise ValueError("Rychlý zápis musí mít amount_grams")
        return self

class MealLogResponse(BaseModel):
    id: int
    user_id: int
    food_id: Optional[int]
    recipe_id: Optional[int]
    custom_name: Optional[str] = None
    meal_type: str
    amount_grams: Optional[int]
    portion_id: Optional[int]
    recipe_portion_id: Optional[int]
    date_consumed: datetime

    model_config = ConfigDict(from_attributes=True)

class MealLogUpdate(BaseModel):
    meal_type: Optional[MealType] = None
    food_id: Optional[int] = None
    recipe_id: Optional[int] = None
    # Úprava rychlého zápisu (název a hodnoty na 100 g)
    custom: Optional[QuickEntry] = None
    amount_grams: Optional[int] = None
    date_consumed: Optional[datetime] = None
    portion_id: Optional[int] = None
    recipe_portion_id: Optional[int] = None

class LogItemResponse(BaseModel):
    id: int
    meal_type: str
    # ID pro editaci záznamu na frontendu
    food_id: Optional[int] = None
    recipe_id: Optional[int] = None
    portion_id: Optional[int] = None
    recipe_portion_id: Optional[int] = None
    amount_grams: int
    calories: int
    fat: float
    saturates: float
    carbs: float
    sugar: float
    protein: float
    salt: float
    food_name: Optional[str] = None
    recipe_name: Optional[str] = None
    # Rychlý zápis: název + hodnoty na 100 g (pro úpravu záznamu)
    custom: Optional[QuickEntry] = None
    portion_name: Optional[str] = None
    # Kolik porcí odpovídá amount_grams (např. 1.5 = "1,5× kus")
    portion_count: Optional[float] = None

class MealGroupSummary(BaseModel):
    meal_type: str
    total_calories: int = 0
    total_fat: float = 0.0
    total_saturates: float = 0.0
    total_carbs: float = 0.0
    total_sugar: float = 0.0
    total_protein: float = 0.0
    total_salt: float = 0.0

    items: list[LogItemResponse] = []

class DailySummary(BaseModel):
    total_calories: int
    total_protein: float
    total_carbs: float
    total_fat: float
    total_saturates: float
    total_sugar: float
    total_salt: float
    
    goal_calories: int
    goal_protein: float
    goal_carbs: float
    goal_fat: float
    goal_saturates: float
    goal_sugar: float
    goal_salt: float
    
    # Seznam záznamů (celých bloků podle typu jídla - "snídaně/oběd")
    meal_groups: list[MealGroupSummary] = []

    model_config = ConfigDict(from_attributes=True)

# Součty jednoho dne pro statistiky
class DayStats(BaseModel):
    day: date
    # Počet záznamů v deníčku (0 = den bez zápisu → nezapočítává se do průměrů)
    log_count: int = 0
    calories: int = 0
    fat: float = 0.0
    saturates: float = 0.0
    carbs: float = 0.0
    sugar: float = 0.0
    protein: float = 0.0
    salt: float = 0.0

# Odpověď GET /logs/stats — každý den v rozsahu (i prázdný) + aktuální cíle
class StatsResponse(BaseModel):
    start: date
    end: date

    goal_calories: int
    goal_protein: float
    goal_carbs: float
    goal_fat: float
    goal_saturates: float
    goal_sugar: float
    goal_salt: float

    days: list[DayStats] = []