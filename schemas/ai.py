from typing import Optional, Self
from pydantic import BaseModel, Field, model_validator
from schemas.meal_log import QuickEntry

class AiEstimateRequest(BaseModel):
    # Volný popis snědeného jídla, např. "velký slaný popcorn v kině a půllitr coly"
    # (u fotky nepovinný — slouží jako upřesnění, např. "snědl jsem polovinu")
    text: str = Field(default="", max_length=500)
    # Fotka jídla jako data URL (data:image/jpeg;base64,...) — cca do 6 MB
    image: Optional[str] = Field(default=None, max_length=8_000_000)

    @model_validator(mode="after")
    def check_input(self) -> Self:
        self.text = self.text.strip()
        if not self.image and len(self.text) < 2:
            raise ValueError("Zadej popis jídla nebo přilož fotku")
        if self.image and not self.image.startswith("data:image/"):
            raise ValueError("Fotka musí být data URL obrázku")
        return self

# Jedna položka odhadu = rychlý zápis + odhad snědených gramů (rovnou do POST /logs/)
class AiEstimateItem(QuickEntry):
    grams: int = Field(ge=1, le=5000)

class AiEstimateResponse(BaseModel):
    items: list[AiEstimateItem] = Field(min_length=1, max_length=10)
    # Který model odpověděl (pro ladění fallbacků)
    model: str
