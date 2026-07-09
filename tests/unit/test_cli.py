"""Testes da superfície da CLI com typer.testing (sem câmera)."""

from __future__ import annotations

from typer.testing import CliRunner

from isapi_cli.cli import app

runner = CliRunner()


def test_snapshot_command() -> None:
    result = runner.invoke(app, ["snapshot", "--host", "10.0.0.5", "--channel", "2"])
    assert result.exit_code == 0
    assert "GET https://10.0.0.5/ISAPI/Streaming/channels/201/picture" in result.stdout


def test_events_command() -> None:
    result = runner.invoke(app, ["events", "--host", "cam.local"])
    assert result.exit_code == 0
    assert "GET https://cam.local/ISAPI/Event/notification/alertStream" in result.stdout


def test_ptz_command() -> None:
    result = runner.invoke(app, ["ptz", "--host", "cam.local", "--preset", "4"])
    assert result.exit_code == 0
    assert "PUT https://cam.local/ISAPI/PTZCtrl/channels/1/presets/4/goto" in result.stdout


def test_zoom_command() -> None:
    result = runner.invoke(app, ["zoom", "--host", "cam.local"])
    assert result.exit_code == 0
    assert "PUT https://cam.local/ISAPI/PTZCtrl/channels/1/continuous" in result.stdout


def test_no_args_shows_help() -> None:
    result = runner.invoke(app, [])
    assert result.exit_code != 0 or "Usage" in result.stdout
