"""CLI tipada (typer) para câmeras Hikvision via ISAPI.

Esqueleto: cada comando resolve o request ISAPI (método + URL) e o imprime.
A execução real (httpx com Digest auth) entra na próxima etapa — por ora o
foco é a superfície tipada da CLI, testável com `typer.testing`.
"""

from __future__ import annotations

from typing import Annotated

import typer

from isapi_cli import endpoints

app = typer.Typer(
    help="CLI tipada para câmeras Hikvision via ISAPI.",
    no_args_is_help=True,
    add_completion=False,
)

HostOpt = Annotated[str, typer.Option(help="IP/host da câmera")]
ChannelOpt = Annotated[int, typer.Option(help="Canal (>= 1)")]


def _show(method: str, host: str, path: str) -> None:
    typer.echo(f"{method} https://{host}{path}")


@app.command()
def snapshot(host: HostOpt, channel: ChannelOpt = 1) -> None:
    """Baixa um snapshot JPEG do canal."""
    _show("GET", host, endpoints.snapshot_path(channel))


@app.command()
def events(host: HostOpt) -> None:
    """Assina o alarm stream de eventos."""
    _show("GET", host, endpoints.events_path())


@app.command()
def ptz(
    host: HostOpt,
    preset: Annotated[int, typer.Option(help="Número do preset (>= 1)")],
    channel: ChannelOpt = 1,
) -> None:
    """Move a câmera para um preset PTZ."""
    _show("PUT", host, endpoints.ptz_preset_path(channel, preset))


@app.command()
def zoom(host: HostOpt, channel: ChannelOpt = 1) -> None:
    """Controle de zoom (continuous move)."""
    _show("PUT", host, endpoints.zoom_path(channel))


def main() -> None:
    app()
