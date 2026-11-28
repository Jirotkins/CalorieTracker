"""AI odhad nutričních hodnot z volného popisu jídla.

Volá libovolné OpenAI-kompatibilní API (/chat/completions) — NVIDIA build.nvidia.com,
lokální llama.cpp server… Modely se zkouší popořadě: při chybě sítě, timeoutu, rate limitu
nebo nevalidní odpovědi (rozbitý JSON, nesmyslné hodnoty) se pokračuje dalším modelem.
Odhad z fotky jde jen na modely z AI_VISION_MODELS / AI_FALLBACK_VISION_MODELS.
"""
import base64
import io
import json
import logging
import re
import urllib.error
import urllib.request
from dataclasses import dataclass

from pydantic import ValidationError

from core.config import settings
from schemas.ai import AiEstimateItem

logger = logging.getLogger(__name__)


class AiNotConfiguredError(Exception):
    """V .env chybí API klíč nebo modely."""


class AiUnavailableError(Exception):
    """Žádný z modelů nevrátil použitelnou odpověď."""


class AiInvalidImageError(Exception):
    """Přiložený soubor nejde načíst jako obrázek."""


# Delší strana fotky pro AI — stačí na rozpoznání jídla a drží požadavek malý
# (NVIDIA API má limit na velikost obrázku vloženého přímo v požadavku)
AI_IMAGE_MAX_DIMENSION = 1024
AI_IMAGE_JPEG_QUALITY = 80


@dataclass
class _Candidate:
    base_url: str
    api_key: str
    model: str


SYSTEM_PROMPT = """You are a nutrition estimation assistant for a Czech calorie tracking app.
The user describes in Czech (or English) what they ate. Split the description into individual
food/drink items and estimate for each item:
- name: short Czech name of the item (include size/place if mentioned, e.g. "Popcorn slaný, velký (kino)")
- grams: estimated eaten amount in grams (for drinks use ml as grams). If no amount is given, assume a typical single serving.
- nutrition values PER 100 g: calories_per_100g (kcal, integer), protein_per_100g, carbs_per_100g,
  sugar_per_100g, fat_per_100g, saturates_per_100g, salt_per_100g (grams, numbers).
Use realistic values from common nutrition databases; for restaurant/cinema food use typical values.
If a photo is attached, identify every food and drink in it and estimate the portion sizes from the photo
(plate size, cutlery and packaging help with scale). Any text from the user refines the photo
(e.g. "I ate only half", "it was a large portion") and takes precedence over what the photo suggests.
Sugar must not exceed carbs, saturates must not exceed fat.

Respond with ONLY a JSON object, no markdown, no explanation, exactly in this shape:
{"items": [{"name": "...", "grams": 0, "calories_per_100g": 0, "protein_per_100g": 0, "carbs_per_100g": 0,
"sugar_per_100g": 0, "fat_per_100g": 0, "saturates_per_100g": 0, "salt_per_100g": 0}]}"""


def _split_models(value: str) -> list[str]:
    return [model.strip() for model in value.split(",") if model.strip()]


def _candidates(vision: bool = False) -> list[_Candidate]:
    """Pořadí pokusů: primární modely, pak modely záložního poskytovatele (u fotky jen vision modely)."""
    primary = settings.AI_VISION_MODELS if vision else settings.AI_MODELS
    fallback = settings.AI_FALLBACK_VISION_MODELS if vision else settings.AI_FALLBACK_MODELS
    candidates = []
    if settings.AI_API_KEY:
        candidates += [_Candidate(settings.AI_BASE_URL, settings.AI_API_KEY, m) for m in _split_models(primary)]
    if settings.AI_FALLBACK_BASE_URL and settings.AI_FALLBACK_API_KEY:
        candidates += [
            _Candidate(settings.AI_FALLBACK_BASE_URL, settings.AI_FALLBACK_API_KEY, m)
            for m in _split_models(fallback)
        ]
    return candidates


def _prepare_image(data_url: str) -> str:
    """Zmenší fotku (data URL) na max. AI_IMAGE_MAX_DIMENSION px a vrátí ji jako JPEG data URL."""
    # Pillow až tady — modul jde importovat i bez něj (lokální venv), fotky řeší jen produkce
    from PIL import Image, ImageOps

    try:
        raw = base64.b64decode(data_url.split(",", 1)[1], validate=True)
        with Image.open(io.BytesIO(raw)) as img:
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((AI_IMAGE_MAX_DIMENSION, AI_IMAGE_MAX_DIMENSION))
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=AI_IMAGE_JPEG_QUALITY)
    except Exception as e:
        raise AiInvalidImageError("Fotku se nepodařilo načíst") from e

    return "data:image/jpeg;base64," + base64.b64encode(buffer.getvalue()).decode("ascii")


def _user_message(text: str, image_url: str | None) -> dict:
    """Zpráva uživatele: jen text, nebo text + fotka (OpenAI formát content parts)."""
    if not image_url:
        return {"role": "user", "content": text}
    return {"role": "user", "content": [
        {"type": "text", "text": text or "Odhadni jídlo a pití na fotce."},
        {"type": "image_url", "image_url": {"url": image_url}},
    ]}


def _chat_completion(candidate: _Candidate, text: str, image_url: str | None = None) -> str:
    """Pošle jeden požadavek na /chat/completions a vrátí text odpovědi modelu."""
    body = json.dumps({
        "model": candidate.model,
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            _user_message(text, image_url),
        ],
        "temperature": 0.2,
        "max_tokens": 4096,
    }).encode("utf-8")

    req = urllib.request.Request(
        f"{candidate.base_url.rstrip('/')}/chat/completions",
        data=body,
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": f"Bearer {candidate.api_key}",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=settings.AI_TIMEOUT_SECONDS) as response:
        data = json.loads(response.read().decode("utf-8"))

    content = data["choices"][0]["message"].get("content")
    if not content:
        raise ValueError("Prázdná odpověď modelu")
    return content


def _parse_items(content: str) -> list[AiEstimateItem]:
    """Vytáhne JSON z odpovědi (i když model přidá <think>…</think> nebo ```json) a ověří ho."""
    # Uvažující modely můžou před odpověď vložit své přemýšlení
    content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
    start, end = content.find("{"), content.rfind("}")
    if start == -1 or end <= start:
        raise ValueError("Odpověď neobsahuje JSON")

    data = json.loads(content[start:end + 1])
    items = data.get("items") if isinstance(data, dict) else None
    if not items:
        raise ValueError("Odpověď neobsahuje žádné položky")

    parsed = []
    for raw in items[:10]:
        item = AiEstimateItem.model_validate(raw)
        # Pojistka proti nelogickým hodnotám (cukry > sacharidy apod.)
        item.sugar_per_100g = min(item.sugar_per_100g, item.carbs_per_100g)
        item.saturates_per_100g = min(item.saturates_per_100g, item.fat_per_100g)
        parsed.append(item)
    return parsed


def estimate_food(text: str, image: str | None = None) -> tuple[list[AiEstimateItem], str]:
    """Odhadne položky jídla z popisu a/nebo fotky (data URL). Vrátí (položky, model, který odpověděl)."""
    candidates = _candidates(vision=image is not None)
    if not candidates:
        raise AiNotConfiguredError("AI není nastavené (AI_API_KEY / AI_MODELS / AI_VISION_MODELS v .env)")

    image_url = _prepare_image(image) if image else None

    for candidate in candidates:
        try:
            content = _chat_completion(candidate, text, image_url)
            return _parse_items(content), candidate.model
        except urllib.error.HTTPError as e:
            # 401/403 = špatný klíč, 404 = neznámý model, 429 = rate limit, 5xx = výpadek
            detail = e.read().decode("utf-8", errors="replace")[:300]
            logger.warning("AI model %s selhal: HTTP %s %s", candidate.model, e.code, detail)
        except (urllib.error.URLError, TimeoutError) as e:
            logger.warning("AI model %s nedostupný: %s", candidate.model, e)
        except (ValueError, KeyError, IndexError, ValidationError) as e:
            # Rozbitý JSON nebo hodnoty mimo rozsah → zkusit další model
            logger.warning("AI model %s vrátil nepoužitelnou odpověď: %s", candidate.model, e)

    raise AiUnavailableError("Žádný AI model teď neodpověděl")
