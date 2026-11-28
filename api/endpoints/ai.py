from fastapi import APIRouter, HTTPException

from schemas.ai import AiEstimateRequest, AiEstimateResponse
from services.ai import estimate_food, AiNotConfiguredError, AiUnavailableError

router = APIRouter()

# Synchronní def → FastAPI ho spustí ve vlákně, dlouhé čekání na AI neblokuje ostatní požadavky
@router.post("/estimate", response_model=AiEstimateResponse)
def estimate(request: AiEstimateRequest):
    """Odhadne položky a nutriční hodnoty (na 100 g + gramy) z volného popisu jídla. Nic neukládá."""
    try:
        items, model = estimate_food(request.text)
    except AiNotConfiguredError:
        raise HTTPException(status_code=503, detail="AI odhad není na serveru nastavený.")
    except AiUnavailableError:
        raise HTTPException(status_code=503, detail="AI teď neodpovídá. Zkus to za chvíli nebo zapiš ručně.")
    return AiEstimateResponse(items=items, model=model)
