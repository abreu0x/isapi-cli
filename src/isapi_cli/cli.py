"""CLI tipada (typer) para câmeras Hikvision via ISAPI.

Cada comando resolve o path ISAPI (`endpoints.py`, puro) e executa via
`IsapiClient` (`client.py`, httpx + Digest). A senha vem de `ISAPI_PASSWORD`
(env) ou de prompt oculto — nunca de flag que vaza no history do shell.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import httpx
import typer

from isapi_cli.client import IsapiClient, IsapiError

app = typer.Typer(
    help="CLI tipada para câmeras Hikvision via ISAPI.",
    no_args_is_help=True,
    add_completion=False,
)

HostOpt = Annotated[str, typer.Option(envvar="ISAPI_HOST", help="IP/host da câmera")]
UserOpt = Annotated[str, typer.Option(envvar="ISAPI_USERNAME", help="Usuário")]
PassOpt = Annotated[
    str,
    typer.Option(
        envvar="ISAPI_PASSWORD",
        prompt=True,
        hide_input=True,
        help="Senha (ou env ISAPI_PASSWORD; se faltar, é solicitada por prompt oculto)",
    ),
]
InsecureOpt = Annotated[
    bool,
    typer.Option("--insecure", help="Desliga a verificação TLS (câmera com cert self-signed)"),
]
TimeoutOpt = Annotated[float, typer.Option(help="Timeout de conexão/leitura em segundos")]
ChannelOpt = Annotated[int, typer.Option(help="Canal (>= 1)")]


def _humanize(exc: Exception, host: str) -> str:
    """Traduz a exceção de transporte em uma frase acionável (sem stack trace)."""
    if isinstance(exc, httpx.HTTPStatusError):
        code = exc.response.status_code
        if code == 401:
            return "autenticação falhou (usuário/senha incorretos?)"
        return f"câmera respondeu HTTP {code}"
    if isinstance(exc, httpx.ConnectError):
        return f"não consegui conectar em {host} (host/porta/TLS?)"
    if isinstance(exc, httpx.TimeoutException):
        return f"timeout falando com {host}"
    return str(exc)  # IsapiError e demais httpx.HTTPError


@contextmanager
def _session(
    host: str, username: str, password: str, *, insecure: bool, timeout: float
) -> Iterator[IsapiClient]:
    """Abre um `IsapiClient` e traduz falhas de rede/protocolo em saída amigável."""
    try:
        with IsapiClient(host, username, password, verify=not insecure, timeout=timeout) as client:
            yield client
    except (IsapiError, httpx.HTTPError) as exc:
        typer.echo(f"erro: {_humanize(exc, host)}", err=True)
        raise typer.Exit(code=1) from exc


@app.command()
def snapshot(
    host: HostOpt,
    password: PassOpt,
    channel: ChannelOpt = 1,
    username: UserOpt = "admin",
    output: Annotated[Path | None, typer.Option(help="Arquivo de saída do JPEG")] = None,
    insecure: InsecureOpt = False,
    timeout: TimeoutOpt = 10.0,
) -> None:
    """Baixa um snapshot JPEG do canal."""
    with _session(host, username, password, insecure=insecure, timeout=timeout) as client:
        data = client.get_snapshot(channel)
    target = output or Path(f"snapshot-ch{channel}.jpg")
    try:
        target.write_bytes(data)
    except OSError as exc:
        typer.echo(f"erro: não consegui escrever {target} ({exc})", err=True)
        raise typer.Exit(code=1) from exc
    typer.echo(f"snapshot salvo: {target} ({len(data)} bytes)")


@app.command()
def events(
    host: HostOpt,
    password: PassOpt,
    username: UserOpt = "admin",
    insecure: InsecureOpt = False,
    timeout: TimeoutOpt = 10.0,
) -> None:
    """Assina o alarm stream e imprime cada evento XML (Ctrl-C para parar)."""
    with _session(host, username, password, insecure=insecure, timeout=timeout) as client:
        for event in client.iter_events():
            typer.echo(event)


@app.command()
def ptz(
    host: HostOpt,
    password: PassOpt,
    preset: Annotated[int, typer.Option(help="Número do preset (>= 1)")],
    channel: ChannelOpt = 1,
    username: UserOpt = "admin",
    insecure: InsecureOpt = False,
    timeout: TimeoutOpt = 10.0,
) -> None:
    """Move a câmera para um preset PTZ."""
    with _session(host, username, password, insecure=insecure, timeout=timeout) as client:
        client.goto_preset(channel, preset)
    typer.echo(f"preset {preset} acionado no canal {channel}")


@app.command()
def zoom(
    host: HostOpt,
    password: PassOpt,
    channel: ChannelOpt = 1,
    pan: Annotated[int, typer.Option(help="Pan -100..100 (0 = parar)")] = 0,
    tilt: Annotated[int, typer.Option(help="Tilt -100..100 (0 = parar)")] = 0,
    amount: Annotated[int, typer.Option("--zoom", help="Zoom -100..100 (0 = parar)")] = 0,
    username: UserOpt = "admin",
    insecure: InsecureOpt = False,
    timeout: TimeoutOpt = 10.0,
) -> None:
    """Movimento contínuo PTZ (usado para zoom); todos 0 = parar."""
    with _session(host, username, password, insecure=insecure, timeout=timeout) as client:
        client.continuous_move(channel, pan=pan, tilt=tilt, zoom=amount)
    typer.echo("ok")


def main() -> None:
    app()
