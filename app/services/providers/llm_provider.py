from dataclasses import dataclass
from app.services.llm_client import chat, ChatResult

@dataclass
class BattleResult:
    model_name: str
    response: str
    provider_latency_ms: float
    tokens_per_second: float
    prompt_tokens: int
    response_tokens: int
    error: str = ''

async def run_model(model_name: str, prompt: str) -> BattleResult:
    result = await chat(model_name, prompt, temperature=0.7, max_tokens=2048)

    if not result.error and not result.text.strip():
        result.error = "Empty response (it may have used its whole token budget on reasoning)"

    seconds = result.latency_ms / 1000
    tokens_per_second = round(result.completion_tokens / seconds) if seconds > 0 else 0

    return BattleResult(
        model_name=model_name,
        response=result.text,
        provider_latency_ms=result.latency_ms,
        tokens_per_second=tokens_per_second,
        prompt_tokens=result.prompt_tokens,
        response_tokens=result.completion_tokens,
        error=result.error
    )