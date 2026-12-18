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

Build the React client once (or after frontend changes), then launch the viewer with the same `DATABASE_PATH` used by the agent process.

```bash
cd frontend
npm install
npm run build
cd ..
uv run --locked python -m integrations.dashboard
```

Open [http://127.0.0.1:8000](http://127.0.0.1:8000). The API and UI share that origin. Task pages work at direct URLs such as `/tasks/{id}`. Stop the viewer with Ctrl+C.

The Slack runtime (`python -m main`) does not require frontend assets.

### React dashboard (development)

For hot reload, start the API as above, then run Vite in a second terminal. API requests are proxied to `127.0.0.1:8000`.

```bash
cd frontend
npm run dev
```

Open [http://127.0.0.1:5173](http://127.0.0.1:5173). Poll intervals, filters, and inspectors match the production build served on port 8000.

## Errors vs delivery

- **Execution error:** the model or tool work failed; the run is marked failed in SQLite and a safe message is sent when possible.
- **Delivery error:** execution succeeded but Slack posting failed; the answer remains in SQLite while `delivery_state` is `failed`.
