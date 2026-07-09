"""Construção pura dos paths ISAPI (bytes → string), separada do transporte.

Sem rede aqui: dá pra testar 100% sem câmera, e é onde vivem as regras de
numeração de canal do Hikvision (canal N → id de stream N01).
"""

from __future__ import annotations


def _require_channel(channel: int) -> None:
    if channel < 1:
        raise ValueError("channel deve ser >= 1")


def snapshot_path(channel: int) -> str:
    """Path do snapshot JPEG do main stream do canal."""
    _require_channel(channel)
    return f"/ISAPI/Streaming/channels/{channel}01/picture"


def events_path() -> str:
    """Path do alarm stream de eventos."""
    return "/ISAPI/Event/notification/alertStream"


def ptz_preset_path(channel: int, preset: int) -> str:
    """Path para mover a câmera a um preset PTZ."""
    _require_channel(channel)
    if preset < 1:
        raise ValueError("preset deve ser >= 1")
    return f"/ISAPI/PTZCtrl/channels/{channel}/presets/{preset}/goto"


def zoom_path(channel: int) -> str:
    """Path do controle contínuo (usado para zoom)."""
    _require_channel(channel)
    return f"/ISAPI/PTZCtrl/channels/{channel}/continuous"
