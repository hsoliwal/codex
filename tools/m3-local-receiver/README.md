# Independent local-agent package receiver

Optional local integration for the Codex fork, with no upstream CLI changes.
Build an independent pair of non-conflicting VS Code clients from your own
trusted, clean adapter checkout. This receiver does not include the adapter
implementation, vendor extension code, private canonical owner source or
model weights. It invokes the adapter's existing packaging recipe rather
than duplicating summarization, model routing or native tooling.

Python 3.11+ and Git are required. Provide the exact Git commit and a new
output directory outside the adapter checkout; no download, install, model
invocation, credential access, or source modification is requested.

```sh
python tools/m3-local-receiver/receive.py \
  --adapter-checkout /path/to/your/adapter-checkout \
  --adapter-rev <exact-clean-40-hex-commit> \
  --output /path/to/new-output
```

Verify RECEIPT.json and both VSIX files. Install the desired extension
explicitly using VS Code's Install from VSIX command. Set the extension's
User Settings to the native executable built from your Codex checkout (or
a separately installed Claude Code CLI) and the trusted local CPU owner
checkout at its exact revision. The receiver never starts either executable.
The independent package IDs are synexia-labs.m3-codex-local and
synexia-labs.m3-claude-local. No original vendor settings or CodexPro are
modified. The portable CPU pack is also emitted.

Source admission is limited to tracked recipe inputs, extracted into a
temporary directory; exact package identity and CPU manifest hashes are
checked. Trust the selected adapter revision before executing it. The
receiver output is candidate-only; it does not verify the semantic behavior
of the private adapter, the actual IDE host or local inference. Failure may
leave a new partial output directory without RECEIPT.json: review the error,
do not reuse that directory, and prepare a new one.

Run the isolated receiver unit tests with:

```sh
python -m unittest discover -s tools/m3-local-receiver -p 'test_*.py' -v
```

## Portable CPU pack compatibility

The receiver recognizes the original five-file CPU pack and the extended
seven-file pack. The latter adds `m3_cycle.py` and `m3_batch.py` together.
The registry must map `cpuCycle` to `cpu-cycle` and `cpuBatch` to `cpu-batch`.
Both clients must declare those commands in their own namespaces. Additional
namespaced commands remain compatible. The queue profile requires a separate
activity bar identity and a distinct nonempty SVG in each client.

Before copying any output, the receiver checks all embedded CPU files against
the portable manifest. Missing files, half-upgraded packs, changed bytes,
duplicate archive entries and inconsistent queue commands stop the build.
The original pack yields eight artifact hashes in RECEIPT.json. The queue
pack yields ten. The receipt covers packaging only. It does not certify
the operation of an IDE or any model.
