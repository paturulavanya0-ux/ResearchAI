"""Configurable AI Provider service supporting Groq, OpenAI, and Anthropic."""

import json
import logging
import re
from dataclasses import dataclass
from typing import Any, Callable, Dict, Optional, Tuple

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret, mask_api_key
from app.db.models import ProviderConfig

logger = logging.getLogger("researchmate.ai")

DEFAULT_MODELS = {
    "groq": "llama-3.3-70b-versatile",
    "openai": "gpt-4o-mini",
    "anthropic": "claude-3-5-sonnet-latest",
}


class AIProviderError(Exception):
    """Raised when an AI provider call fails (auth, rate limit, network, etc.)."""

    def __init__(self, message: str, provider: str, retryable: bool = True) -> None:
        super().__init__(message)
        self.provider = provider
        self.retryable = retryable


@dataclass
class ResolvedProvider:
    provider: str
    model_name: str
    api_key: str
    source: str  # "user" | "environment" | "none"


def resolve_provider(
    db: Optional[Session],
    user_id: Optional[str],
    preferred_provider: Optional[str] = None,
) -> ResolvedProvider:
    """Resolve the active AI provider and API key from DB or server environment."""
    settings = get_settings()
    provider = (preferred_provider or settings.DEFAULT_AI_PROVIDER or "groq").lower()
    if provider not in DEFAULT_MODELS:
        provider = "groq"

    # 1. Check user's encrypted server-side ProviderConfig first
    if db is not None and user_id:
        cfg = (
            db.query(ProviderConfig)
            .filter(
                ProviderConfig.user_id == user_id,
                ProviderConfig.provider == provider,
                ProviderConfig.is_active.is_(True),
            )
            .first()
        )
        if cfg:
            decrypted = decrypt_secret(cfg.encrypted_api_key)
            if decrypted:
                return ResolvedProvider(
                    provider=provider,
                    model_name=cfg.model_name or DEFAULT_MODELS[provider],
                    api_key=decrypted,
                    source="user",
                )

        # If preferred provider wasn't configured by user, check if user has any active provider
        if preferred_provider is None:
            any_cfg = (
                db.query(ProviderConfig)
                .filter(ProviderConfig.user_id == user_id, ProviderConfig.is_active.is_(True))
                .first()
            )
            if any_cfg:
                decrypted = decrypt_secret(any_cfg.encrypted_api_key)
                if decrypted:
                    return ResolvedProvider(
                        provider=any_cfg.provider,
                        model_name=any_cfg.model_name or DEFAULT_MODELS[any_cfg.provider],
                        api_key=decrypted,
                        source="user",
                    )

    # 2. Check environment variables
    env_keys = {
        "groq": (settings.GROQ_API_KEY, settings.GROQ_MODEL),
        "openai": (settings.OPENAI_API_KEY, settings.OPENAI_MODEL),
        "anthropic": (settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL),
    }
    key, model = env_keys[provider]
    if key and key.strip() and not key.strip().startswith("your-"):
        return ResolvedProvider(
            provider=provider,
            model_name=model or DEFAULT_MODELS[provider],
            api_key=key.strip(),
            source="environment",
        )

    return ResolvedProvider(
        provider=provider,
        model_name=DEFAULT_MODELS[provider],
        api_key="",
        source="none",
    )


def get_all_provider_statuses(db: Session, user_id: str) -> list[Dict[str, Any]]:
    """Return safe, masked status for all supported providers (never leaks API keys)."""
    settings = get_settings()
    env_map = {
        "groq": (settings.GROQ_API_KEY, settings.GROQ_MODEL),
        "openai": (settings.OPENAI_API_KEY, settings.OPENAI_MODEL),
        "anthropic": (settings.ANTHROPIC_API_KEY, settings.ANTHROPIC_MODEL),
    }
    user_configs = {
        c.provider: c
        for c in db.query(ProviderConfig).filter(ProviderConfig.user_id == user_id).all()
    }

    statuses = []
    for prov in ("groq", "openai", "anthropic"):
        uc = user_configs.get(prov)
        env_key, env_model = env_map[prov]
        if uc and uc.encrypted_api_key:
            dec = decrypt_secret(uc.encrypted_api_key)
            statuses.append(
                {
                    "provider": prov,
                    "model_name": uc.model_name or DEFAULT_MODELS[prov],
                    "configured": bool(dec),
                    "source": "user",
                    "masked_key": mask_api_key(dec),
                    "is_active": uc.is_active,
                    "last_tested_at": uc.last_tested_at,
                    "last_test_status": uc.last_test_status,
                }
            )
        elif env_key and env_key.strip() and not env_key.strip().startswith("your-"):
            statuses.append(
                {
                    "provider": prov,
                    "model_name": env_model or DEFAULT_MODELS[prov],
                    "configured": True,
                    "source": "environment",
                    "masked_key": mask_api_key(env_key.strip()),
                    "is_active": True,
                    "last_tested_at": None,
                    "last_test_status": "env_configured",
                }
            )
        else:
            statuses.append(
                {
                    "provider": prov,
                    "model_name": DEFAULT_MODELS[prov],
                    "configured": False,
                    "source": "none",
                    "masked_key": "",
                    "is_active": False,
                    "last_tested_at": None,
                    "last_test_status": None,
                }
            )
    return statuses


def _extract_json_block(raw_text: str) -> Dict[str, Any]:
    """Extract JSON object from LLM text response."""
    text = raw_text.strip()
    fence_match = re.search(r"```(?:json)?\s*(\{.*\})\s*```", text, re.DOTALL)
    if fence_match:
        text = fence_match.group(1)
    else:
        first_brace = text.find("{")
        last_brace = text.rfind("}")
        if first_brace != -1 and last_brace > first_brace:
            text = text[first_brace : last_brace + 1]
    return json.loads(text)


def call_provider_text(
    provider: str,
    api_key: str,
    model_name: str,
    system_prompt: str,
    user_prompt: str,
    max_tokens: int = 2000,
    temperature: float = 0.2,
) -> str:
    """Invoke Groq, OpenAI, or Anthropic synchronously with clear error mapping."""
    if not api_key:
        raise AIProviderError(f"No API key configured for {provider}.", provider, retryable=False)

    try:
        if provider == "groq":
            from groq import APIConnectionError, AuthenticationError, Groq, RateLimitError

            client = Groq(api_key=api_key, timeout=45.0)
            try:
                resp = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return resp.choices[0].message.content or ""
            except AuthenticationError as exc:
                raise AIProviderError("Groq authentication failed. Verify your API key.", "groq", False) from exc
            except RateLimitError as exc:
                raise AIProviderError("Groq rate limit exceeded. Please wait and retry.", "groq", True) from exc
            except APIConnectionError as exc:
                raise AIProviderError("Unable to reach Groq API service.", "groq", True) from exc

        elif provider == "openai":
            from openai import APIConnectionError, AuthenticationError, OpenAI, RateLimitError

            client = OpenAI(api_key=api_key, timeout=45.0)
            try:
                resp = client.chat.completions.create(
                    model=model_name,
                    messages=[
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                    temperature=temperature,
                    max_tokens=max_tokens,
                )
                return resp.choices[0].message.content or ""
            except AuthenticationError as exc:
                raise AIProviderError("OpenAI authentication failed. Verify your API key.", "openai", False) from exc
            except RateLimitError as exc:
                raise AIProviderError("OpenAI rate limit exceeded. Please wait and retry.", "openai", True) from exc
            except APIConnectionError as exc:
                raise AIProviderError("Unable to reach OpenAI API service.", "openai", True) from exc

        elif provider == "anthropic":
            from anthropic import Anthropic, APIConnectionError, AuthenticationError, RateLimitError

            client = Anthropic(api_key=api_key, timeout=45.0)
            try:
                resp = client.messages.create(
                    model=model_name,
                    max_tokens=max_tokens,
                    temperature=temperature,
                    system=system_prompt,
                    messages=[{"role": "user", "content": user_prompt}],
                )
                parts = [block.text for block in resp.content if getattr(block, "type", "") == "text"]
                return "\n".join(parts)
            except AuthenticationError as exc:
                raise AIProviderError("Anthropic authentication failed. Verify your API key.", "anthropic", False) from exc
            except RateLimitError as exc:
                raise AIProviderError("Anthropic rate limit exceeded. Please wait and retry.", "anthropic", True) from exc
            except APIConnectionError as exc:
                raise AIProviderError("Unable to reach Anthropic API service.", "anthropic", True) from exc

        else:
            raise AIProviderError(f"Unsupported provider: {provider}", provider, False)

    except AIProviderError:
        raise
    except Exception as exc:
        logger.warning("Unexpected AI provider error for %s: %s", provider, type(exc).__name__)
        raise AIProviderError(f"{provider.title()} request failed: {exc}", provider, True) from exc


def test_provider_connection(
    provider: str,
    api_key: str,
    model_name: Optional[str] = None,
) -> Tuple[bool, str, str]:
    """Test connectivity and authentication with an AI provider."""
    model = model_name or DEFAULT_MODELS.get(provider, "")
    if not api_key:
        return False, f"No API key provided or configured for {provider}.", model
    try:
        reply = call_provider_text(
            provider=provider,
            api_key=api_key,
            model_name=model,
            system_prompt="Respond with exactly the single word OK.",
            user_prompt="Health check.",
            max_tokens=16,
            temperature=0.0,
        )
        return True, f"Connection successful ({provider} responded: {reply.strip()[:40]}).", model
    except AIProviderError as exc:
        return False, str(exc), model


def generate_structured_output(
    db: Optional[Session],
    user_id: Optional[str],
    preferred_provider: Optional[str],
    system_prompt: str,
    user_prompt: str,
    demo_factory: Callable[[], Dict[str, Any]],
    max_tokens: int = 2200,
) -> Tuple[Dict[str, Any], bool, str]:
    """
    Generate structured JSON from the configured AI provider, or use clearly labelled
    Demonstration Mode when no API key is configured.
    Returns (data_dict, is_demo_mode, provider_label).
    """
    resolved = resolve_provider(db, user_id, preferred_provider)
    if resolved.source == "none" or not resolved.api_key:
        return demo_factory(), True, f"demo ({resolved.provider} key not configured)"

    strict_sys = (
        f"{system_prompt}\n"
        "CRITICAL: Return ONLY a valid JSON object matching the requested schema. "
        "Do not wrap with explanatory prose."
    )
    raw = call_provider_text(
        provider=resolved.provider,
        api_key=resolved.api_key,
        model_name=resolved.model_name,
        system_prompt=strict_sys,
        user_prompt=user_prompt,
        max_tokens=max_tokens,
    )
    try:
        parsed = _extract_json_block(raw)
        return parsed, False, f"{resolved.provider}:{resolved.model_name}"
    except Exception:
        # Single repair attempt
        repair_raw = call_provider_text(
            provider=resolved.provider,
            api_key=resolved.api_key,
            model_name=resolved.model_name,
            system_prompt="Convert the following content into a single valid JSON object only.",
            user_prompt=raw[:3500],
            max_tokens=max_tokens,
            temperature=0.0,
        )
        parsed = _extract_json_block(repair_raw)
        return parsed, False, f"{resolved.provider}:{resolved.model_name}"
