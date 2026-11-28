from fastapi import APIRouter, HTTPException

from schemas.ai import AiEstimateRequest, AiEstimateResponse
from services.ai import estimate_food, AiNotConfiguredError, AiUnavailableError, AiInvalidImageError

router = APIRouter()

# Synchronní def → FastAPI ho spustí ve vlákně, dlouhé čekání na AI neblokuje ostatní požadavky
@router.post("/estimate", response_model=AiEstimateResponse)
def estimate(request: AiEstimateRequest):
    """Odhadne položky a nutriční hodnoty (na 100 g + gramy) z popisu a/nebo fotky jídla. Nic neukládá."""
    try:
        items, model = estimate_food(request.text, request.image)
    except AiNotConfiguredError:
        raise HTTPException(status_code=503, detail="AI odhad není na serveru nastavený.")
    except AiInvalidImageError:
        raise HTTPException(status_code=400, detail="Fotku se nepodařilo načíst. Zkus jinou.")
    except AiUnavailableError:
        raise HTTPException(status_code=503, detail="AI teď neodpovídá. Zkus to za chvíli nebo zapiš ručně.")
    return AiEstimateResponse(items=items, model=model)
