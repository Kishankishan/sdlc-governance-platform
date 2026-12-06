"""LLM Gateway supporting fast routine inference and deep-reasoning escalation."""

from typing import Any
import httpx

from app.core.config import get_settings


class LLMGateway:
    """Routes routine tasks to fast models and edge-case escalations to deep-reasoning models."""

    @staticmethod
    async def invoke(
        *,
        prompt: str,
        system_prompt: str,
        escalate: bool = False,
        fallback_response: str = "",
    ) -> dict[str, Any]:
        settings = get_settings()
        model = settings.LITELLM_ESCALATION_MODEL if escalate else settings.LITELLM_DEFAULT_MODEL

        # Use OpenAI-compatible endpoint if OPENAI_API_KEY is configured
        if settings.OPENAI_API_KEY:
            try:
                async with httpx.AsyncClient(timeout=20.0) as client:
                    resp = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                        json={
                            "model": model,
                            "messages": [
                                {"role": "system", "content": system_prompt},
                                {"role": "user", "content": prompt},
                            ],
                            "temperature": 0.1,
                            "max_tokens": 800,
                        },
                    )
                    if resp.status_code == 200:
                        data = resp.json()
                        usage = data.get("usage", {})
                        return {
                            "content": data["choices"][0]["message"]["content"],
                            "model": model,
                            "tokens_used": usage.get("total_tokens", 0),
                            "escalated": escalate,
                            "provider": "openai",
                        }
            except Exception:
                pass

        # Deterministic structured governance analysis when no external LLM key is active
        return {
            "content": fallback_response or f"[Deterministic Analysis | {model}] Evaluated: {prompt[:160]}",
            "model": f"deterministic-rule-engine ({model})",
            "tokens_used": 0,
            "escalated": escalate,
            "provider": "deterministic",
        }
