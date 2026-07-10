"""Testes da CLI dirigindo a execução real via respx — sem câmera.

A senha entra por `--password` para evitar o prompt interativo nos testes;
o caminho de env var (`ISAPI_PASSWORD`) é exercido em `test_password_from_env`.
"""

from __future__ import annotations

from pathlib import Path

import httpx
import respx
from typer.testing import CliRunner

from isapi_cli.cli import app

runner = CliRunner()

BASE = "https://cam.local"
CREDS = ["--host", "cam.local", "--username", "admin", "--password", "secret", "--insecure"]


@respx.mock
def test_snapshot_writes_file(tmp_path: Path) -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/201/picture").mock(
        return_value=httpx.Response(
            200, headers={"Content-Type": "image/jpeg"}, content=b"\xff\xd8jpeg\xff\xd9"
        ),
    )
    out = tmp_path / "snap.jpg"
    result = runner.invoke(app, ["snapshot", *CREDS, "--channel", "2", "--output", str(out)])
    assert result.exit_code == 0, result.output
    assert out.read_bytes() == b"\xff\xd8jpeg\xff\xd9"
    assert "snapshot salvo" in result.stdout


@respx.mock
def test_snapshot_write_error_humanized(tmp_path: Path) -> None:
    # Falha de escrita (--output é um diretório) não pode virar traceback cru.
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(200, headers={"Content-Type": "image/jpeg"}, content=b"x"),
    )
    result = runner.invoke(app, ["snapshot", *CREDS, "--output", str(tmp_path)])
    assert result.exit_code == 1
    assert "erro: não consegui escrever" in result.output


@respx.mock
def test_snapshot_401_humanized() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(401),
    )
    result = runner.invoke(app, ["snapshot", *CREDS])
    assert result.exit_code == 1
    assert "autenticação falhou" in result.output


@respx.mock
def test_snapshot_connect_error_humanized() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        side_effect=httpx.ConnectError("boom"),
    )
    result = runner.invoke(app, ["snapshot", *CREDS])
    assert result.exit_code == 1
    assert "não consegui conectar em cam.local" in result.output


@respx.mock
def test_snapshot_timeout_humanized() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        side_effect=httpx.ConnectTimeout("slow"),
    )
    result = runner.invoke(app, ["snapshot", *CREDS, "--timeout", "0.5"])
    assert result.exit_code == 1
    assert "timeout falando com cam.local" in result.output


@respx.mock
def test_snapshot_generic_http_error_humanized() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(500),
    )
    result = runner.invoke(app, ["snapshot", *CREDS])
    assert result.exit_code == 1
    assert "câmera respondeu HTTP 500" in result.output


@respx.mock
def test_events_isapi_error_humanized() -> None:
    respx.get(f"{BASE}/ISAPI/Event/notification/alertStream").mock(
        return_value=httpx.Response(200, headers={"Content-Type": "multipart/mixed"}),
    )
    result = runner.invoke(app, ["events", *CREDS])
    assert result.exit_code == 1
    assert "boundary" in result.output


@respx.mock
def test_events_prints_each_event() -> None:
    body = (
        b"--b\r\nContent-Type: application/xml\r\n\r\n"
        b"<EventNotificationAlert><eventType>VMD</eventType></EventNotificationAlert>\r\n"
        b"--b--\r\n"
    )
    respx.get(f"{BASE}/ISAPI/Event/notification/alertStream").mock(
        return_value=httpx.Response(
            200, headers={"Content-Type": "multipart/mixed; boundary=b"}, content=body
        ),
    )
    result = runner.invoke(app, ["events", *CREDS])
    assert result.exit_code == 0, result.output
    assert "<eventType>VMD</eventType>" in result.stdout


@respx.mock
def test_ptz_goto_preset() -> None:
    route = respx.put(f"{BASE}/ISAPI/PTZCtrl/channels/1/presets/4/goto").mock(
        return_value=httpx.Response(200),
    )
    result = runner.invoke(app, ["ptz", *CREDS, "--preset", "4"])
    assert result.exit_code == 0, result.output
    assert route.called
    assert "preset 4" in result.stdout


@respx.mock
def test_zoom_continuous_move() -> None:
    route = respx.put(f"{BASE}/ISAPI/PTZCtrl/channels/1/continuous").mock(
        return_value=httpx.Response(200),
    )
    result = runner.invoke(app, ["zoom", *CREDS, "--zoom", "30"])
    assert result.exit_code == 0, result.output
    assert "<zoom>30</zoom>" in route.calls.last.request.content.decode()


@respx.mock
def test_password_from_env() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(200, headers={"Content-Type": "image/jpeg"}, content=b"jpeg"),
    )
    result = runner.invoke(
        app,
        ["snapshot", "--host", "cam.local", "--insecure", "--output", "/dev/null"],
        env={"ISAPI_PASSWORD": "fromenv"},
    )
    assert result.exit_code == 0, result.output


def test_no_args_shows_help() -> None:
    result = runner.invoke(app, [])
    assert result.exit_code != 0 or "Usage" in result.stdout
