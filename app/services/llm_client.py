import os 
import time
from dataclasses import dataclass

import httpx

LLM_BASE_URL = os.getenv("LLM_BASE_URL", "https://openrouter.ai/api/v1")
LLM_API_KEY = os.getenv("LLM_API_KEY", "")
LLM_TIMEOUT_SECONDS = float(os.getenv("LLM_TIMEOUT_SECONDS", "90"))  

@dataclass
class ChatResult:
    text: str
    latency_ms: float
    prompt_tokens: int
    completion_tokens: int
    error: str = ''

async def chat(model: str, prompt: str, temperature: float = 0.7, max_tokens: int = 512) -> ChatResult:
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = f"Bearer {LLM_API_KEY}"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    start = time.perf_counter()
    try:
        async with httpx.AsyncClient(timeout=LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(f"{LLM_BASE_URL}/chat/completions", headers=headers, json=payload)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        response.raise_for_status()

        data = response.json()
        message = data["choices"][0]["message"]
        usage = data.get("usage") or {}
        return ChatResult(
            text=message.get("content", ""),
            latency_ms=latency_ms,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
        )
    except httpx.HTTPStatusError as e:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        return ChatResult("", elapsed, 0, 0, error=f"HTTP {e.response.status_code}: {e.response.text[:200]}")
    except Exception as e:
        elapsed = round((time.perf_counter() - start) * 1000, 2)
        return ChatResult("", elapsed, 0, 0, error=f"{type(e).__name__}: {e}")
    
