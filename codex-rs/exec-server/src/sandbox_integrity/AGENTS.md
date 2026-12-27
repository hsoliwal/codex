# Sandbox integrity: scope and review contract

Runtime integrity checks are paused at the shared runner entry point. Do not
perform dependency discovery, policy preparation, checks, or telemetry during
command execution. The checker implementation and isolated tests remain for now;
the command-launch failure/timeout integration test is ignored while paused.

When enabled, these checks emit telemetry only. Findings and preparation errors must
not change sandbox construction, permissions, approvals, or command execution.
Supported backends are Seatbelt, bubblewrap, and MXC; legacy Windows is out of scope.

## Responsibilities

- Backends supply complete dependency inventories and interpret the request's
  original filesystem policy: resolve command temp directories and MXC volumes,
  and reuse the backend's deny-glob expansion where enforcement expands globs.
- The runner prepares dependency facts and invokes each checker per dependency.
  Checkers remain independent of inventories and telemetry.
  Blocking work runs on the blocking pool with a five-second caller timeout.
  Timeouts use the existing check metric (`dependency=preparation`, `outcome=error`,
  `error_kind=timeout`). Late results are discarded; cancelling the blocking task
  or its scanner subprocess is deferred.
- Telemetry derives bounded tags from the policy, dependency facts, and checker
  results. Never emit paths, environment values, or error text.
  A missing metrics client disables emission, never the checks themselves.
  Use the process-global metrics client; separately injected clients in programs
  embedding Codex are outside this phase's scope.

## Deliberate approximation

Honor the basic read/write/deny rules. Do not reconstruct native enforcement or
audit OS ACLs. Additional backend protections can produce false positives;
additional write grants (such as Seatbelt scratch access) can produce false
negatives. Backend glob/symlink nuances and writable hard-link aliases are not
fully modeled. The separate glob scan can differ from enforcement's snapshot.
Metrics describe observed checker outcomes, not accuracy or missed violations.

These are accepted limitations of this phase, not requests to duplicate backend
implementations. Review against this scope. Regressions in explicit policy
handling, executor context, or reporting remain actionable; this is not a blanket
exemption for false positives or false negatives.

## Eligibility

Skip `SandboxOverride::EscalatedSandboxWithRestrictions` before preparation or
telemetry: these approved escalations retain only deny-read restrictions.
An ordinary configured `:root = write` policy with denials is still checked.
Do not infer approval from policy shape.

<!-- MOP-RDE-1 -->
## MOP-RDE-1 · Recursive design and verification

For each work item, including repairs, proposals, documentation and tests, apply these four steps at the smallest affected scope. Keep the record proportional to the change.

1. Discover the requirement, actor, nouns, verbs, constraints, source revision, open questions and acceptance conditions.
2. Structure the high-level design. Identify owners, services, interfaces, trust boundaries and affected callers.
3. Realize the detailed design. Check existing libraries, donors and recipes before adding code. Record the selected stack, middleware, algorithm, provenance, license and compatibility gaps. Preserve existing contracts.
4. Validate with positive and negative cases. Trace intent down to the changed unit and evidence back to its consumers. Record diff, lint, compile, tests and runtime results separately. Distinguish PASS, FAIL, HOLD, NOT_RUN and NOT_COVERED. Treat summaries and model suggestions as candidates.

Turn each unresolved, contradicted or withdrawn FAQ into a source-linked requirement for the next pass. Recheck affected dependents until no new questions arise. A stable list can still have open work. Respect stricter local rules, privacy, licensing and approval requirements. This guidance grants no access or release authority.
<!-- /MOP-RDE-1 -->
