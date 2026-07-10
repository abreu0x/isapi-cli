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
| Publicação | `pipx install isapi-cli` (PyPI, trusted publishing) | 🔧 workflow pronto |

## 🗺️ Roadmap

- [x] CLI tipada + endpoints ISAPI puros, testados (ruff/mypy/cov 98%)
- [x] Cliente httpx com Digest auth + `respx` mock server nos testes
- [x] CLI ligada à execução real (senha via env `ISAPI_PASSWORD`/prompt oculto)
- [x] Erros humanizados (401/conexão/timeout, sem stack trace) + `--timeout`
- [ ] ~~retry / paths v1/v2~~ — adiado: retry mascara falha numa CLI; v1/v2 exige câmera real
- [x] Workflow de publicação PyPI/TestPyPI (trusted publishing, OIDC sem token)
- [ ] Registrar trusted publisher no PyPI + primeiro release + asciinema no README

## 📦 Publicação (trusted publishing)

`publish.yml` usa OIDC — **nenhum token de API no repo**. Configuração manual única
(nome `isapi-cli` verificado livre em PyPI e TestPyPI):

1. **TestPyPI** → https://test.pypi.org/manage/account/publishing/ → _Add a pending publisher_:
   owner `abreu0x`, repo `isapi-cli`, workflow `publish.yml`, environment `testpypi`.
2. **PyPI** → https://pypi.org/manage/account/publishing/ → idem, environment `pypi`.
3. Ensaio: Actions → **publish** → _Run workflow_ (publica no TestPyPI).
4. Release real: criar um **GitHub Release** `v0.1.0` → dispara publish no PyPI.

## 🛠️ Stack

Python 3.12 · typer · Pydantic 2 · httpx (Digest) · pytest · ruff · mypy

## 📄 Licença

MIT — ver [LICENSE](LICENSE).
