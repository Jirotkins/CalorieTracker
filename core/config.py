import os
from dotenv import load_dotenv

# Načte .env do workspacu
load_dotenv()

# Zkusí si vzít DATABASE_URL z .env souboru
# Pokud ho tam nenajde, použije sqlite:///./tracker.db
class Settings:
    DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./tracker.db")
    SECRET_KEY: str = os.getenv("SECRET_KEY", "fallback_tajny_klic")
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "1008000"))

    # AI odhad jídla — libovolné OpenAI-kompatibilní API (výchozí NVIDIA build.nvidia.com)
    # AI_MODELS = čárkami oddělené modely, zkouší se popořadě (fallback)
    AI_BASE_URL: str = os.getenv("AI_BASE_URL", "https://integrate.api.nvidia.com/v1")
    AI_API_KEY: str = os.getenv("AI_API_KEY", "")
    AI_MODELS: str = os.getenv("AI_MODELS", "")
    # Modely, které vidí obrázky (odhad z fotky) — fotky se posílají jen jim
    AI_VISION_MODELS: str = os.getenv("AI_VISION_MODELS", "")
    # Volitelný záložní poskytovatel (když primární úplně selže, např. skončí trial)
    AI_FALLBACK_BASE_URL: str = os.getenv("AI_FALLBACK_BASE_URL", "")
    AI_FALLBACK_API_KEY: str = os.getenv("AI_FALLBACK_API_KEY", "")
    AI_FALLBACK_MODELS: str = os.getenv("AI_FALLBACK_MODELS", "")
    AI_FALLBACK_VISION_MODELS: str = os.getenv("AI_FALLBACK_VISION_MODELS", "")
    # Timeout jednoho pokusu (s) — celkové čekání může být až timeout × počet modelů
    AI_TIMEOUT_SECONDS: int = int(os.getenv("AI_TIMEOUT_SECONDS", "30"))

# Instance pro import v projektu
settings = Settings()