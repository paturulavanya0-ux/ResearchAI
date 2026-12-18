"""Server-side AI provider configuration and connection test endpoints."""

from datetime import datetime, timezone
from typing import List

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.rate_limit import enforce_rate_limit
from app.core.security import encrypt_secret
from app.db.database import get_db
from app.db.models import ProviderConfig, User
from app.schemas.schemas import (
    ProviderConfigureRequest,
    ProviderStatusItem,
    ProviderTestRequest,
    ProviderTestResponse,
)
from app.services.ai_provider import (
    DEFAULT_MODELS,
    get_all_provider_statuses,
    resolve_provider,
    test_provider_connection,
)

router = APIRouter(prefix="/api/providers", tags=["AI Providers"])


@router.get("", response_model=List[ProviderStatusItem])
def list_providers(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List configured AI providers with masked keys (never returns plaintext keys)."""
    return get_all_provider_statuses(db, current_user.id)


@router.post("/configure", response_model=List[ProviderStatusItem])
def configure_provider(
    payload: ProviderConfigureRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Encrypt and store a provider API key on the server for the current user."""
    enforce_rate_limit(request, bucket="provider_cfg", limit=20)
    clean_key = payload.api_key.strip()
    if not clean_key:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="API key cannot be empty.")

    cfg = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.user_id == current_user.id, ProviderConfig.provider == payload.provider)
        .first()
    )
    model_name = (payload.model_name or DEFAULT_MODELS[payload.provider]).strip()
    encrypted = encrypt_secret(clean_key)

    if cfg:
        cfg.encrypted_api_key = encrypted
        cfg.model_name = model_name
        cfg.is_active = payload.is_active
    else:
        cfg = ProviderConfig(
            user_id=current_user.id,
            provider=payload.provider,
            model_name=model_name,
            encrypted_api_key=encrypted,
            is_active=payload.is_active,
        )
        db.add(cfg)

    db.commit()
    return get_all_provider_statuses(db, current_user.id)


@router.post("/test", response_model=ProviderTestResponse)
def test_provider(
    payload: ProviderTestRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Verify API connectivity with Groq, OpenAI, or Anthropic."""
    enforce_rate_limit(request, bucket="provider_test", limit=15)

    api_key = (payload.api_key or "").strip()
    model_name = payload.model_name
    if not api_key:
        resolved = resolve_provider(db, current_user.id, payload.provider)
        api_key = resolved.api_key
        model_name = model_name or resolved.model_name

    ok, msg, model_used = test_provider_connection(payload.provider, api_key, model_name)

    cfg = (
        db.query(ProviderConfig)
        .filter(ProviderConfig.user_id == current_user.id, ProviderConfig.provider == payload.provider)
        .first()
    )
    if cfg:
        cfg.last_tested_at = datetime.now(timezone.utc)
        cfg.last_test_status = "connected" if ok else "failed"
        db.commit()

    return ProviderTestResponse(
        provider=payload.provider,
        success=ok,
        message=msg,
        model_used=model_used,
    )


@router.delete("/{provider}")
def remove_provider_key(
    provider: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Remove a user's stored API key for a given provider."""
    db.query(ProviderConfig).filter(
        ProviderConfig.user_id == current_user.id,
        ProviderConfig.provider == provider.lower(),
    ).delete()
    db.commit()
    return {"message": f"Removed stored configuration for {provider}."}
