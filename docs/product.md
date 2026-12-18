# Personal Agents - Product Brief

## Purpose

A lightweight personal team of AI agents for research, software work and product decisions. Each agent has its own identity in Slack. The owner can work with an agent in a private DM or bring several agents together in a project channel and see how they reach a result.

## Users and operating model

- One owner, using direct messages and approved private Slack channels from desktop or mobile.
- Agents execute on demand when the owner sends a request. Collaboration is scoped to that task; no continuous inference, unsolicited conversations or background agent loops.
- The owner controls tasks, consequential actions and final decisions.
- Start on a MacBook Air; move to an always-on Mac mini or Railway if needed.

## MVP capabilities

- Three agents initially. Product, Researcher and Developer each have a Slack app with their own name, avatar and one-to-one DM. All three run in one Python application.
- In an approved channel, the owner mentions the agent they want to lead. Channels can host one specialist or several agents. The lead can answer directly or ask other agents in that channel to contribute.
- Each participating agent posts progress and findings under its own Slack identity in the original thread. Agents can respond to each other's findings through the shared runtime within task limits. The lead posts the final answer.
- DMs stay with the addressed agent. Shared channels use the relevant thread history and task handoffs. Private DM history stays in the DM.
- Agent roles, tools, Slack app connections and channel access are configured locally. Adding another role uses the same runtime and routing flow.
- Clear execution status, readable errors, citations where applicable, and usage tracking.
- Human approval for consequential external write actions; read-only external tools by default.

## Agent team

| Slack app | Responsibilities | Initial capabilities |
| --- | --- | --- |
| Product | Product ideas, feature planning, user stories and priorities | Project context and structured planning |
| Researcher | Research, fact-checking, comparisons and news | Web search, webpage reading and source citations |
| Developer | Technical analysis, code suggestions and repository exploration | Read approved repository files and Git diffs |

The first setup milestone is a working DM with each agent. Then invite all three to a private channel such as `#agent-team` and verify one shared task. For example, the owner asks `@Product` to assess a feature with Researcher and Developer. Researcher shares evidence, Developer estimates the work, and Product summarizes the decision in the same thread.

## Initial tools

Start with web search, safe webpage reading, approved repository file reading and Git diff. The runtime provides controlled delegation for channel tasks. Web research must distinguish verified sources from assumptions. Agent outputs are advisory or drafts. Add further tools when a role needs them, with deterministic code for calculations.

## Success criteria

- The owner can open a separate DM with each of the three apps and receive a useful reply as that agent.
- In an approved channel, a mention starts one task. Each participating agent posts under its own name in the same thread, and the lead synthesizes the result.
- A follow-up retains relevant conversation context. Channel tasks use their own thread, and DM history remains isolated.
- A new role can be added by configuring its agent and Slack app, choosing tools and channel access, and running the same DM and channel checks.
- Delegations respect configured role permissions and task-wide depth, call, time and usage limits; cycles are rejected. Collaboration never grants additional tool access.
- Unauthorized requests and unassigned tools are blocked by application logic; approval-required actions cannot run without valid owner approval.
- Retries and delivery to multiple Slack apps still start at most one task per owner message. Agent posts never start new tasks. Timeouts and provider errors are visible and recoverable.
- Task history and usage survive application restart; idle operation makes no model calls.

## Out of scope for MVP

Additional roles such as Reviewer, Finance and Content, a dedicated orchestrator, cross-conversation shared memory, scheduled jobs, user accounts, multi-tenancy, arbitrary command execution and automatic code modifications. The dashboard has its own release scope below.

## Web dashboard

The owner should be able to open one local page, see who is working on what, follow a handoff and spot a failure without scanning Slack threads. Slack remains the place to request work, read the full answer and follow up.

The existing viewer shows the 20 most recent tasks. The planned dashboard covers all recorded tasks in the configured workspace, including DMs and approved channels. Each accepted owner request counts once. Contributions belong to that task, and a follow-up in the same thread starts a separate task.

### Views

| View | What the owner can do |
| --- | --- |
| Overview | See the current task, each enabled agent's activity, today's counts and recent failures. Select a participant to inspect their work. |
| Tasks | Search recorded history by safe label or ID. Filter by participant, source, status and date. Open a task to trace its handoffs, timing, tools, usage and Slack delivery. |
| Agents | Review each agent's configured tools, potential collaborators, tasks led and contributions. New configured roles appear automatically. |
| Activity | Follow recorded milestones across the team, filter by agent, task or event type and open the task at the relevant point. |
| Usage | Compare task volume, completion rate, duration, model requests and token totals over time. Identify periods with incomplete usage data. |

### Experience

Use a dark, compact workspace with a narrow navigation rail, a central work area and a right-hand detail panel that opens on selection. Give the active task the most space. Show the lead and contributors connected by actual handoffs. When idle, put recent work and issues first. Keep the same information accessible in a list on smaller screens.

For example, when Product asks Researcher for evidence and Developer for an estimate, the owner sees one task. Selecting Researcher reveals its recorded steps. If Developer finishes but cannot post to Slack, the owner sees both the successful work and the delivery problem.

### Dashboard success criteria

- Within one successful refresh, the owner can identify the active lead, current contributor and latest recorded step. A freshness indicator makes stale data visible. Activity describes recorded work and makes no claim about Slack presence or percentage complete.
- The owner can find a task older than the latest 20, inspect nested contributions and return to the same filtered list. Older work remains readable when detailed events are unavailable.
- A failed contribution or Slack post stays visible even when the lead succeeds. A stored Slack link opens the original conversation when available.
- A shared task counts once in totals. Opening the dashboard causes no agent execution, provider usage or Slack requests.
- The dashboard shows operational metadata only. Conversation text, answers, prompts, tool inputs and outputs stay private.

### Release scope

Deliver overview, task history, task details and progress first. Complete agent profiles, usage reporting and reliability checks next. **Chat comes last**, as a separate follow-up after the read-only dashboard is complete. This release excludes conversation browsing, task controls, approvals, configuration edits and remote access.

See the [dashboard implementation plan](dashboard-implementation-plan.md) and [dashboard architecture](architecture.md#web-dashboard).
