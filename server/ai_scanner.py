"""AI chart scanner — reads a chart screenshot and returns a bias.

Uses a vision model (Anthropic Claude or any OpenAI-compatible vision
endpoint) if AI_API_KEY is set. Without a key it returns a clear
"not configured" response so the app still works.

The prompt is deliberately cautious: it asks for a direction with entry,
SL and TP, always insists on a stop-loss, and labels output as educational.
"""
import json
import httpx
from config import settings

_PROMPT = (
    "You are a trading chart analyst. Look at this price chart screenshot "
    "and give a short, cautious read. Respond ONLY as compact JSON with keys: "
    "side ('BUY'|'SELL'|'WAIT'), confidence (0-100 integer), entry, sl, tp "
    "(numbers or null), note (one sentence). Always include a stop-loss if you "
    "suggest a trade. This is educational, not financial advice."
)


async def scan_chart(image_b64: str) -> dict:
    if not settings.AI_API_KEY:
        return {
            "side": "WAIT",
            "confidence": 0,
            "entry": None, "sl": None, "tp": None,
            "note": "AI scanner not configured yet (set AI_API_KEY on the server).",
        }

    # Anthropic Messages API with vision.
    url = "https://api.anthropic.com/v1/messages"
    headers = {
        "x-api-key": settings.AI_API_KEY,
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }
    body = {
        "model": "claude-sonnet-5-5",
        "max_tokens": 400,
        "messages": [{
            "role": "user",
            "content": [
                {"type": "image", "source": {
                    "type": "base64", "media_type": "image/jpeg",
                    "data": image_b64}},
                {"type": "text", "text": _PROMPT},
            ],
        }],
    }
    async with httpx.AsyncClient(timeout=60) as client:
        r = await client.post(url, headers=headers, json=body)
        r.raise_for_status()
        data = r.json()
    text = data["content"][0]["text"].strip()
    # Pull the JSON object out of the reply.
    start, end = text.find("{"), text.rfind("}")
    if start >= 0 and end > start:
        try:
            return json.loads(text[start:end + 1])
        except json.JSONDecodeError:
            pass
    return {"side": "WAIT", "confidence": 0, "entry": None, "sl": None,
            "tp": None, "note": text[:160]}
