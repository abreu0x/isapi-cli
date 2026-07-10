"""Transporte HTTP para o ISAPI (httpx síncrono + Digest auth).

Isola a rede da construção de paths (`endpoints.py`, puro) e da CLI (`cli.py`).
Câmeras Hikvision quase sempre usam certificado self-signed, então `verify` é
exposto para desligar a validação TLS conscientemente (flag `--insecure`).
Testável 100% sem câmera via respx.
"""

from __future__ import annotations

from collections.abc import Iterator
from types import TracebackType

import httpx

from isapi_cli import endpoints


class IsapiError(RuntimeError):
    """Falha de transporte/protocolo ao falar com a câmera."""


def _extract_boundary(content_type: str) -> str:
    for token in content_type.split(";"):
        token = token.strip()
        if token.startswith("boundary="):
            boundary = token[len("boundary=") :].strip('"')
            if boundary:
                return boundary
    raise IsapiError(f"Content-Type sem boundary utilizável: {content_type!r}")


def _iter_multipart(response: httpx.Response, boundary: str) -> Iterator[str]:
    """Emite cada parte XML de um multipart/mixed conforme os bytes chegam."""
    delimiter = b"--" + boundary.encode()
    buffer = b""
    for chunk in response.iter_bytes():
        buffer += chunk
        while True:
            start = buffer.find(delimiter)
            if start == -1:
                break
            nxt = buffer.find(delimiter, start + len(delimiter))
            if nxt == -1:
                buffer = buffer[start:]
                break
            segment = buffer[start + len(delimiter) : nxt].strip()
            buffer = buffer[nxt:]
            for sep in (b"\r\n\r\n", b"\n\n"):
                if sep in segment:
                    segment = segment.split(sep, 1)[1].strip()
                    break
            if segment and segment != b"--":
                yield segment.decode("utf-8", errors="replace")


class IsapiClient:
    """Cliente ISAPI síncrono com autenticação Digest."""

    def __init__(
        self,
        host: str,
        username: str,
        password: str,
        *,
        verify: bool = True,
        timeout: float = 10.0,
    ) -> None:
        self._client = httpx.Client(
            base_url=f"https://{host}",
            auth=httpx.DigestAuth(username, password),
            verify=verify,
            timeout=timeout,
        )

    def __enter__(self) -> IsapiClient:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        self.close()

    def close(self) -> None:
        self._client.close()

    def get_snapshot(self, channel: int) -> bytes:
        """Baixa o JPEG do snapshot do canal."""
        response = self._client.get(endpoints.snapshot_path(channel))
        response.raise_for_status()
        return response.content

    def goto_preset(self, channel: int, preset: int) -> None:
        """Move a câmera para um preset PTZ."""
        response = self._client.put(endpoints.ptz_preset_path(channel, preset))
        response.raise_for_status()

    def continuous_move(self, channel: int, *, pan: int = 0, tilt: int = 0, zoom: int = 0) -> None:
        """Movimento contínuo PTZ (pan/tilt/zoom em -100..100; 0 = parar)."""
        body = f"<PTZData><pan>{pan}</pan><tilt>{tilt}</tilt><zoom>{zoom}</zoom></PTZData>"
        response = self._client.put(
            endpoints.zoom_path(channel),
            content=body.encode(),
            headers={"Content-Type": "application/xml"},
        )
        response.raise_for_status()

    def iter_events(self) -> Iterator[str]:
        """Assina o alarm stream e emite cada evento XML cru, sem timeout de leitura."""
        with self._client.stream("GET", endpoints.events_path(), timeout=None) as response:
            response.raise_for_status()
            boundary = _extract_boundary(response.headers.get("content-type", ""))
            yield from _iter_multipart(response, boundary)
