# Synexia Switchyard for Codex — standalone local IDE integration (candidate review)

This integration branch pins the independently owned adapter in a Git submodule. It does not modify the official extension, provider CLI runtime, upstream default branch, license, or CodexPro. Access to the private adapter repository is required; the public fork does not redistribute its source or private implementation documents. This is an opt-in review integration, not runtime qualification or release promotion.

## Build and install locally

```sh
git submodule update --init synexia/local-agents
python synexia/local-agents/tools/materialize.py
code --install-extension synexia/local-agents/dist/m3-codex-local-0.4.2.vsix
````

Identity: `synexia-labs.m3-codex-local`; settings and commands: `synexiaM3Codex.*`. The adapter has original icon assets and isolated local state. Configure the trusted native Codex CLI (including a locally source-built CLI) path, pinned clean Synexia checkout, and explicit loopback Ollama origin (default `http://127.0.0.1:11434`) in VS Code User Settings. Open a trusted local workspace and select the extension's CPU tool picker or local launch. The CPU package uses existing canonical MOP/CPULLM/LDD owners; no arbitrary shell, auto-pull or automatic fallback is provided by the adapter. The installed provider CLI itself is not a strict offline sandbox.

The pinned candidate passed local syntax, Node and Python automated tests. Actual desktop coexistence, actual provider agent execution and live Ollama inference on the target workstation remain separate release gates. Do not merge or publish as a qualified extension until those receipts pass.
