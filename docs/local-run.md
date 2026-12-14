# Local run guide

## Setup

1. `uv sync --locked`
2. Copy `config.example.yaml` to `config.local.yaml` and set channel IDs plus Slack app/bot IDs.
3. Copy `.env.example` to `.env` and fill in workspace, owner, and per-app tokens.
4. Validate: `uv run --locked python -m main --check-config`

## Run the Slack runtime

```bash
uv run --locked python -m main
```

Enable model replies by setting `MODEL_EXECUTION_ENABLED=true` and `OPENAI_API_KEY` in `.env`.

## Read-only dashboard

With the same `DATABASE_PATH`:

```bash
uv run --locked python -m integrations.dashboard
```

Open http://127.0.0.1:8000 . Stop with Ctrl+C.

## Errors vs delivery

- **Execution error:** the model or tool work failed; the run is marked failed in SQLite and a safe message is sent when possible.
- **Delivery error:** execution succeeded but Slack posting failed; the answer remains in SQLite while `delivery_state` is `failed`.