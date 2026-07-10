# isapi-cli

> **CLI tipada** (typer + Pydantic 2 + httpx Digest) para câmeras Hikvision via ISAPI.

[![CI](https://github.com/abreu0x/isapi-cli/actions/workflows/ci.yml/badge.svg)](https://github.com/abreu0x/isapi-cli/actions)
[![Release](https://img.shields.io/github/v/release/abreu0x/isapi-cli?include_prereleases&style=flat-square)](https://github.com/abreu0x/isapi-cli/releases)
[![License](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)

> **Status:** execução real via `httpx` + Digest auth, testada com `respx`
> (mock server) — cobertura 98%, sem câmera. Publicação no PyPI é a próxima etapa.

## 🚀 Demo em 30s

```bash
uv sync --all-extras
export ISAPI_PASSWORD=...          # ou deixe a CLI pedir por prompt oculto
uv run isapi snapshot --host 10.0.0.9 --channel 1 --output snap.jpg
# → snapshot salvo: snap.jpg (48213 bytes)
```

Comandos: `snapshot` · `events` · `ptz --preset N` · `zoom --zoom N` — todos `--host`
+ `--username`/`--password` (via env `ISAPI_*` ou prompt) + `--insecure` (TLS self-signed).

## 🏗️ Design

```mermaid
flowchart LR
    U[usuário] --> CLI[typer app<br/>tipado, testado]
    CLI --> EP[endpoints ISAPI<br/>paths puros]
    CLI --> C[cliente httpx Digest]
    C -- ISAPI --> CAM[(Câmera Hikvision)]
```

A construção de paths (`endpoints.py`) é **pura** — separada do transporte, testável
100% sem câmera. O cliente httpx com Digest auth entra por cima, sem tocar nessa lógica.

## 🧪 Testes & CI

| Camada | Ferramenta | Status |
|--------|-----------|--------|
| Estilo & tipos | `ruff` + `mypy --strict` | ✅ em CI |
| Unit + CLI + cobertura | `pytest` + `typer.testing` (≥ 80%) | ✅ 98% |
| Execução real | `httpx` Digest + `respx` mock | ✅ |
| Publicação | `pipx install isapi-cli` (PyPI) | _planejado_ |

## 🗺️ Roadmap

- [x] CLI tipada + endpoints ISAPI puros, testados (ruff/mypy/cov 98%)
- [x] Cliente httpx com Digest auth + `respx` mock server nos testes
- [x] CLI ligada à execução real (senha via env `ISAPI_PASSWORD`/prompt oculto)
- [ ] Tratamento de erro humano refinado (paths v1/v2, timeouts, retry)
- [ ] Publicação no PyPI + asciinema no README

## 🛠️ Stack

Python 3.12 · typer · Pydantic 2 · httpx (Digest) · pytest · ruff · mypy

## 📄 Licença

MIT — ver [LICENSE](LICENSE).
