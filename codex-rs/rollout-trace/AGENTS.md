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

<!-- SYNEXIA-LDD-INHERIT-1 -->
## Log-Driven Scaffolding Development (LDD)

Apply the [repository LDD rule](../../AGENTS.md) to code, tests and documentation in this scope. Start with a chat request or TODO. Trace contracts, imports, callers and callees down to each atom. Log redacted observations on entry, return and failure. Use MOP, M3 and CPULLM on CPU to review gaps. Keep unfinished stubs isolated and preserve working behavior. Verify affected callers and each parent on the way up. A log or summary alone cannot pass a gate. Keep stricter local rules in force.
