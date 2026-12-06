from fastapi import APIRouter, HTTPException
from app.services.influx import query_benchmarks, query_leaderboard
from app.services.redis_service import set_cached_leaderboard, get_cached_leaderboard
from app import config
from app.routers.battle import VALID_CATEGORIES

router = APIRouter(prefix="/benchmarks", tags=["Benchmarks"])

# Valid metrics models can submit
VALID_METRICS = {"accuracy", "provider_latency_ms", "tokens_per_second"}


@router.get("/leaderboard")
async def get_leaderboard(category: str, judge: str, metric: str = "accuracy"):
    # These values are pasted into a database query, so only accept ones we know.
    if category not in VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid category. Must be one of {VALID_CATEGORIES}")
    if metric not in VALID_METRICS:
        raise HTTPException(status_code=400, detail=f"Invalid metric. Must be one of {sorted(VALID_METRICS)}")
    if judge not in config.BATTLE_MODELS:
        raise HTTPException(status_code=400, detail="Unknown judge")

    cached = await get_cached_leaderboard(category, judge, metric)
    if cached is not None:
        return {"leaderboard": cached, "source": "cache"}

    results = query_leaderboard(category, judge, metric)
    await set_cached_leaderboard(results, category, judge, metric)
    return {"leaderboard": results, "source": "influxdb"}

@router.get("/{model_name}/{metric}")
async def get_benchmarks(model_name: str, metric: str, hours: int = 1):
    if metric not in VALID_METRICS:
        raise HTTPException(
            status_code=400,
            detail=f"Invalid metric. Must be one of: {VALID_METRICS}"
        )
    results = query_benchmarks(model_name, metric, hours)
    return {"model_name": model_name, "metric": metric, "data": results}