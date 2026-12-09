from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional
import asyncio
import json
import random
from pathlib import Path
from app.services.providers.llm_provider import run_model
from app.services.judge import judge_response
from app.services.websocket_manager import manager
from app.services.redis_service import invalidate_cache, set_cached_leaderboard
from app import config
from app.services.influx import write_benchmark, query_leaderboard

router = APIRouter(prefix="/battle", tags=["battle"])

VALID_CATEGORIES = ["reasoning", "coding", "knowledge", "creative"]

PROMPT_PATH = Path(__file__).parent.parent / "prompts" / "prompts.json"
with open(PROMPT_PATH) as f:
    PROMPT_LIBRARY = json.load(f)   

class BattleRequest(BaseModel):
    category: str
    models: Optional[list[str]] = None
    prompt: Optional[str] = None    
    judge: str

class BattleResponse(BaseModel):
    battle_id: str
    category: str
    prompt: str
    results: list[dict]   
    winner: str

@router.get("/models/available")
async def get_available_models():
    return {"models": config.BATTLE_MODELS}
    
@router.post("/start")
async def start_battle(request: BattleRequest):
    if request.category not in VALID_CATEGORIES:
        raise HTTPException(status_code=400, detail=f"Invalid category. Must be one of {VALID_CATEGORIES}")
    
    if not request.models or len(request.models) < 2:   
        raise HTTPException(status_code=400, detail="At least 2 models must be provided for a battle.")
    
    if request.judge in request.models:
        raise HTTPException(status_code=400, detail="Judge cannot be in models due to bias")

    not_allowed = [m for m in request.models + [request.judge] if m not in config.BATTLE_MODELS]
    if len(set(request.models)) != len(request.models):
        raise HTTPException(status_code=400, detail="Each model can only fight once per battle.")
    if not_allowed:
        raise HTTPException(status_code=400, detail=f"Models not allowed: {not_allowed}. Allowed models: {config.BATTLE_MODELS}")
    prompt = request.prompt or random.choice(PROMPT_LIBRARY[request.category])   

    print(f"Starting battle with prompt: {prompt} for models: {request.models}")

    await manager.broadcast({
        "type": "battle_start",
        "category": request.category,
        "models": request.models,
        "prompt": prompt,
        "judge": request.judge,
    })

    print("> Running models...")
    model_tasks = [run_model(model, prompt) for model in request.models]   
    battle_results = await asyncio.gather(*model_tasks) 

    print("> Judging results...")
    answered = [r for r in battle_results if not r.error]
    all_scores = await asyncio.gather(
                *[judge_response(prompt, r.response, request.judge, request.category) for r in answered]
    )
    scores_by_model = dict(zip([r.model_name for r in answered], all_scores))

    results = []
    tags = {"category": request.category, "judge": request.judge}
    for result in battle_results:
        scores = scores_by_model.get(result.model_name)

        if not result.error:
            write_benchmark(result.model_name, "provider_latency_ms", result.provider_latency_ms, **tags)
            write_benchmark(result.model_name, "tokens_per_second", result.tokens_per_second, **tags)
        if scores is not None:
            write_benchmark(result.model_name, "accuracy", scores["overall"], **tags)
        else:
            print(f"Not scored: {result.model_name} ({result.error or 'judge failed'})")

        results.append({
            "model": result.model_name,
            "response": result.response,
            "provider_latency_ms": result.provider_latency_ms,
            "tokens_per_second": result.tokens_per_second,
            "scores": scores,
            "error": result.error,
        })

    scored = [r for r in results if r["scores"]]
    winner = max(scored, key=lambda r: r["scores"]["overall"])["model"] if scored else "No valid responses"

    await invalidate_cache(request.category, request.judge)
    leaderboard = query_leaderboard(request.category, request.judge, "accuracy")
    await set_cached_leaderboard(leaderboard, request.category, request.judge, "accuracy")

    await manager.broadcast({
        "type": "battle_results",
        "category": request.category,
        "prompt": prompt,
        "results": results,
        "winner": winner,
        "leaderboard": leaderboard
    })
       
    print(f"Battle complete! Winner: {winner}")

    import uuid
    return {
        "battle_id": str(uuid.uuid4()),  
        "category": request.category,
        "prompt": prompt,
        "results": results,
        "winner": winner
    }

@router.get("/prompts/{category}")
async def get_prompts(category: str):
    "preview available prompts for a category"
    if category not in VALID_CATEGORIES:
        raise HTTPException(
            status_code=400, 
            detail=f"Invalid category. Must be one of {VALID_CATEGORIES}"
        )
    return {
        "category": category,
        "prompts": PROMPT_LIBRARY[category]
    }
