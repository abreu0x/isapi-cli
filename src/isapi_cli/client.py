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


# Teto de uma única parte ainda não fechada do alarm stream. Eventos ISAPI são
# pequenos; uma parte que cresce além disso sem boundary de fecho indica corpo
# malformado ou câmera hostil tentando exaurir memória — abortamos.
MAX_PART_BYTES = 1 << 20  # 1 MiB


def _extract_boundary(content_type: str) -> str:
    """Extrai o boundary de `multipart/mixed; boundary=...`.

    Nome do parâmetro é case-insensitive (RFC 2045); o valor não, e um `=` no
    valor (boundary base64) é preservado.
    """
    for token in content_type.split(";"):
        name, sep, value = token.strip().partition("=")
        if sep and name.lower() == "boundary":
            boundary = value.strip().strip('"')
            if boundary:
                return boundary
    raise IsapiError(f"Content-Type sem boundary utilizável: {content_type!r}")


def _strip_part_headers(segment: bytes) -> bytes:
    """Remove os headers MIME de uma parte, devolvendo só o payload (ou vazio)."""
    chunk = segment.strip()
    if not chunk or chunk == b"--":
        return b""
    for sep in (b"\r\n\r\n", b"\n\n"):
        if sep in chunk:
            return chunk.split(sep, 1)[1].strip()
    return chunk


def _iter_multipart(
    response: httpx.Response, boundary: str, *, max_part_bytes: int = MAX_PART_BYTES
) -> Iterator[str]:
    """Emite cada parte XML de um multipart/mixed conforme os bytes chegam.

    Só a parte ainda aberta é retida no buffer; se ela passar de
    `max_part_bytes` sem fechar, aborta (evita memória ilimitada com input
    não-confiável). O fatiamento é O(n) por chunk, não por parte.
    """
    delimiter = b"--" + boundary.encode()
    dlen = len(delimiter)
    buffer = b""
    for chunk in response.iter_bytes():
        buffer += chunk
        pos = buffer.find(delimiter)
        while pos != -1:
            nxt = buffer.find(delimiter, pos + dlen)
            if nxt == -1:
                break
            payload = _strip_part_headers(buffer[pos + dlen : nxt])
            if payload:
                yield payload.decode("utf-8", errors="replace")
            pos = nxt
        if pos != -1:
            buffer = buffer[pos:]
        elif len(buffer) >= dlen:
            buffer = buffer[-(dlen - 1) :] if dlen > 1 else b""
        if len(buffer) > max_part_bytes:
            raise IsapiError(
                f"parte do alarm stream excede {max_part_bytes} bytes sem boundary de fecho"
            )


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
        self._timeout = timeout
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
        # Alguns firmwares devolvem 200 + XML de erro em vez da imagem; não
        # gravar isso silenciosamente como um .jpg corrompido.
        content_type = response.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            raise IsapiError(
                f"esperava imagem no snapshot do canal {channel}, veio {content_type!r} "
                "(a câmera pode ter respondido um erro com status 200)"
            )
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
        """Assina o alarm stream e emite cada evento XML cru.

        Sem read-timeout (o stream fica ocioso entre eventos), mas mantém o
        connect-timeout configurado — senão um host inalcançável penduraria
        o comando para sempre.
        """
        stream_timeout = httpx.Timeout(self._timeout, read=None)
        with self._client.stream(
            "GET", endpoints.events_path(), timeout=stream_timeout
        ) as response:
            response.raise_for_status()
            boundary = _extract_boundary(response.headers.get("content-type", ""))
            yield from _iter_multipart(response, boundary)
