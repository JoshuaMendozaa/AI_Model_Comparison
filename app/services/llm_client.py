import os 
import time
from dataclasses import dataclass
import asyncio

import httpx

RETRYABLE_STATUS_CODES = {429, 500, 502, 503}
MAX_ATTEMPTS = 3

def _elapsed_ms(start_time: float) -> float:
    return round((time.perf_counter() - start_time) * 1000, 2)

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

async def chat(model: str, prompt: str, temperature: float = 0.7, max_tokens: int = 2048) -> ChatResult:
    headers = {"Content-Type": "application/json"}
    if LLM_API_KEY:
        headers["Authorization"] = f"Bearer {LLM_API_KEY}"

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "max_tokens": max_tokens,
    }

    async with httpx.AsyncClient(base_url=LLM_BASE_URL, timeout=LLM_TIMEOUT_SECONDS) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            start = time.perf_counter()
            try:
                response = await client.post("/chat/completions", headers=headers, json=payload)
            except httpx.RequestError as e:
                return ChatResult("", _elapsed_ms(start), 0, 0, error=f"{type(e).__name__}: {str(e)}")
            latency_ms = _elapsed_ms(start)

            if response.status_code in RETRYABLE_STATUS_CODES and attempt < MAX_ATTEMPTS:
                await asyncio.sleep(1 * attempt)  # Exponential backoff
                continue
            break

        if response.is_error:
            return ChatResult("", latency_ms, 0, 0, error=f"HTTP {response.status_code}: {response.text}")

        try:
            data = response.json()
            message = data["choices"][0]["message"]
        except (ValueError, KeyError, IndexError) as e:
            return ChatResult("", latency_ms, 0, 0, error=f"Unexpected response format: {e}")

        usage = data.get("usage") or {}
        return ChatResult(
            text=message.get("content") or "",
            latency_ms=latency_ms,
            prompt_tokens=usage.get("prompt_tokens", 0),
            completion_tokens=usage.get("completion_tokens", 0),
        )