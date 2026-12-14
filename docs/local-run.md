# Local run guide

## Setup

1. `uv sync --locked`
2. Copy `config.example.yaml` to `config.local.yaml` and set channel IDs plus Slack app/bot IDs.
3. If `.env` is absent, create it from `.env.example`. Fill in the workspace ID, owner ID and per-app tokens.
4. Validate: `uv run --locked python -m main --check-config`

## Run the Slack runtime

```bash
uv run --locked python -m main
```

Start with `MODEL_EXECUTION_ENABLED=false` to test Slack transport with a fixed reply. Enable model replies by setting `MODEL_EXECUTION_ENABLED=true`, `OPENAI_API_KEY` and a compatible `OPENAI_MODEL` in `.env`.

Send a DM to each app. For the shared-thread check, mention Product in the configured channel and ask it to involve Researcher and Developer. Confirm each agent's contribution and the lead's reply appear in the same thread.

## Read-only dashboard

Launch the viewer with the same `DATABASE_PATH` used by the agent process.

```bash
uv run --locked python -m integrations.dashboard
```

Open [the legacy HTML viewer](http://127.0.0.1:8000). Stop it with Ctrl+C.

### React dashboard (development)

In a second terminal, start the API as above, then run the Vite client. API requests are proxied to `127.0.0.1:8000`.

```bash
cd frontend
npm install
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Overview and Tasks poll `/api/overview`, `/api/tasks`, and `/api/tasks/{id}` every five seconds while the tab is visible. Task list filters, pagination, and the optional inspector (`?inspect=`) live in the URL so they survive opening a task and returning.

## Errors vs delivery

- **Execution error:** the model or tool work failed; the run is marked failed in SQLite and a safe message is sent when possible.
- **Delivery error:** execution succeeded but Slack posting failed; the answer remains in SQLite while `delivery_state` is `failed`.
