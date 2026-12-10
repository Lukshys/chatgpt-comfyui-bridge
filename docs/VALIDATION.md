# Validation and compatibility

| Check | Status |
| --- | --- |
| Windows x64, Python 3.12 per-user installation | Passed in a clean bridge profile using a new virtual environment and hash-verified wheels. The test used an existing Windows host and exercised installation without administrator privileges. |
| Visual workflow setup | Passed with a disposable API workflow, explicit prompt, seed and Save Image mappings, and dependency checks. The Setup test exercised the real callback using a supplied file selection. The export's bytes were preserved. |
| MCP and ComfyUI | Passed on ComfyUI 0.47.3 with a CPU color-card test graph and standard Save Image. Two separately submitted jobs produced distinct PNG bytes and distinct job IDs. The second MCP process retrieved each exact original. |
| Queue cancellation and outage | Passed in the disposable instance. A queued job was cancelled by its ID while a different running job completed. Stopping ComfyUI produced a clear service-unavailable message. Starting it again allowed new requests. |
| Credential storage and tunnel profile | Windows Credential Manager saved, read and removed a synthetic key. The official Windows tunnel client 0.0.21 accepted import of the generated profile. The key was absent from the profile. |
| Codex on the same PC | Passed via the local Codex app-server MCP tool interface. A temporary thread submitted and polled a real job, then retrieved the original with a matching SHA-256. No model turn was needed. Prompt-driven Codex UI and IDE extension acceptance are pending. |
| ChatGPT Chat and Work | Pending. A scoped runtime key, approved private tunnel, and workspace with custom MCP plugin access are required to test creation, discovery, authorization and image display in each surface. Setup instructions follow the current official guides. The connection drawing is an illustration. |
| Hosted Codex | Pending. Requires a compatible hosted Codex surface and an authorized private connection. Local stdio cannot run from a hosted machine. |
| Workflow coverage | The CPU test validates actual ComfyUI graph execution and output delivery. Diffusion-model tests, wide third-party node compatibility and GPU performance are outside these results. |

ComfyUI can lose its queue and history after a backend restart. The bridge keeps its own job IDs and originals that have already been retrieved. An uncertain job is held for reconciliation without automatically creating a duplicate. Cancellation is limited to a job that is still queued. See [help](HELP.md) for recovery and supported formats.

## Repeat the checks

In a Windows x64 Python 3.12 environment with the bridge's pinned dependencies, run:

```powershell
python -m pip check
python -m unittest discover -v
```

For an integration run, launch a disposable copy of ComfyUI on loopback port 18388 with its own base directory. Copy `tests/comfy_fixture.py` into that instance's `custom_nodes/bridge_test_fixture/__init__.py` and allow that test node on the disposable instance. Keep personal or shared deployments separate. Run these commands from the repository root:

```powershell
python -m tests.smoke_stdio --port 18388 --check-cancel --output .\smoke.json
python -m tests.setup_smoke --port 18388 --installed-app '<temporary-bridge-profile>\app'
```

The first command records generation IDs, original hashes, observed states and queue cancellation. The setup test uses the installed program. For hosted acceptance, follow the [client guide](CONNECT.md). In each authorized client, discover all four tools, submit one job, poll until it completes and retrieve the correct original. Submit two separate jobs and verify each returned image against its local SHA-256. Confirm that an unassociated workspace cannot use the private connection before widening access.
