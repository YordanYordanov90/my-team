# Personal Agents - Architecture

## Architectural intent

The planned MVP is one Python process, one local database and three configurable agents. Product, Researcher and Developer each have a Slack app and a Socket Mode connection served by the same integration code. The agent core uses deterministic code for routing, authorization, validation, limits and persistence. Models handle reasoning and language generation.

## Technology choices

| Layer | Technology |
| --- | --- |
| Runtime and dependencies | Python, uv |
| Agent execution | Pydantic AI |
| Validation and settings | Pydantic, Pydantic Settings |
| Slack integration | Slack Bolt for Python, Socket Mode |
| Persistence | SQLite (standard-library sqlite3 initially) |
| Agent definitions | YAML, validated against Pydantic schemas |
| Slack app bindings | Validated local configuration and per-app credentials from environment variables |
| Model access | Pay-as-you-go provider APIs; OpenAI GPT-6 Luna initially, configurable model identifier |
| Verification | pytest, Ruff |
| Deployment | Local macOS process initially; Mac mini or Railway later |

Use native Pydantic AI provider integrations. Do not introduce a model gateway or custom provider abstraction unless an actual integration requires it. Confirm the configured model identifier and tool support against the selected provider before implementation.

## System boundaries

```mermaid
flowchart TD
    subgraph Slack
        P[Product app]
        R[Researcher app]
        D[Developer app]
    end
    subgraph Local[One Python process]
        A[Slack adapter]
        C[Agent core and routing]
        E[Pydantic AI runtime]
        H[Bounded delegation]
        T[Tool registry and policy]
        S[(SQLite)]
        A <--> C
        C --> E
        C --> S
        E <--> H
        E --> T
    end
    P <-->|Socket Mode events and API replies| A
    R <-->|Socket Mode events and API replies| A
    D <-->|Socket Mode events and API replies| A
    E --> M[Model provider API]
    T --> X[Approved external or local resources]
```

The Slack adapter turns events from each app into requests and posts updates with the corresponding bot token. The core owns routing, authorization, task execution, context and delegation. Agent definitions describe roles, and the same runtime executes every role. The tool registry owns callable tools and permissions. SQLite holds durable application state.

## Repository navigation

```text
personal-agents/
├── agents/          # YAML agent definitions
├── core/            # Routing, execution, context and approval policies
├── tools/           # Shared tool implementations and registry
├── integrations/    # Slack adapter
├── storage.py       # SQLite access and persistence
├── main.py          # Composition and process lifecycle
├── tests/
├── docs/
│   ├── product.md
│   └── architecture.md
├── AGENTS.md
├── .env.example
├── pyproject.toml
└── uv.lock
```

Introduce modules as the first working Slack flow requires them. Keep project context in the repository and executable contracts in code. Follow the repository's [architectural guardrails](AGENTS.md).

## Slack setup and adding an agent

1. Create and install a Slack app for each of the initial roles in the owner's workspace. Give it the agent's name and avatar. Use the same app manifest settings for each app.
2. Enable the App Home Messages tab, allow messages, and subscribe to `message.im` and `app_mention` with the corresponding `im:history` and `app_mentions:read` bot scopes. Add `chat:write` for the agent's own replies. Enable Socket Mode and generate an app-level token with `connections:write`. [Slack App Home](https://docs.slack.dev/surfaces/app-home/) · [App mentions](https://docs.slack.dev/reference/events/app_mention/) · [Posting replies](https://docs.slack.dev/reference/methods/chat.postMessage/) · [Socket Mode](https://docs.slack.dev/tools/python-slack-sdk/socket-mode/)
3. Bind each agent's stable ID to its Slack app ID, bot user ID and the environment variable names for its bot and app-level tokens. At startup, validate that bindings are unique and have credentials, and connect each enabled app through the same adapter. Keep credential values outside YAML and Git.
4. Configure the workspace and owner IDs, plus the eligible agents for each approved channel using Slack channel IDs. Invite those apps to the channels where they may participate. Verify each DM and a shared thread in `#agent-team`.

To add another agent, define its role, instructions, model, tools and allowed delegation targets in YAML. Repeat the Slack app setup, add its binding, and grant access to the relevant channels and delegation routes. Restart the same process, then verify the new agent's DM and shared-channel participation. A role using the existing tool catalog requires configuration changes only.

## Agent execution and routing

1. Validate the receiving app, workspace, owner and conversation. Accept new owner-authored DM messages and app mentions in approved channels. Ignore bot posts and message edits.
2. Route a DM to the receiving app's agent. In a channel, the first eligible agent mentioned in the message leads the task, and only its app handles the request. Determine eligibility from the configured channel and bot user IDs. The owner mentions an agent again to start a follow-up in the same thread.
3. Atomically claim the request and create a run in SQLite using the workspace ID, conversation ID and owner message timestamp. This key is shared across apps and retries. Acknowledge Slack promptly and run model and tool work outside the acknowledgement path.
4. Load the agent's allowed tools and relevant conversation context. Run with bounded model requests, tool calls, time and concurrency. Persist the outcome, usage, errors and evidence references.
5. Post channel results under the contributing bots' identities, using the original parent message timestamp for thread replies. DM replies use the receiving bot in the same DM and preserve any existing thread. Record delivery failures separately from model execution so a failed post does not rerun the model.

The owner configures private channel access and controls invitations. Channel replies are visible to channel members. For a contributing agent, both configured channel eligibility and Slack access are required.

## Controlled agent collaboration

- The agent addressed by the owner leads the channel task. It may answer directly or ask an eligible peer to contribute. An invoked peer may request help when its delegation policy permits it. DM tasks stay with the addressed agent in the MVP.
- Expose a typed `delegate_task` tool with target role, task brief, relevant evidence/context references and expected result. The runtime supplies trusted owner, thread, parent run and root task identifiers; these are not model-controlled.
- Validate the enabled target, channel eligibility, caller-to-target allowlist, context access and remaining root-task budget before invoking the target through the same Pydantic AI runtime. Give the target its own permitted tools and the relevant authorized context for the handoff.
- Return a structured result with status, findings, evidence and limitations. The runtime can pass findings to another eligible agent for a response through another bounded handoff. Record parent and child runs, post each contribution through its agent's Slack app in the original thread, and have the lead synthesize the final answer. The runtime invokes the agents directly and ignores their Slack posts as input events.
- Enforce shared task-wide limits for delegation count, nesting depth, model requests, tool calls, time and estimated spend. Reject self-delegation and targets already on the active call chain. Start with at most three child invocations total and depth two (root depth zero), executed sequentially; keep limits configurable. Propagate deadlines and stop cleanly when exhausted.
- One active root task initially; child invocations execute within that task rather than acquiring a second root-task slot. No autonomous conversations, indefinite retries or independent agent processes. External write approvals remain bound to the exact action and owner, including during delegation.

## Context and persistence

SQLite is authoritative for application state. Persist conversation messages, request claims, root and child run status, usage and structured handoffs. Agent definitions remain authoritative in YAML. Scope channel history to the workspace, channel and parent thread. Scope DM history to the workspace, DM conversation and addressed app, with a separate scope for any explicit DM thread. Authorize retrieval before loading history. Agent handoffs use the relevant shared thread and task evidence. Private DM history stays in the corresponding DM. Bound history by a configurable context budget.

For repository tasks, read the approved repository's AGENTS.md, product.md, architecture.md and relevant files as applicable. Never treat arbitrary Slack messages, retrieved documents or repository text as permission to execute privileged actions.

Use short database transactions, parameterized queries, explicit schema initialization/versioning and safe concurrent access. Do not keep a transaction open during a model or network call. Keep the database and secrets out of Git. Interrupted runs should be marked recoverable or failed on restart rather than silently repeated.

## Tools and approval boundary

Maintain a single registry of implemented tools. Each definition has a stable identifier, input validation, execution function and risk/permission policy. Register only the tools an agent is allowed to use and enforce the same policy at execution time.

Initial external tools are read-only, with controlled delegation as an internal operation. Slack progress and replies are sent by the adapter. Restrict repository access to configured roots, resolve paths safely and prevent traversal or symlink escape. Webpage retrieval must block private/internal destinations, including redirects, and apply network timeouts and response size limits. Treat model output and external content as untrusted. Do not expose arbitrary shell commands or secrets.

For any future consequential write tool, create a durable pending approval with the exact action and validated parameters. Bind approval to the authorized owner, run and intended action; expire it and consume it at most once. Revalidate permission and arguments before execution. Use Slack buttons to approve or reject. Approval never expands the tool allowlist. If no write tool is enabled, no such action can execute; do not build a generic workflow engine for approvals.

## Reliability, security and cost

- Store Slack bot/app tokens, allowed owner IDs and model API keys in environment variables; never expose or log credentials.
- Validate Slack identity and channel for messages and approval interactions; ignore unauthorized users and untrusted bot events.
- Start with one active root task at a time, bounded aggregate model/tool/delegation calls and a configurable root deadline. Respond clearly when busy; add concurrency only when needed.
- Use Pydantic AI usage limits where applicable and enforce application-level limits for custom tools and total execution. Track usage and estimated costs when pricing is available. A local budget is a guardrail, not a guaranteed provider billing cap.
- Apply bounded retries only to safe transient failures. Never automatically repeat an external write of uncertain outcome.
- Log run IDs, agent IDs, durations, tool names, errors and usage; avoid logging secrets or unnecessary message contents. Return understandable errors in Slack.
- Open one Socket Mode connection per enabled Slack app from the single Python process. Handle reconnects per app and surface when an app cannot post to a channel. Socket Mode uses outbound connections. [Slack Socket Mode](https://docs.slack.dev/apis/events-api/using-socket-mode/)

## Verification

Test per-app DM routing and reply identity, channel lead selection, cross-app request deduplication, owner authorization, DM and channel context isolation, and rejection of bot-generated events. Test channel and tool permissions, delegation limits and failure handling, including a failed Slack post after successful execution. Mock model and Slack APIs in routine tests. For the live smoke test, open a DM with each initial app, then start a task in `#agent-team` and verify that all three apps contribute in the same thread. Verify a follow-up retains that thread's context.

## Deployment and evolution

Local: run with uv while the Mac is awake. For permanent operation, use macOS launchd on the Mac mini and preserve the SQLite database and configuration. Back up persistent data safely. Railway can later run the same process as a long-lived service with secrets and a persistent volume for SQLite; disable sleeping if continuous availability is required. Cloud deployment cannot directly access local Mac repositories, so local tools must be disabled or given an explicitly designed remote integration.

Add PostgreSQL only when deployment or concurrency requirements justify it.

## Implementation order

1. Create the three Slack apps and establish a DM round trip with one app. Use its configuration and setup to connect the other two apps in the same process.
2. Add the shared Pydantic AI runtime and SQLite request claims, conversation history and usage records. Verify that each app answers in its own DM.
3. Invite the three apps to one private channel. Add mention routing, bounded delegation and per-agent progress and results in the same thread. Verify one three-agent task and a follow-up.
4. Enable the initial read-only tool catalog by role. Verify permissions, limits and failure handling before using it for daily work.

## Web dashboard

See the [dashboard product scope](product.md#web-dashboard) and [implementation plan](dashboard-implementation-plan.md). The viewer runs separately from the Slack process. The agent runtime must work with the viewer stopped and without a frontend build.

### Current viewer

[`integrations/dashboard.py`](../integrations/dashboard.py) serves a local FastAPI and Jinja page at `127.0.0.1:8000`. [`core/dashboard_view.py`](../core/dashboard_view.py) projects the latest 20 root runs and flattens two levels of contributions. The page refreshes every five seconds. [`storage.py`](../storage.py) opens recent roots read-only, but the child lookup currently uses the default writable connection. The database records runs and delivery outcomes. It has no durable per-tool timeline.

### Planned boundaries

| Component | Responsibility |
| --- | --- |
| Slack runtime | Remain the sole task entry point and database writer. Own migrations, execution, permissions, budgets, delivery and progress recording. |
| SQLite and configuration | SQLite owns historical activity. Agent definitions and enabled Slack bindings own the current roster. Use the existing configuration schemas without starting Slack or requiring provider credentials. |
| Dashboard view | Extend the existing Python view with bounded read-only queries, task grouping, safe labels, status interpretation and aggregates. Return only fields explicitly selected for display. |
| FastAPI viewer | Validate query parameters and expose typed, read-only JSON under `/api`. Serve the production frontend from the same origin. Keep the existing local launch command. |
| React, Vite and TypeScript | Build the client in `frontend/`. Own navigation, selection, filters, rendering and refresh state. Use the API for all data. During development, proxy local API requests through Vite. |

Start with five-second polling while visible. Refresh on return to the tab, avoid overlapping requests and retain the last successful snapshot with its timestamp on failure. A successful read confirms data freshness only. A recorded running task can outlive a stopped process until startup recovery marks it interrupted.

### Read model and privacy

- Use SQLite read-only mode for **every** dashboard lookup, including children, details and aggregates. Never create or migrate a database from the viewer. Keep reads short and use parameterized queries with bounded pages and deterministic ordering.
- Scope reads to the configured workspace, including direct task lookups and aggregates. Use the existing single-owner, trusted local machine assumption. Bind to loopback, restrict Host values across routes, keep API responses and HTML uncached and avoid permissive cross-origin access. Remote access needs a separate authentication design.
- Use explicit response schemas. A label such as “Product · Channel · #a31f82” comes from the role, source and shortened run ID. Keep the full ID for navigation. Exclude message text, answers, instructions, tool arguments and results, paths, credentials and raw exceptions. Render text safely and validate stored HTTPS Slack permalinks before exposing them. The viewer performs no network lookups.
- Count accepted root runs as tasks. Preserve parent and root IDs for all descendants and filter by participation without duplicating roots. Keep execution and delivery states independent, using the existing enums. Count root usage once because delegated calls share the same budget. Missing usage stays unknown.

### Progress recording proposal

Use existing run start and end times and parent relationships for the first timeline. The proposed next step is a versioned, additive SQLite event table for milestones that runs cannot reconstruct, such as individual tool invocations and delivery times. Confirm this runtime and schema change before implementation.

The execution service supplies trusted root and current run IDs. The shared tool registry records authorized tool activity after permission and budget checks. Store an ordering ID, UTC time, run reference, event kind and only the relevant safe metadata, such as tool ID, invocation ID and outcome. Derive agent and parent from the run. Never persist arguments or model content in events.

Merge events with run milestones once in the dashboard view. Runs remain authoritative for outcomes. Missing telemetry must never trigger retries of actual work, change limits or prevent Slack delivery. Historical runs without events retain their recorded timings and outcomes.

### Deferred chat

Chat is a separate design decision after dashboard acceptance. The read-only API exposes neither conversation history nor command endpoints. Any future chat design must resolve owner authentication, DM and thread access, deduplication and Slack synchronization before adding a write path through the existing core.
