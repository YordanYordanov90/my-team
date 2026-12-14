# Personal Agents implementation plan

## Outcome and scope

Run Product, Researcher and Developer on one Mac from one Python agent process. Each agent has its own Slack app and DM. In an approved private channel, the owner can ask an agent to lead a task and watch the three apps contribute in the original thread. After that flow works, add a read-only dashboard at `127.0.0.1` for inspecting recent activity.

The local Python 3.13 environment and lockfile already exist. Implementation starts at task 01. Use the existing docs for product behavior, architectural boundaries and development guardrails. Railway, public web access, browser chat, additional production roles, shared memory and external write tools are deferred. [Product brief](product.md) · [Architecture](architecture.md) · [Guardrails](AGENTS.md)

## User stories

- As the owner, I want to DM each agent directly so that I can ask a private question and keep its context in that conversation.
- As the owner, I want to invite agents to a project channel and see each one's updates so that I can follow their findings and the lead's recommendation.
- As the owner, I want to add roles through configuration so that the team can grow without a new runtime or listener implementation.
- As the owner, I want to review recent runs and failures in a local browser so that I can check activity across Slack conversations.

## Instructions for the implementing model

1. Pick one numbered task whose prerequisites are ready. Read the relevant sections of the two design docs and inspect the files and tests named in that task. Paths below describe where to put new code. Keep existing names and interfaces if prior work already provides them.
2. Make the smallest change that passes the task's acceptance checks. Use one runtime, one Slack adapter implementation and one tool registry. Types and tests should enforce boundaries. Add dependencies only when the current task uses them.
3. Run the task's verification command, then run `uv run --locked ruff check .` and `uv run --locked python -m pytest -q`. Run `uv sync --locked` if dependencies need syncing. If a change adds a dependency, update `uv.lock` with `uv`.
4. Report the task number, files changed, checks passed, and any live check still pending. Stop at that task's boundary. When a live credential or Slack permission is missing, finish the offline checks and record the precise live check that remains. Track offline and live results individually.

Use temporary SQLite files and fake Slack clients for routine tests. Use Pydantic AI's `TestModel` or `FunctionModel`, and disable real model requests in tests. Use `asyncio.run` from ordinary pytest tests wherever that is sufficient. Keep real credentials in the owner's local `.env`. Inspect the names in `.env.example` and keep tokens, exception payloads and private message contents out of test fixtures and ordinary logs. [Pydantic AI agent API](https://pydantic.dev/docs/ai/api/pydantic-ai/agent/)

To start a coding session with a smaller model, use this prompt.

> Read docs/AGENTS.md and docs/implementation-plan.md, then implement only task NN. Read the product and architecture sections relevant to that task. Reuse earlier work, run the listed checks, and report the changed files, results and any live verification that still needs credentials.

## Milestones

| Milestone | Tasks | Observable outcome |
| --- | --- | --- |
| First Slack connection | 01–02 | One app can reply to its owner in a DM |
| Three independent agents | 03–05 | Each app answers as itself and remembers its own DM |
| Shared project thread | 06–07 | One owner mention starts one task with bounded, visible collaboration |
| Useful role tools | 08–11 | Developer can inspect approved files and Researcher can cite public sources |
| Local release | 12 | Smoke test covers Slack, restart, and adding a configured role |
| Local dashboard | 13–14 | The owner can inspect runs in a read-only browser view |

## 01. Load and validate local configuration

**Prerequisites** Existing environment. **Files** `settings.py`, `main.py`, `agents/*.yaml`, `config.example.yaml`, `.env.example`, `.gitignore`, `tests/test_settings.py`.

1. Create role definitions for `product`, `researcher` and `developer` with stable IDs, short role instructions, optional model overrides, tool IDs and allowed peers. Start with empty tool lists and add each ID when its tool is implemented. Load YAML with `safe_load` and validate it with Pydantic.
2. Add a checked-in sample for Slack app ID, bot user ID, token variable names and channel eligibility. Load actual bindings from ignored `config.local.yaml`. Keep workspace ID, owner ID and the existing per-app tokens in their existing environment variables. Add `OPENAI_MODEL` as a configurable default for the later model task. Default `DATABASE_PATH` to `.data/my-team.sqlite3` and add the local data directory to `.gitignore`.
3. Validate unique agent, app and bot user IDs, known role references, and credentials for enabled connections. Allow enabling a single app for the first smoke test. Keep disabled role definitions available for validation. Validate the OpenAI key and exact API model ID when model execution is enabled in task 04.
4. Make `uv run --locked python -m main --check-config` validate local settings and print a short result without starting services or exposing values. Report missing settings by name.

**Pass when** A one-app fixture and a three-app fixture load. Duplicate bindings, unknown channel roles, a malformed YAML file and a missing enabled token fail with actionable messages. Settings validation makes no network requests.

**Verify** `uv run --locked python -m pytest -q tests/test_settings.py`.

## 02. Reply to an authorized Slack DM

**Prerequisites** 01. Live check requires one installed Slack app. **Files** `integrations/slack.py`, `main.py`, `tests/test_slack_dm.py`.

1. Create one Slack Bolt `AsyncApp` and one `AsyncSocketModeHandler` per enabled binding through the same construction loop. Start and close the handlers from one process. Validate each bot token's workspace and bot user ID with Slack at startup. Pass the receiving binding into each listener and use its bot client to post replies.
2. Listen for new one-to-one messages. Verify configured app, workspace and owner, and reject bot posts, edits and group DMs. Use the incoming DM ID for the reply and preserve the original threading.
3. Return a fixed acknowledgement under the app's own name. Keep the listener prompt and send the reply outside the acknowledgement path. This task exercises Slack transport before adding persistence and model calls. [Bolt Socket Mode](https://docs.slack.dev/tools/bolt-python/concepts/socket-mode/)

**Pass when** A fake owner DM produces one reply via the receiving app client. An unauthorized user, wrong workspace or bot-authored event produces no reply. For the live check, configure one app, run `uv run --locked python -m main` and send it a DM. [Slack setup in the architecture](architecture.md#slack-setup-and-adding-an-agent)

**Verify** `uv run --locked python -m pytest -q tests/test_slack_dm.py`.

## 03. Persist requests and execution state

**Prerequisites** 02. **Files** `storage.py`, `core/execution.py`, `integrations/slack.py`, `tests/test_storage.py`, `tests/test_execution.py`.

1. Initialize a versioned SQLite schema. Store each accepted owner request with a unique key on `(workspace_id, conversation_id, message_ts)`. Keep Slack timestamps as strings. Persist root run ID, role, start/end time, status, safe failure summary and delivery state. Add child data later in task 07.
2. Validate and route an event, then claim the request and create its run in one short transaction. Configure Bolt with `process_before_response=True` so the listener returns after the claim. Dispatch reply and model work as a tracked background task. Verify that the claim precedes the acknowledgement. Keep network calls outside the transaction and the acknowledgement path.
3. Allow one active root run. If a different valid request arrives while busy, record its disposition and send a short busy reply once. An already claimed message produces no new work or reply. Keep database writes parameterized and close connections cleanly.
4. Persist the execution outcome before attempting delivery. Record delivery failures separately. When starting up, mark interrupted runs as interrupted and leave their request claims in place. The owner can retry by sending a new message.

**Pass when** Replayed and concurrent duplicate events produce one run. A separate request gets a busy response while a run is active. Reopening the database retains the claim and run history. A failing Slack post leaves the execution result intact. Simulated restart marks an unfinished run interrupted without replaying it.

**Verify** `uv run --locked python -m pytest -q tests/test_storage.py tests/test_execution.py`.

## 04. Run the addressed role through Pydantic AI

**Prerequisites** 03. Live check requires the OpenAI key and verified API model ID. **Files** `core/runtime.py`, `core/execution.py`, `settings.py`, `tests/test_runtime.py`.

1. Replace the fixed reply with the result of a Pydantic AI agent constructed from the addressed role. Use the native OpenAI Responses integration. Inject a test model at the same construction point as the real model.
2. Create a per-root `RunUsage` and `UsageLimits`. Start with a configurable 90-second overall deadline, ten model responses and a 24,000-token total budget. Keep these defaults in one settings definition. Bound provider timeouts and disable automatic client retries for this first slice so an attempted call count is predictable. Usage-based limits can be reached after a response arrives. [Pydantic AI usage and limits](https://pydantic.dev/docs/ai/api/pydantic-ai/usage/)
3. Store the answer, usage and safe failure reason in SQLite. Log run ID, role and duration. Report timeouts, limits and provider failures in the original DM in a form the owner can act on.
4. Enable and configure Product, Researcher and Developer through the same path. Confirm the configured model ID with the provider before the live check. The name listed in the architecture is a starting preference and may differ from the API ID.

**Pass when** The fake model receives the intended role's instructions, and different bindings give replies attributed to their own apps. Timeout and provider failure each finish the run and release the active slot. Starting the process and leaving it idle makes zero model requests. The live check is one short DM per app.

**Verify** `uv run --locked python -m pytest -q tests/test_runtime.py tests/test_slack_dm.py tests/test_execution.py`.

## 05. Give each DM its own history

**Prerequisites** 04. **Files** `storage.py`, `core/execution.py`, `core/runtime.py`, `tests/test_context.py`.

1. Store accepted user messages and persisted agent replies. Scope a DM to workspace, conversation and addressed app. Use a distinct scope for explicit DM threads.
2. Load recent messages in chronological order with both a message limit and a content limit. Start with up to 20 prior messages and 12,000 characters, configurable in one place. Pass the current message separately and include it once. Keep model usage scoped to the current root run even when history is loaded.
3. Keep the storage API responsible for scoping the query. Use explicit author and role attribution in history.

**Pass when** A follow-up in Product's DM receives a fact from its own prior context. Researcher, another DM thread and another workspace receive none of that context. History survives reopening SQLite and obeys both bounds.

**Verify** `uv run --locked python -m pytest -q tests/test_context.py`.

## 06. Route shared channel mentions to one lead

**Prerequisites** 05. Live check requires a private channel with the three enabled apps invited. **Files** `core/routing.py`, `integrations/slack.py`, `core/execution.py`, `storage.py`, `tests/test_channel_routing.py`.

1. Subscribe each app to `app_mention`. Map parsed Slack bot mentions to eligible agents using the configured bot user IDs for that channel. The first eligible mention in message order leads. Only the selected app can claim the request. Reuse the unique claim from task 03 across apps.
2. Scope history to `(workspace_id, channel_id, thread_ts)`. Use the owner message timestamp as the parent if it starts a new thread. A follow-up mention in the existing thread starts a new root run with that thread's history. [Slack app mentions](https://docs.slack.dev/reference/events/app_mention/) · [Slack thread replies](https://docs.slack.dev/reference/methods/chat.postMessage/)
3. Send direct answers from the lead app in the thread. Ignore notifications and messages outside the approved channels and reject bot-authored events before claiming.

**Pass when** One fixture delivers the same multi-mention event to all three apps in different orders and only the selected app starts a run. A new thread receives no history from another thread or from any DM. A follow-up in the same thread receives the earlier exchange.

**Verify** `uv run --locked python -m pytest -q tests/test_channel_routing.py tests/test_context.py`.

## 07. Enable bounded agent collaboration

**Prerequisites** 06. **Files** `core/delegation.py`, `core/runtime.py`, `core/execution.py`, `tools/registry.py`, `storage.py`, `integrations/slack.py`, `tests/test_delegation.py`.

1. Add the first registry entry, `delegate_task`, with typed inputs for target role, brief, evidence references and expected result. The application supplies the owner, thread, parent and root IDs. Authorize retrieval using those application values and resolve references within the authorized thread or current task.
2. Before invoking a peer, enforce role enablement, configured channel eligibility, caller-to-target permission, cycle and self-call checks, count and depth limits, and remaining time and usage. Default to at most three child invocations and depth two. Keep calls sequential with a single tool call executing at a time. Share the root deadline and usage object across parent and child. DMs have no delegation tool.
3. Post a short progress update with the target bot client before passing context to it. Treat a failed progress post as an unavailable contributor and return that status to the caller. Save each invoked child's result and its inclusive usage under the parent run. Use the shared root usage as the task total. Post the finding with the child bot client in the original thread. If the findings post fails, record the delivery error and return the saved finding to the lead.
4. Return status, findings, evidence and limitations to the caller so another approved handoff can respond to the finding. The addressed lead posts the synthesis. Count delegation calls and local tool calls against the same root budget. Start with 12 tool calls across the task and keep the limit configurable.

**Pass when** A scripted three-agent task produces Researcher and Developer progress and findings under their own names and one final Product reply. Developer can receive Researcher's authorized evidence. A disallowed peer, failed progress post, cycle, exhausted budget or deadline blocks the next invocation and leaves a readable status. Bot output starts zero additional root runs.

**Verify** `uv run --locked python -m pytest -q tests/test_delegation.py tests/test_channel_routing.py tests/test_execution.py`.

## 08. Let Developer read approved repository files

**Prerequisites** 07. **Files** `tools/repository.py`, `tools/registry.py`, `settings.py`, `agents/developer.yaml`, `tests/test_repo_read.py`.

1. Configure an owner-approved repository alias, local root and explicit allowed relative files. Start with an empty allowlist. Accept an alias and a relative file path as input. Resolve the file under its approved root and enforce path scope before opening it.
2. Read bounded UTF-8 text from regular files. Reject secret paths, absolute paths and paths that traverse or escape via symlinks. Reject symlinks for the initial version so reads and later Git diffs use the same path policy.
3. Register the tool for Developer and check the same permission at execution time. Return the path with the result for attribution. Treat contents as evidence and keep permissions in application code.

**Pass when** Developer reads an approved fixture and receives its relative path. An unlisted file, secret file, path outside the root, symlink or binary file is denied. Other roles cannot invoke the tool.

**Verify** `uv run --locked python -m pytest -q tests/test_repo_read.py`.

## 09. Add a bounded Git diff tool

**Prerequisites** 08. **Files** `tools/repository.py`, `tools/registry.py`, `agents/developer.yaml`, `tests/test_git_diff.py`.

1. Reuse task 08's repository and file policy. For the initial version, take one explicit approved file and report its unstaged diff against the index.
2. Invoke Git directly with a fixed argument list, literal path handling, and external diff drivers, text conversion and repository-controlled file monitors disabled. Run it in the approved repository and cap execution time and collected output. Keep caller input in the file-path argument.
3. Enforce the Developer permission and count the call against the root tool budget. Return a clear result for a clean file or a non-Git directory.

**Pass when** A temporary Git repository with a changed approved file gives a bounded diff. An unapproved file returns no content. Test a clean file, a non-Git directory and a file name containing pathspec characters.

**Verify** `uv run --locked python -m pytest -q tests/test_git_diff.py tests/test_repo_read.py`.

## 10. Add Researcher web search with source links

**Prerequisites** 07 and a verified search-capable model for the live check. **Files** `tools/web_search.py`, `tools/registry.py`, `agents/researcher.yaml`, `tests/test_web_search.py`.

1. Register a `search_web(query)` function for Researcher. Make one bounded request per call through the existing OpenAI Responses integration with only the native web search capability available. Pass `max_tool_calls=1` in the Responses model settings' `extra_body` for that request and verify the outgoing limit in a fake provider test. Check both shared budgets before dispatch and account for the response once through shared usage. [OpenAI web search](https://developers.openai.com/api/docs/guides/tools-web-search) · [Pydantic AI native tools](https://pydantic.dev/docs/ai/tools-toolsets/native-tools/)
2. Extract source links from returned citations or search source data and pass structured references with the findings. In the answer, distinguish source evidence from inference. If search is unsupported for the selected API model, return an unavailable status and leave that live check pending.
3. Search using an explicit query with only the necessary terms. Keep raw conversation history, secrets and repository file contents out of search requests.

**Pass when** Only Researcher can search. A fake provider response yields attributed links. Missing sources and budget exhaustion yield clear results. The live check is one public query with at least one source link that the owner can verify.

**Verify** `uv run --locked python -m pytest -q tests/test_web_search.py`.

## 11. Add safe public webpage reading

**Prerequisites** 10. **Files** `tools/web_read.py`, `tools/registry.py`, `agents/researcher.yaml`, `tests/test_web_read.py`.

1. Expose one read-only tool for public HTTP(S) pages. Reject credentials in URLs and local, private, reserved or otherwise nonpublic destinations. Apply the same rules to each redirect. Use the validated addresses for the outbound connection so resolution cannot change between validation and use.
2. Use `aiohttp` with a short timeout, bounded redirects and streamed response limits. Accept text and HTML in the first version. Extract bounded text and retain the final source URL. Send neither cookies nor authorization headers.
3. Test address and redirect checks with a fake resolver and fake transport. Register and enforce the Researcher permission and shared tool budget at execution time.

**Pass when** A public text fixture yields readable text and its source URL. Local addresses, private DNS results, private redirect targets, oversized bodies and timeouts produce controlled errors. Normal tests make no real network calls.

**Verify** `uv run --locked python -m pytest -q tests/test_web_read.py tests/test_web_search.py`.

## 12. Verify the local Slack release

**Prerequisites** 01–11. **Files** `tests/test_local_flow.py` and a short local run guide alongside the existing docs.

1. Add an end-to-end offline test through the adapter, runtime, SQLite and fake network clients. Exercise one ordinary DM and a shared thread. Verify an extra test role can be added by supplying its role definition, app binding, and channel and delegation settings.
2. Document `uv sync --locked`, `uv run --locked python -m main --check-config`, `uv run --locked python -m main`, the sample config and the required Slack credentials. Include the distinction between an execution error and a delivery error.
3. With the owner's Slack access and model credentials, send one DM per app. In the private test channel, ask `@Product` to assess a small feature with Researcher and Developer. Confirm each app's own name, one thread, one lead synthesis and source links. Mention the lead again in a follow-up that depends on a detail from the thread.
4. Restart the process and verify stored history, usage and the next authorized reply. Leave the app idle briefly and verify that no run or additional model usage is recorded.

**Pass when** The offline flow passes, and the three DMs and shared task have been observed in the real workspace. Record which live steps are pending if access or credentials are missing.

**Verify** `uv run --locked ruff check .` and `uv run --locked python -m pytest -q`, then the live steps above.

## 13. Add a read-only dashboard data view

**Prerequisites** 12 offline acceptance. **Files** `storage.py`, `core/dashboard_view.py`, `integrations/slack.py`, `tests/test_dashboard_view.py`.

1. Read the latest 20 root runs and their children from the existing SQLite database through a read-only connection. Return agent name, timestamps, state, safe error, usage and child contributions as role/status/timing summaries. Treat unavailable data explicitly. Use recorded activity for status and label it accordingly.
2. Save an optional Slack thread permalink from the Slack adapter using the lead app's client and the original channel and parent message timestamp. A lookup failure leaves the link absent. The dashboard reads the stored link and makes no Slack calls. [Slack message permalinks](https://docs.slack.dev/reference/methods/chat.getPermalink/)
3. Keep raw DM and thread messages, prompts, credentials, exception payloads and filesystem paths out of the dashboard view. Display root usage once.

**Pass when** The read-only view works while the agent writes to SQLite. Results are bounded, grouped by run, ordered by recent activity and safe to show. An empty or missing database produces a readable empty state.

**Verify** `uv run --locked python -m pytest -q tests/test_dashboard_view.py`.

## 14. Serve the dashboard on the Mac

**Prerequisites** 13. **Files** `integrations/dashboard.py`, `integrations/templates/`, `pyproject.toml`, `uv.lock`, `tests/test_dashboard.py`, local run guide.

1. Add FastAPI, Uvicorn and a small server-rendered Jinja2 template. Use `httpx` as a development dependency if testing through FastAPI's `TestClient`. Expose `GET /` for role activity and recent tasks. Refresh while viewing so running tasks update. Show progress and failures, and link back to Slack when a permalink is available. [FastAPI templates](https://fastapi.tiangolo.com/advanced/templates/)
2. Launch this as an optional local viewer using the same `DATABASE_PATH`. Give the module a loopback-only entry point at `http://127.0.0.1:8000`. Keep the viewer outside the agent startup path. Restrict HTTP Host values to loopback, escape displayed data, and send `Cache-Control: no-store`. Keep Slack as the input interface.
3. Document `uv run --locked python -m integrations.dashboard` and how to stop the viewer. Test the route with fixture data and no model or Slack credentials.

**Pass when** The owner can open the local page while the agent process runs, see a run's participants and status update, and follow an available Slack link. The route renders empty and failure states, escapes user-controlled values, and has no task submission endpoint.

**Verify** `uv run --locked python -m pytest -q tests/test_dashboard.py tests/test_dashboard_view.py`, then open the local URL with a seeded or live database.

## Release checks and decisions

- Three distinct Slack identities work in DMs and in one approved thread. A fourth test role needs configuration changes only. Tasks 02, 04, 06, 07 and 12 cover this.
- Duplicate Slack deliveries start one root run, channel work never receives private DM history, and agent output never triggers new root work. Tasks 03, 05, 06 and 07 cover this.
- Tool access stays with the invoked role and task limits survive handoffs. Restart preserves history and usage, and failures are visible. Tasks 03, 07–12 cover this.
- The dashboard reads the same data, works on loopback and leaves Slack as the only task entry point. Tasks 13–14 cover this.
- The owner supplies Slack tokens, workspace and channel IDs, the approved repository paths, and access to a compatible OpenAI model. Use fake values and clients until the corresponding live check. Treat internet deployment and its authentication as separate decisions.
