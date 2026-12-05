"""Unit tests for send_mattermost_message."""

from __future__ import annotations

import os
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

from projects.uwuchat.server.tools import mattermost_tools as m

AGENT = SimpleNamespace(user=SimpleNamespace(is_superuser=True))
NON_ADMIN_AGENT = SimpleNamespace(user=SimpleNamespace(is_superuser=False))

_CONFIG = {
    "url": "https://mattermost.example.com",
    "token": "tok",
    "team": "team1",
    "default_channel": "town-square",
}


def test_non_superuser_is_declined() -> None:
    result = m.send_mattermost_message(
        message="hi", agent=NON_ADMIN_AGENT,
    )
    assert "admin-only" in result


def test_no_agent_is_declined() -> None:
    result = m.send_mattermost_message(message="hi", agent=None)
    assert "admin-only" in result


def test_blank_message_is_rejected() -> None:
    result = m.send_mattermost_message(message="   ", agent=AGENT)
    assert "need actual message text" in result


def test_missing_config_reports_not_configured() -> None:
    with patch.object(m, "_mattermost_config", return_value=None):
        result = m.send_mattermost_message(message="hi", agent=AGENT)
    assert "isn't configured" in result


def test_no_channel_and_no_default_is_rejected() -> None:
    config = dict(_CONFIG, default_channel="")
    with patch.object(m, "_mattermost_config", return_value=config):
        result = m.send_mattermost_message(message="hi", agent=AGENT)
    assert "No channel given" in result


def test_successful_post_uses_default_channel() -> None:
    driver = MagicMock()
    driver.channels.get_channel_by_name_and_team_name.return_value = {
        "id": "chan-1",
    }
    with patch.object(
        m, "_mattermost_config", return_value=_CONFIG,
    ), patch.object(m, "_build_driver", return_value=driver):
        result = m.send_mattermost_message(message="hello", agent=AGENT)
    driver.posts.create_post.assert_called_once_with(
        options={"channel_id": "chan-1", "message": "hello"},
    )
    assert "town-square" in result


def test_explicit_channel_overrides_default() -> None:
    driver = MagicMock()
    driver.channels.get_channel_by_name_and_team_name.return_value = {
        "id": "chan-2",
    }
    with patch.object(
        m, "_mattermost_config", return_value=_CONFIG,
    ), patch.object(m, "_build_driver", return_value=driver):
        result = m.send_mattermost_message(
            message="hello", channel="off-topic", agent=AGENT,
        )
    driver.channels.get_channel_by_name_and_team_name.assert_called_once_with(
        "team1", "off-topic",
    )
    assert "off-topic" in result


def test_driver_failure_is_reported_without_raising() -> None:
    with patch.object(
        m, "_mattermost_config", return_value=_CONFIG,
    ), patch.object(
        m, "_build_driver", side_effect=RuntimeError("boom"),
    ):
        result = m.send_mattermost_message(message="hello", agent=AGENT)
    assert "Couldn't post" in result


def test_role_suffix_normalizes_names() -> None:
    assert m._role_suffix("Room Host!") == "ROOM_HOST"
    assert m._role_suffix("herald") == "HERALD"


def test_role_token_env_names_role_var() -> None:
    assert m._role_token_env("herald") == "MATTERMOST_BOT_TOKEN_HERALD"


_ROLE_ENV = {
    "MATTERMOST_URL": "https://mattermost.example.com",
    "MATTERMOST_BOT_TOKEN": "default-tok",
    "MATTERMOST_BOT_TOKEN_HERALD": "herald-tok",
    "MATTERMOST_TEAM_NAME": "team1",
    "MATTERMOST_DEFAULT_CHANNEL": "town-square",
}


def test_config_with_role_selects_role_token() -> None:
    with patch.dict(os.environ, _ROLE_ENV), patch(
        "airunner_engine.conf.settings", {},
    ):
        config = m._mattermost_config("herald")
    assert config is not None
    assert config["token"] == "herald-tok"


def test_config_without_role_uses_default_token() -> None:
    with patch.dict(os.environ, _ROLE_ENV), patch(
        "airunner_engine.conf.settings", {},
    ):
        config = m._mattermost_config()
    assert config is not None
    assert config["token"] == "default-tok"


def test_config_with_unknown_role_returns_none() -> None:
    with patch.dict(os.environ, _ROLE_ENV), patch(
        "airunner_engine.conf.settings", {},
    ):
        os.environ.pop("MATTERMOST_BOT_TOKEN_HERALD", None)
        assert m._mattermost_config("herald") is None


def test_unknown_role_reports_expected_env_var() -> None:
    with patch.dict(os.environ, _ROLE_ENV), patch(
        "airunner_engine.conf.settings", {},
    ):
        os.environ.pop("MATTERMOST_BOT_TOKEN_HERALD", None)
        result = m.send_mattermost_message(
            message="hello", role="herald", agent=AGENT,
        )
    assert "MATTERMOST_BOT_TOKEN_HERALD" in result


def test_role_post_props_empty_without_overrides() -> None:
    with patch.dict(os.environ, {}), patch(
        "airunner_engine.conf.settings", {},
    ):
        os.environ.pop("MATTERMOST_ROLE_HERALD_DISPLAY_NAME", None)
        os.environ.pop("MATTERMOST_ROLE_HERALD_ICON_URL", None)
        assert m._role_post_props("herald") == {}


def test_role_post_props_display_only() -> None:
    env = {"MATTERMOST_ROLE_HERALD_DISPLAY_NAME": "Herald"}
    with patch.dict(os.environ, env), patch(
        "airunner_engine.conf.settings", {},
    ):
        assert m._role_post_props("herald") == {
            "from_webhook": "true",
            "override_username": "Herald",
        }


def test_role_post_uses_role_token_and_props() -> None:
    role_config = dict(_CONFIG, token="herald-tok")
    driver = MagicMock()
    driver.channels.get_channel_by_name_and_team_name.return_value = {
        "id": "chan-1",
    }
    env = {
        "MATTERMOST_ROLE_HERALD_DISPLAY_NAME": "Herald",
        "MATTERMOST_ROLE_HERALD_ICON_URL": "https://e.com/h.png",
    }
    with patch.object(
        m, "_mattermost_config", return_value=role_config,
    ) as get_config, patch.object(
        m, "_build_driver", return_value=driver,
    ) as build, patch.dict(os.environ, env), patch(
        "airunner_engine.conf.settings", {},
    ):
        result = m.send_mattermost_message(
            message="hello", role="herald", agent=AGENT,
        )
    get_config.assert_called_once_with("herald")
    build.assert_called_once_with(role_config)
    driver.posts.create_post.assert_called_once_with(
        options={
            "channel_id": "chan-1",
            "message": "hello",
            "props": {
                "from_webhook": "true",
                "override_username": "Herald",
                "override_icon_url": "https://e.com/h.png",
            },
        },
    )
    assert "as herald" in result


def test_role_post_without_overrides_omits_props() -> None:
    role_config = dict(_CONFIG, token="herald-tok")
    driver = MagicMock()
    driver.channels.get_channel_by_name_and_team_name.return_value = {
        "id": "chan-1",
    }
    with patch.object(
        m, "_mattermost_config", return_value=role_config,
    ), patch.object(
        m, "_build_driver", return_value=driver,
    ), patch.dict(os.environ, {}), patch(
        "airunner_engine.conf.settings", {},
    ):
        os.environ.pop("MATTERMOST_ROLE_HERALD_DISPLAY_NAME", None)
        os.environ.pop("MATTERMOST_ROLE_HERALD_ICON_URL", None)
        result = m.send_mattermost_message(
            message="hello", role="herald", agent=AGENT,
        )
    driver.posts.create_post.assert_called_once_with(
        options={"channel_id": "chan-1", "message": "hello"},
    )
    assert "as herald" in result
