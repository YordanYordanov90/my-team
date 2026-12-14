# Personal Agents — Dashboard implementation plan

**Status** · Planned · Local, single-owner, read-only · React, Vite and TypeScript

[Product scope](product.md#web-dashboard) · [Architecture](architecture.md#web-dashboard) · [Current viewer](local-run.md#read-only-dashboard) · [Original implementation plan](implementation-plan.md)

## Outcome

Open the dashboard during a Slack task, identify the lead, inspect the latest contribution and follow the work through delivery. Afterward, find that same task in history and understand what happened without reopening every thread.

Build on the local viewer from tasks 13–14 of the original plan. Keep it usable while the React client takes shape. All milestones below describe future work.

| Milestone | Steps | Ready when |
| --- | --- | --- |
| 1. Working overview | 01–02 | A Slack task appears in the browser and updates without a page reload. |
| 2. Complete history | 03–04 | Every recorded task is reachable with its contribution tree. |
| 3. Detailed progress | 05–06 | The owner can follow individual tool actions and handoffs. |
| 4. Team and usage | 07–08 | Profiles and reporting reconcile with configuration and recorded runs. |
| 5. Local release | 09 | The React viewer can replace the existing page. |

**Dashboard MVP** covers milestones 1–3. Finish milestones 4–5 before starting any chat work.

## Owner stories

- As the owner, I want to see who is working and what changed most recently so that I can tell when a task needs attention.
- As the owner, I want to trace a contribution back to its task and Slack thread so that I can follow up with the right agent.
- As the owner, I want to compare completed work, failures and usage over time so that I can understand what the team is doing.

## Visual direction

Combine a connected view of agent work and a detail panel with compact dark navigation and a yellow accent. Use the team's own name and [Slack avatars](../assets/slack-avatars/).

| Area | Design and behavior |
| --- | --- |
| Navigation | Narrow, collapsible charcoal sidebar with My Team, Overview, Tasks, Agents, Activity and Usage. Pair small line icons with labels. Use one clear selected state. |
| Top bar | Current location, task search and last successful refresh. Keep filters close to the list they affect. |
| Overview | A compact strip for today's counts and usage, then the active task and recent activity. Give recent work the space when idle. Keep the roster visible even for agents with no history. |
| Collaboration view | Subtle dot grid behind small agent nodes. Connect actual parent and child runs with thin lines. Show the lead, current step and elapsed time. A solo DM needs only one participant. |
| Detail panel | Selecting a task or agent opens a dismissible right-hand inspector with status, timing, relevant steps and links. Keep the underlying selection and scroll position. Offer a full task view for longer histories. |
| History and reporting | Dense, readable rows, aligned numbers, quiet dividers and small trend charts. Use a solid background behind tables and text. |

Use near-black surfaces, slightly lighter panels, fine borders, off-white text and muted secondary text. Reserve warm yellow for focus and selection. Pair status colors with words and icons. Reuse local avatars with initials as a fallback. Avoid decorative graphs, oversized metric cards and empty chat controls.

On narrow screens, collapse navigation, stack handoffs chronologically and let details fill the screen. Support keyboard navigation, visible focus, Escape to close the inspector, focus return and reduced motion. Refreshes must preserve reading position and selection.

## Delivery steps

Work in order unless a step lists an earlier prerequisite. Verify each step before moving on. Use temporary SQLite fixtures, fake Slack clients and mocked models for routine tests.

### 01. Expose a safe overview

**Starts from** the existing FastAPI viewer, dashboard view and storage queries.

- Add a typed overview response with the enabled roster, active root and descendants, recent outcomes, today's totals and snapshot time. Scope the data to the configured workspace. Keep the current HTML route working.
- Apply the [dashboard read and privacy rules](architecture.md#read-model-and-privacy) to every lookup. Move child reads to read-only connections. Keep roster loading independent of Slack and model credentials.

**Verify** with dashboard view and route tests. Cover a missing database, empty history, unavailable storage, a foreign workspace, an invalid Host and a database open for concurrent writes. Check the returned fields for private data and verify the viewer never writes.

### 02. Deliver the first React screen

**Requires** 01. Set up `frontend/` with React, Vite and TypeScript. Build the navigation, overview and agent selection using real API data. Show only working destinations. Start with the existing run milestones.

Suggested frontend tools are Tailwind CSS for styling, shadcn/ui for accessible controls, Lucide for icons, TanStack Query for server data and React Router for navigation. Introduce each when a screen needs it. A small handoff tree can use ordinary layout and connecting lines without a graph editor.

Poll every five seconds while visible. Show the last successful refresh and distinct loading, empty, stale and unavailable states. Keep an agent with no active run visibly idle when the snapshot is current.

**Verify** with a controlled running-to-completed transition. Hide and resume the tab, interrupt the API and recover. Confirm the page preserves selection and makes no Slack or model requests. Check desktop and narrow layouts.

### 03. Make all recorded tasks discoverable

**Requires** 01–02. Add a paginated task list and matching API. Search safe labels and IDs. Filter by lead or contributor, DM or channel, execution status and date. Sort by start time with a stable ID tie-breaker. Preserve list state when opening a task and returning.

**Verify** with more than 20 roots, identical timestamps, multiple contributions from one agent and two requests in one thread. Reach the oldest task without duplicates. Exclude duplicate Slack deliveries and busy refusals that started no run.

### 04. Inspect a task and its handoffs

**Requires** 03. Add a direct task URL and a shared detail view for the inspector and full page. Use parent IDs to draw actual handoffs, including nested work. Show recorded start and end times, elapsed duration, safe failures, root usage and each run's delivery outcome. Offer “Open in Slack” only for a valid stored link.

**Verify** a solo DM, Product → Researcher → Developer, two direct contributors, an interrupted run and a successful result with failed delivery. Check missing links, unknown task IDs and links outside the configured workspace. The accessible list and visual tree must agree.

### 05. Record missing progress events

**Requires** 04 and agreement on the [event recording proposal](architecture.md#progress-recording-proposal). This is the first step that changes the agent runtime and database schema.

- Add an incremental migration owned by the runtime. Preserve existing runs. Use stored run boundaries for starts, finishes and accepted handoffs.
- Carry the current run ID through the trusted tool context. Record tool starts and outcomes and Slack delivery transitions. Handle returned tool errors as well as exceptions. Avoid showing a delegation twice as both a tool and a handoff.
- Keep optional event recording separate from permissions, budgets and execution outcomes. Handle missing events without guessing what happened.

**Verify** migration from a populated database, nested and repeated tool calls, denied calls, timeouts, an event write failure and restart recovery. Confirm no private payloads enter events and no tool or Slack action repeats.

### 06. Follow activity across the team

**Requires** 05. Provide one ordered activity feed for Overview, Activity and task details. Merge run milestones with recorded events. Filter by participant, task and event type. Link each item to its task and highlight the selected step. Label older tasks with limited detail.

**Verify** events with equal timestamps, a tool interrupted before completion, refresh during scrolling and history from before the migration. Confirm the same sequence in all three views. Never infer a completion percentage or a future step.

### 07. Add agent profiles

**Requires** 04. Expand the roster into profiles showing configured tools, potential delegation targets, current activity and separate lists of tasks led and contributions. Keep historical work readable when an agent is disabled or removed.

**Verify** a fourth configured role appears without frontend edits or a custom avatar. Check an idle agent and a former contributor. Configured capabilities must never imply access to a particular Slack channel.

### 08. Add usage and performance reporting

**Requires** 03 and 07. Use server-side aggregates across the full selected period. Group tasks by root start time using the same local day boundaries as Overview. Display the reporting time zone.

- Show task volume by outcome, completion rate among finished roots, average finished duration and agent participation. Include interrupted tasks in finished counts and exclude active work from the rate and average.
- Sum recorded root tokens and model requests once. Show missing coverage. Defer cost estimates and per-agent token splits until reliable pricing and attribution exist.

**Verify** totals against fixtures spanning midnight, nested delegations, missing usage and an empty period. Check that overview and reporting agree for the same dates.

### 09. Replace the local viewer and verify release

**Requires** 01–08. Serve the production Vite build through FastAPI. Keep the existing loopback launch command and direct navigation to task pages. Retire the Jinja page after matching its behavior. Update the local run guide and move HTML-specific test assertions to equivalent API and browser checks.

**Release checklist**

- [ ] Run Ruff and the full pytest suite, including dashboard, storage, execution and shared-channel regression tests. Run frontend lint, TypeScript checks, component tests and a production build.
- [ ] Verify keyboard use, responsive layouts, refresh recovery, safe rendering of untrusted labels and rejection of unsafe links. Verify unknown API paths return API errors.
- [ ] Run the viewer alongside SQLite writes and restart both processes independently. Confirm the Slack runtime still starts without frontend assets.
- [ ] During an authorized live check, send one DM per agent and one shared task with contributions from Researcher and Developer. Confirm one root, correct handoffs, a separate follow-up and a working Slack link where available.
- [ ] Compare usage with the stored root record. Confirm viewing history adds no model calls and requires no Slack credentials. Record any skipped live checks separately.

## Last follow-up — chat

After the dashboard passes release checks, decide whether to add contextual chat. Start with a separate proposal for conversation visibility, owner authentication, DM isolation and how browser messages relate to Slack threads. Keep the inspector dedicated to recorded work until then. No composer, conversation API or message synchronization belongs in steps 01–09.
