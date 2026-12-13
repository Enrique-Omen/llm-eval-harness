# AGENTS.md

Notes for coding agents (Codex, Claude Code and others) working in this repo.

- Setup: `pip install -e ".[dev]"` (Python 3.11+).
- Before you finish, both must pass:
  - `pytest -q`
  - `python -m evalh run evals/ --provider replay --out results/run.json && python -m evalh diff results/baseline.json results/run.json`
- No API keys in tests. Use the replay provider or monkeypatch `httpx.post` (see `tests/test_openai_provider.py`).
- A new provider is one class in `evalh/providers.py` plus one entry in `REAL`. Plain HTTP via `_post`, no vendor SDKs.
- Only touch `results/baseline.json` in the same commit as an intentional behavior change, and say why in the message.
