"""UwUChat conf overlay ships catalog/pricing fetches off.

The engine egress-gate tests cover framework defaults and
env-only on/off behavior. The product overlay values live in
``projects/uwuchat/server/conf/settings.py``, so the assertions
that name this product live here with them.
"""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from airunner_engine.conf import settings
from airunner_engine.conf.env_flags import flag_enabled

_FLAG_ENVS = (
    "AIRUNNER_CATALOG_SYNC_ENABLED",
    "AIRUNNER_PRICING_FETCH_ENABLED",
    "AIRUNNER_SKIP_CATALOG_SYNC",
    "AIRUNNER_PROJECT",
)


@pytest.fixture()
def clean_flags(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[pytest.MonkeyPatch]:
    """Clear flag env vars and the cached settings store."""
    for name in _FLAG_ENVS:
        monkeypatch.delenv(name, raising=False)
    settings.invalidate()
    yield monkeypatch
    settings.invalidate()


def test_uwuchat_overlay_turns_fetches_off(
    clean_flags: pytest.MonkeyPatch,
) -> None:
    """UwUChat's conf overlay ships both fetches off."""
    clean_flags.setenv("AIRUNNER_PROJECT", "uwuchat")
    settings.invalidate()
    assert not flag_enabled("AIRUNNER_CATALOG_SYNC_ENABLED", True)
    assert not flag_enabled("AIRUNNER_PRICING_FETCH_ENABLED", True)


def test_explicit_env_reenables_over_overlay(
    clean_flags: pytest.MonkeyPatch,
) -> None:
    """A hosted deployment can explicitly turn both back on."""
    clean_flags.setenv("AIRUNNER_PROJECT", "uwuchat")
    clean_flags.setenv("AIRUNNER_CATALOG_SYNC_ENABLED", "1")
    clean_flags.setenv("AIRUNNER_PRICING_FETCH_ENABLED", "1")
    settings.invalidate()
    assert flag_enabled("AIRUNNER_CATALOG_SYNC_ENABLED", True)
    assert flag_enabled("AIRUNNER_PRICING_FETCH_ENABLED", True)
