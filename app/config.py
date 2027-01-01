import os 

def _csv(name: str) -> list[str]:
    return [item.strip() for item in os.getenv(name, "").split(",") if item.strip()]

BATTLE_MODELS: list[str] = _csv("BATTLE_MODELS")

# Each battle spends API quota, so cap how much 
MAX_FIGHTERS = 4
BATTLES_PER_IP_PER_HOUR = int(os.getenv("BATTLES_PER_IP_PER_HOUR", "5"))
BATTLES_PER_DAY = int(os.getenv("BATTLES_PER_DAY", "100"))