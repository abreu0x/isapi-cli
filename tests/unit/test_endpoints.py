"""Testes dos paths ISAPI puros."""

from __future__ import annotations

import pytest

from isapi_cli import endpoints


def test_snapshot_path() -> None:
    assert endpoints.snapshot_path(1) == "/ISAPI/Streaming/channels/101/picture"
    assert endpoints.snapshot_path(2) == "/ISAPI/Streaming/channels/201/picture"


def test_events_path() -> None:
    assert endpoints.events_path() == "/ISAPI/Event/notification/alertStream"


def test_ptz_preset_path() -> None:
    assert endpoints.ptz_preset_path(1, 3) == "/ISAPI/PTZCtrl/channels/1/presets/3/goto"


def test_zoom_path() -> None:
    assert endpoints.zoom_path(1) == "/ISAPI/PTZCtrl/channels/1/continuous"


@pytest.mark.parametrize("channel", [0, -1])
def test_invalid_channel_rejected(channel: int) -> None:
    with pytest.raises(ValueError, match="channel"):
        endpoints.snapshot_path(channel)


def test_invalid_preset_rejected() -> None:
    with pytest.raises(ValueError, match="preset"):
        endpoints.ptz_preset_path(1, 0)
