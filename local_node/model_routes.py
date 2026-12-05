"""Local Node AI model settings routes (local app only).

Mounted by ``boot`` on the Local Node app only — a hosted
app never gets these paths. Every route still re-checks the
local gate (a hand-mounted router on a hosted app answers
404) and needs a signed-in account. The saved key is never
sent back; the UI only learns whether one is saved.
"""

from __future__ import annotations

from typing import Annotated, Literal
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel

from extensions.auth.server.dependencies import require_auth
from projects.uwuchat.local_node.config import LocalNodeConfig
from projects.uwuchat.local_node.llm_backend import (
    apply_model_settings,
    env_managed,
)
from projects.uwuchat.local_node.model_probe import (
    ProbeError,
    list_ollama_models,
)
from projects.uwuchat.local_node.model_settings import (
    DEFAULT_OLLAMA_BASE_URL,
    PROVIDER_OLLAMA,
    PROVIDER_OPENROUTER,
    ModelSettings,
    load_settings,
    public_view,
    save_settings,
)

router = APIRouter()


class ModelChoiceIn(BaseModel):
    """One AI model choice sent from the settings screen."""

    provider: Literal["ollama", "openrouter", "none"]
    model: str = ""
    base_url: str = ""
    api_key: str | None = None


class ProbeIn(BaseModel):
    """One Ollama address to check from the settings screen."""

    base_url: str = ""


def _require_local_node(request: Request) -> LocalNodeConfig:
    """Return the node config, or 404 when not the local app."""
    from airunner_engine.conf.env_flags import is_offline_mode

    config = getattr(request.app.state, "local_node_config", None)
    if config is None or not is_offline_mode():
        raise HTTPException(status_code=404, detail="Not found")
    return config


NodeConfigDep = Annotated[
    LocalNodeConfig, Depends(_require_local_node)
]


def _fail(code: str, message: str) -> HTTPException:
    """Build one typed plain-words failure."""
    return HTTPException(
        status_code=400, detail={"code": code, "message": message}
    )


def _bad_address() -> HTTPException:
    """Return the shared unreadable-address failure."""
    return _fail(
        "bad_address",
        "That address does not look right. Check it and try again.",
    )


def _check_address(base_url: str, api_key: str) -> str:
    """Return the trimmed address when the local gate allows it."""
    from airunner_engine.downloads.endpoint_gate import (
        llm_endpoint_allowed,
    )

    value = base_url.strip()
    if urlparse(value).scheme not in ("http", "https"):
        raise _bad_address()
    if not llm_endpoint_allowed(value, api_key):
        raise _fail(
            "address_needs_key",
            "That address is on the internet, so it needs your "
            "key. Add your key, or use an address on this "
            "computer or your home network.",
        )
    return value


def _merge(body: ModelChoiceIn, saved: ModelSettings) -> ModelSettings:
    """Merge one incoming choice over the saved one.

    A missing or blank key keeps the saved key, so switching
    choice never wipes it. Only a typed key replaces it.
    """
    typed = (body.api_key or "").strip()
    key = typed or saved.api_key
    return ModelSettings(
        provider=body.provider,
        model=body.model.strip(),
        base_url=body.base_url.strip(),
        api_key=key.strip(),
    )


def _ollama_models_or_fail(base_url: str) -> list[str]:
    """Return models at *base_url*, or fail in plain words."""
    try:
        models = list_ollama_models(base_url)
    except ProbeError:
        raise _fail(
            "ollama_unreachable",
            "Could not reach Ollama at that address. "
            "Make sure Ollama is open, then try again.",
        ) from None
    if not models:
        raise _fail(
            "ollama_no_models",
            "Ollama is there, but it has no models yet. "
            "Add one in Ollama first, then try again.",
        )
    return models


def _verify_ollama(settings: ModelSettings) -> ModelSettings:
    """Check Ollama answers before the choice is saved."""
    from airunner_engine.downloads.endpoint_gate import (
        is_keyless_llm_endpoint,
    )
    if not is_keyless_llm_endpoint(settings.base_url):
        return settings
    models = _ollama_models_or_fail(settings.base_url)
    if settings.model and settings.model not in models:
        raise _fail(
            "ollama_model_missing",
            "Ollama does not have that model yet. "
            "Pick one it has, then try again.",
        )
    if settings.model:
        return settings
    return ModelSettings(
        provider=settings.provider, model=models[0],
        base_url=settings.base_url, api_key=settings.api_key,
    )


def _validate(settings: ModelSettings) -> ModelSettings:
    """Check one merged choice against the local gate rules."""
    if settings.provider == PROVIDER_OLLAMA:
        base = settings.base_url or DEFAULT_OLLAMA_BASE_URL
        checked = _check_address(base, settings.api_key)
        ready = ModelSettings(
            provider=settings.provider,
            model=settings.model,
            base_url=checked,
            api_key=settings.api_key,
        )
        return _verify_ollama(ready)
    if settings.provider == PROVIDER_OPENROUTER:
        _validate_openrouter(settings)
    return settings


def _validate_openrouter(settings: ModelSettings) -> None:
    """Check the online choice has a key and a safe address."""
    if not settings.api_key:
        raise _fail(
            "key_missing",
            "Add your OpenRouter key to use the online choice.",
        )
    if settings.base_url:
        _check_address(settings.base_url, settings.api_key)


@router.get("")
async def get_model_choice(
    config: NodeConfigDep,
    account_id: int = Depends(require_auth),
) -> dict[str, object]:
    """Return the saved choice, without the saved key."""
    saved = load_settings(config.data_dir)
    return public_view(saved, env_managed=env_managed())


@router.put("")
async def put_model_choice(
    body: ModelChoiceIn,
    request: Request,
    config: NodeConfigDep,
    account_id: int = Depends(require_auth),
) -> dict[str, object]:
    """Save one AI model choice and start using it now."""
    saved = load_settings(config.data_dir)
    choice = _validate(_merge(body, saved))
    save_settings(config.data_dir, choice)
    if not env_managed():
        apply_model_settings(request.app, choice)
    return public_view(choice, env_managed=env_managed())


def _local_probe_base(body: ProbeIn) -> str:
    """Return the probe address when it stays local/LAN."""
    from airunner_engine.downloads.endpoint_gate import (
        is_keyless_llm_endpoint,
    )

    base = body.base_url.strip() or DEFAULT_OLLAMA_BASE_URL
    if urlparse(base).scheme not in ("http", "https"):
        raise _bad_address()
    if not is_keyless_llm_endpoint(base):
        raise _fail(
            "address_not_local",
            "Use an address on this computer or your home "
            "network for the on-this-computer choice.",
        )
    return base


@router.post("/probe-ollama")
async def probe_ollama(
    body: ProbeIn,
    config: NodeConfigDep,
    account_id: int = Depends(require_auth),
) -> dict[str, object]:
    """Check one local Ollama address and list its models."""
    base = _local_probe_base(body)
    try:
        models = list_ollama_models(base)
    except ProbeError as exc:
        return {"ok": False, "code": exc.code, "models": []}
    return {"ok": True, "code": "", "models": models}


__all__ = ["router"]
