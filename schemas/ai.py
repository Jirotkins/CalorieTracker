from pydantic import BaseModel, Field
from schemas.meal_log import QuickEntry

class AiEstimateRequest(BaseModel):
    # Volný popis snědeného jídla, např. "velký slaný popcorn v kině a půllitr coly"
    text: str = Field(min_length=2, max_length=500)

# Jedna položka odhadu = rychlý zápis + odhad snědených gramů (rovnou do POST /logs/)
class AiEstimateItem(QuickEntry):
    grams: int = Field(ge=1, le=5000)

class AiEstimateResponse(BaseModel):
    items: list[AiEstimateItem] = Field(min_length=1, max_length=10)
    # Který model odpověděl (pro ladění fallbacků)
    model: str
