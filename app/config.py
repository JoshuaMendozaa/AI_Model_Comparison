import os 

def _csv(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]

BATTLE_MODELS: list[str] = _csv("BATTLE_MODELS")