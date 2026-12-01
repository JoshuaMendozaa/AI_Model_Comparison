import json 
import re

from app.services.llm_client import chat, ChatResult

CORRECTNESS_CUTOFF = 4    
WRONG_ANSWER_CAP = 10.0   

JUDGE_PROMPT = """You are an expert AI evaluator. Score the following response to this prompt.

PROMPT: {prompt}

RESPONSE: {response}

Score the response on these 5 dimensions, each from 0 to 10:
1. Correctness: Is the answer factually/logically correct?
2. Reasoning: Does it show clear step-by-step thinking?
3. Completeness: Does it fully address the prompt?
4. Conciseness: Is it free of unnecessary padding?
5. Coherence: Is it well structured and easy to follow?

You MUST respond with ONLY a JSON object. No thinking tags, no explanation, no extra text.
Respond with ONLY this exact format:
{{"correctness": 0, "reasoning": 0, "completeness": 0, "conciseness": 0, "coherence": 0, "overall": 0, "summary": "one sentence"}}"""

def _default_score(reason: str) -> dict:
    return {
        "correctness": 0,
        "reasoning": 0,
        "completeness": 0,
        "conciseness": 0,
        "coherence": 0,
        "overall": 0,
        "summary": reason
    }

async def judge_response(prompt: str, response: str, judge: str) -> dict | None:
    """judge a model response on 5 research dimensions"""

    if not response or len(response.strip()) < 10:
        return _default_score("No response provided")

    result = await chat(
        judge,
        JUDGE_PROMPT.format(prompt=prompt, response=response[:2000]),
        temperature=0.1,
        max_tokens=2048,
    )

    if result.error:
        print(f"Error judging response: {result.error}")
        return None

    content = re.sub(r"<think>.*?</think>","", result.text, flags=re.DOTALL).strip()
    json_match = re.search(r"\{.*\}", content, re.DOTALL)
    if not json_match:
        print(f"Judge returned no JSON: {content}")
        return None
    try:
        scores = json.loads(json_match.group())
    except json.JSONDecodeError:
        print(f"Error decoding JSON from judge: {content}")
        return None

    required = ["correctness", "reasoning", "completeness", "conciseness", "coherence"]
    if not all(k in scores for k in required):
        print(f"Judge returned incomplete scores: {scores}")
        return None

    avg = sum(scores[k] for k in required) / len(required)
    scores["overall"] = round(avg *10, 1)
    if prompt == 'creative':
       _default_score("Creative prompt - no correctness score applied")
       return scores 
    if float(scores["correctness"]) < CORRECTNESS_CUTOFF:
        scores["overall"] = min(scores["overall"], WRONG_ANSWER_CAP)
    return scores