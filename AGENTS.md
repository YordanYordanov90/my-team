# Architectural Guardrails (AG)

## Context and scope

- Before making changes, read `docs/product.md`, `docs/architecture.md`, and the relevant code and tests.
- The product brief defines what to build and why; the architecture defines system boundaries, responsibilities, and technical decisions.
- Use the repository as the source of project context across sessions. Keep project-specific details in `docs/` and executable contracts in code.
- Raise missing context, conflicting requirements, or undocumented architectural decisions before proceeding when they affect the task.

## Four guardrails

- **Source of Truth (SOT):** Locate and reuse the canonical configuration, schemas, business rules, permissions, limits, and services. Avoid competing definitions and duplicate logic.
- **Protected Paths (Blocks):** Route protected operations through established validation, authorization, usage limits, and service boundaries. Keep secrets and privileged operations outside client code.
- **Pattern Recognition:** Follow established naming, module boundaries, and implementation patterns. In new projects, establish a minimal end-to-end slice before adding abstractions.
- **Echo Signals:** Enforce boundaries through types, schemas, linting, tests, and runtime checks where appropriate. Fix violations at their source and strengthen checks when violations recur.

## Code quality and simplicity

- **KISS:** Prefer the simplest correct, secure, and maintainable solution. Avoid clever code, unnecessary indirection, and premature optimization.
- **Separation of concerns:** Keep business logic, presentation, persistence, and external integrations in their appropriate boundaries. Give functions and modules focused responsibilities.
- **YAGNI:** Implement only what is needed now. Introduce abstractions, design patterns, and additional layers only when they solve a demonstrated problem.
- **Readability:** Use descriptive names, explicit control flow, and small, cohesive functions. Write comments to explain non-obvious intent, not obvious behavior.
- **Pragmatic DRY:** Centralize shared rules and meaningful repeated logic, but do not force unrelated behavior into a common abstraction.
- Prefer existing language, standard library, and framework capabilities over new dependencies when they meet the requirements without adding complexity.

## Implementation

- Identify the relevant sources of truth, protected paths, and reference patterns before editing.
- Make the smallest coherent change that satisfies the requested scope. Avoid speculative features, unnecessary dependencies, and unrelated refactoring.
- Explain significant technical decisions and trade-offs. Ask for approval before changing the agreed architecture, expanding scope, or performing destructive actions.
- Preserve existing behavior and unrelated user changes. Do not commit, push, or merge unless requested.
- Validate inputs at trust boundaries, handle failures explicitly, and keep sensitive data out of logs.
- For AI features, treat external content and model output as untrusted. Enforce tool permissions and usage limits in code.
- Use applicable skills for specialized workflows; do not let them override these guardrails.

## Definition of done

- Verify the change against the requirements and acceptance criteria.
- Add or update relevant tests and run applicable project checks, including linting, type checking, tests, and builds.
- Fix violations introduced by the change without weakening checks. Report failed or skipped checks accurately.
- Update project documentation when an approved change affects requirements or architecture.
- Summarize changes, significant decisions, verification results, and remaining risks. Never claim unverified results.