"""Testes do transporte HTTP (`IsapiClient`) com respx — sem câmera real.

Cobrem: happy path por verbo, challenge Digest 401→200, erro HTTP propagado,
streaming multipart incremental do alarm stream e extração de boundary.
"""

from __future__ import annotations

import httpx
import pytest
import respx

from isapi_cli.client import IsapiClient, IsapiError, _extract_boundary, _iter_multipart

_JPEG = {"Content-Type": "image/jpeg"}

HOST = "cam.local"
BASE = f"https://{HOST}"

# Challenge Digest mínimo porém válido para o httpx.DigestAuth reautenticar.
_DIGEST_CHALLENGE = 'Digest realm="testrealm", qop="auth", nonce="abc123", opaque="xyz"'


def _client() -> IsapiClient:
    return IsapiClient(HOST, "admin", "secret", verify=False)


@respx.mock
def test_get_snapshot_happy_path() -> None:
    route = respx.get(f"{BASE}/ISAPI/Streaming/channels/201/picture").mock(
        return_value=httpx.Response(200, headers=_JPEG, content=b"\xff\xd8jpeg\xff\xd9"),
    )
    with _client() as client:
        assert client.get_snapshot(2) == b"\xff\xd8jpeg\xff\xd9"
    assert route.called


@respx.mock
def test_digest_challenge_401_then_200() -> None:
    route = respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        side_effect=[
            httpx.Response(401, headers={"WWW-Authenticate": _DIGEST_CHALLENGE}),
            httpx.Response(200, headers=_JPEG, content=b"jpeg"),
        ],
    )
    with _client() as client:
        assert client.get_snapshot(1) == b"jpeg"
    # Duas idas: challenge + request assinado.
    assert route.call_count == 2
    assert "Authorization" in route.calls.last.request.headers


@respx.mock
def test_http_error_is_raised() -> None:
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(404),
    )
    with _client() as client, pytest.raises(httpx.HTTPStatusError):
        client.get_snapshot(1)


@respx.mock
def test_get_snapshot_rejects_non_image() -> None:
    # 200 + XML de erro não pode virar um .jpg corrompido silencioso.
    respx.get(f"{BASE}/ISAPI/Streaming/channels/101/picture").mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": "application/xml"},
            content=b"<ResponseStatus><statusCode>4</statusCode></ResponseStatus>",
        ),
    )
    with _client() as client, pytest.raises(IsapiError, match="esperava imagem"):
        client.get_snapshot(1)


@respx.mock
def test_goto_preset_puts() -> None:
    route = respx.put(f"{BASE}/ISAPI/PTZCtrl/channels/1/presets/4/goto").mock(
        return_value=httpx.Response(200),
    )
    with _client() as client:
        client.goto_preset(1, 4)
    assert route.called


@respx.mock
def test_continuous_move_sends_ptz_body() -> None:
    route = respx.put(f"{BASE}/ISAPI/PTZCtrl/channels/1/continuous").mock(
        return_value=httpx.Response(200),
    )
    with _client() as client:
        client.continuous_move(1, pan=10, tilt=-5, zoom=30)
    body = route.calls.last.request.content.decode()
    assert "<pan>10</pan>" in body
    assert "<tilt>-5</tilt>" in body
    assert "<zoom>30</zoom>" in body


@respx.mock
def test_iter_events_parses_multipart_stream() -> None:
    boundary = "myboundary"
    body = (
        b"--myboundary\r\n"
        b"Content-Type: application/xml; length=74\r\n\r\n"
        b"<EventNotificationAlert><eventType>VMD</eventType></EventNotificationAlert>\r\n"
        b"--myboundary\r\n"
        b"Content-Type: application/xml\r\n\r\n"
        b"<EventNotificationAlert><eventType>linedetection</eventType></EventNotificationAlert>\r\n"
        b"--myboundary--\r\n"
    )
    respx.get(f"{BASE}/ISAPI/Event/notification/alertStream").mock(
        return_value=httpx.Response(
            200,
            headers={"Content-Type": f"multipart/mixed; boundary={boundary}"},
            content=body,
        ),
    )
    with _client() as client:
        events = list(client.iter_events())
    assert len(events) == 2
    assert "<eventType>VMD</eventType>" in events[0]
    assert "<eventType>linedetection</eventType>" in events[1]


@respx.mock
def test_iter_events_without_boundary_raises() -> None:
    respx.get(f"{BASE}/ISAPI/Event/notification/alertStream").mock(
        return_value=httpx.Response(200, headers={"Content-Type": "multipart/mixed"}),
    )
    with _client() as client, pytest.raises(IsapiError, match="boundary"):
        list(client.iter_events())


def test_extract_boundary_ok() -> None:
    assert _extract_boundary('multipart/mixed; boundary="foo"') == "foo"
    assert _extract_boundary("multipart/mixed; boundary=bar") == "bar"


def test_extract_boundary_param_name_is_case_insensitive() -> None:
    # RFC 2045: nome do parâmetro case-insensitive; valor com '=' preservado.
    assert _extract_boundary("multipart/mixed; Boundary=abc") == "abc"
    assert _extract_boundary("multipart/mixed; BOUNDARY=ab=cd") == "ab=cd"


def test_extract_boundary_missing_raises() -> None:
    with pytest.raises(IsapiError, match="boundary"):
        _extract_boundary("multipart/mixed")


def test_iter_multipart_aborts_oversized_open_part() -> None:
    # Parte aberta que nunca fecha e passa do teto → aborta (não bufferiza sem fim).
    resp = httpx.Response(200, content=b"--b\r\n\r\n" + b"A" * 500)
    with pytest.raises(IsapiError, match="excede"):
        list(_iter_multipart(resp, "b", max_part_bytes=64))


def test_iter_events_keeps_finite_connect_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    # events desabilita só o read-timeout; connect continua finito p/ não pendurar.
    client = IsapiClient(HOST, "admin", "secret", verify=False, timeout=5.0)
    captured: dict[str, httpx.Timeout] = {}

    class _FakeStream:
        def __enter__(self) -> httpx.Response:
            return httpx.Response(
                200,
                headers={"Content-Type": "multipart/mixed; boundary=b"},
                content=b"--b--\r\n",
                request=httpx.Request("GET", f"{BASE}/ISAPI/Event/notification/alertStream"),
            )

        def __exit__(self, *exc: object) -> None:
            return None

    def _fake_stream(method: str, path: str, *, timeout: httpx.Timeout) -> _FakeStream:
        captured["timeout"] = timeout
        return _FakeStream()

    monkeypatch.setattr(client._client, "stream", _fake_stream)
    assert list(client.iter_events()) == []
    assert captured["timeout"].connect == 5.0
    assert captured["timeout"].read is None
    client.close()
