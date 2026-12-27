# Rollout trace

Only the exact Codex binary that wrote a diagnostic trace bundle runs its
reducer. There is no cross-binary replay compatibility, even between builds
with identical version numbers.

- When changing a raw event or payload, update its writer, reducer, and affected
  fixtures together. Do not add migrations, legacy parsers, or tests for another
  binary's traces. A fallback needs a case the current writer can produce, such
  as a recording interrupted between two events.
- Treat `state.json` as the consumer API and `manifest.json` identity metadata
  as the bundle discovery API. For every `state.json` schema change, including
  changes to types serialized in both raw events and reduced state, bump
  `REDUCED_TRACE_SCHEMA_VERSION` and consider backward compatibility for
  consumers. Breaking changes are allowed. Raw-only changes do not require a
  reduced-state version bump.

<!-- MOP-RDE-1 -->
## MOP-RDE-1 · Recursive design and verification

For each work item, including repairs, proposals, documentation and tests, apply these four steps at the smallest affected scope. Keep the record proportional to the change.

1. Discover the requirement, actor, nouns, verbs, constraints, source revision, open questions and acceptance conditions.
2. Structure the high-level design. Identify owners, services, interfaces, trust boundaries and affected callers.
3. Realize the detailed design. Check existing libraries, donors and recipes before adding code. Record the selected stack, middleware, algorithm, provenance, license and compatibility gaps. Preserve existing contracts.
4. Validate with positive and negative cases. Trace intent down to the changed unit and evidence back to its consumers. Record diff, lint, compile, tests and runtime results separately. Distinguish PASS, FAIL, HOLD, NOT_RUN and NOT_COVERED. Treat summaries and model suggestions as candidates.

Turn each unresolved, contradicted or withdrawn FAQ into a source-linked requirement for the next pass. Recheck affected dependents until no new questions arise. A stable list can still have open work. Respect stricter local rules, privacy, licensing and approval requirements. This guidance grants no access or release authority.
<!-- /MOP-RDE-1 -->
