# Validation and compatibility

## Version 0.1.0rc2

The Windows Python 3.12 suite passed 13 tests. A disposable ComfyUI 0.47.3 CPU fixture received three independent prompts over MCP stdio. A second client replayed the request with the same key and received the same three IDs. All three originals matched their MCP and image card bytes and SHA-256 hashes. Targeted cancellation passed while another job completed.

The hosted checks below describe the earlier release. The new tool has been tested locally over stdio.

## Version 0.1.0rc1

| Check | Status |
| --- | --- |
| Windows x64, Python 3.12 per-user installation | Passed in a clean bridge profile using a new virtual environment and hash-verified wheels. The test used an existing Windows host and exercised installation without administrator privileges. |
| Visual workflow setup | Passed with a disposable API workflow, explicit prompt, seed and Save Image mappings, and dependency checks. The Setup test exercised the real callback using a supplied file selection. The export's bytes were preserved. |
| MCP and ComfyUI | Passed on ComfyUI 0.47.3 with a CPU color-card test graph and standard Save Image. Two separately submitted jobs produced distinct PNGs and IDs. The second MCP process retrieved each exact original. The image card resource returned the same bytes as native MCP image content. |
| Queue cancellation and outage | Passed in the disposable instance. A queued job was cancelled by its ID while a different running job completed. Stopping ComfyUI produced a clear service-unavailable message. Starting it again allowed new requests. |
| Credential storage and tunnel profile | Windows Credential Manager saved, read and removed a synthetic key. The official Windows tunnel client 0.0.21 accepted import of the generated profile. The key was absent from the profile. |
| Codex on the same PC | Passed in a prompt-driven ephemeral CLI session. Codex selected the MCP tools for submission, polling and retrieval. The native image matched the saved PNG. Local app-server MCP integration also passed. IDE extension UI coverage is pending. |
| ChatGPT Chat | Passed in ordinary Chat on the web. The private test plugin discovered tools and displayed two separate original image cards across turns. The generation IDs and hashes matched the local ComfyUI originals. |
| ChatGPT Work | Passed on the web using the same private test plugin. A Work task rendered, polled and displayed an original image card. The generation ID and hash matched the local ComfyUI original. |
| Hosted tunnel recovery | Passed after stopping the initial disposable tunnel, starting a fresh runtime for the same private tunnel, and refreshing the installed plugin's tools. Both web modes successfully ran generations after the reconnect. |
| Hosted Codex | Pending. Requires a compatible hosted Codex surface and an authorized private connection. Local stdio cannot run from a hosted machine. |
| CUDA diffusion | Passed on a disposable RTX 5060 Ti worker with a separately downloaded public Stable Diffusion 1.5 FP16 checkpoint, a generic API workflow and standard Save Image. It returned a byte-exact 384 × 384 PNG. Wider third-party workflow and hardware coverage is pending. |

ComfyUI can lose its queue and history after a backend restart. The bridge keeps its own job IDs and originals that have already been retrieved. An uncertain job is held for reconciliation without automatically creating a duplicate. Cancellation is limited to a job that is still queued. See [help](HELP.md) for recovery and supported formats.

ChatGPT can show one image card from a multi-call response. Retrieve another job by its ID in a separate turn when needed. The private tunnel itself is accessed through a supported OpenAI product. Direct access to the presumed raw MCP URL was unavailable in testing. Local Codex uses its stdio configuration.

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

The first command records generation IDs, original hashes, observed states and queue cancellation. The setup test uses the installed program. For hosted acceptance, follow the [client guide](CONNECT.md). In each authorized client, discover all five tools, submit one job, poll until it completes and retrieve the correct original. Submit three prompts using `generate_images` and verify each returned image against its local SHA-256. Confirm that an unassociated workspace cannot use the private connection before widening access.
