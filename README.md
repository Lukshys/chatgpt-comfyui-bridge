# ChatGPT ↔ ComfyUI Bridge

**Your imagination. Your hardware. Your AI.**

Use a workflow from your own ComfyUI installation in an MCP client. Keep ComfyUI on your Windows PC. Choose the workflow and its prompt field once in Setup, then ask for images in a conversation.

> Release candidate. The Windows installer and local MCP protocol have been exercised against a disposable ComfyUI instance. See [compatibility and test results](docs/VALIDATION.md) before connecting a client.

## Get started

1. Start your existing ComfyUI installation. Open a workflow that already generates an image, then choose **Workflow → Export (API)**. Save the JSON file.
2. Install [Python 3.12 for Windows x64](https://www.python.org/downloads/windows/) with the **Python launcher** and **Tcl/Tk**. Skip this if you have it.
3. Extract the bridge ZIP and run **Install.cmd** as your normal Windows user. Use **Browse for workflow** in Setup. Pick the text field and each **Save Image** output you want. Select **Validate and save**.
4. Pick your client. For ChatGPT, set up your [private Secure MCP Tunnel](docs/CONNECT.md#chatgpt-chat) first. For local Codex, use **Copy Codex command** in Setup.
5. Ask your client to use **ComfyUI Bridge** to generate one image. Keep the generation ID. Ask for status and retrieve the original when it completes.

[Illustrated install guide](docs/INSTALL.md) · [Chat, Work and Codex connection guide](docs/CONNECT.md) · [FAQ and troubleshooting](docs/HELP.md)

## How it works

```mermaid
flowchart LR
    Chat["ChatGPT Chat or Work"] --> Tunnel["Private Secure MCP Tunnel"]
    Tunnel --> Server["Bridge on your Windows PC"]
    Codex["Local Codex"] --> Server
    Server --> Comfy["ComfyUI on 127.0.0.1"]
    Comfy --> Save["ComfyUI output folder"]
    Server --> Originals["Bridge originals folder"]
```

The bridge changes mapped inputs in a copy of the graph. ComfyUI runs the graph and saves images. Clients retain a unique job ID even if they disconnect between submission and retrieval. The finished image is returned inline when it fits. Setup can open the saved original when the client receives a smaller preview.

### First request

> Use the ComfyUI Bridge to make a photograph of a plain ceramic bowl on blue linen in soft daylight. Check the job until it completes, then retrieve image 1. Tell me the generation ID.

### Separate images

> Use ComfyUI Bridge to submit two separate generations. Make one image of a red bicycle beside a brick wall, and a second image of a yellow bicycle on a tree-lined path. Keep both generation IDs and retrieve image 1 from each completed job.

The bridge uses one queue for its clients and caps the combined active queue at three during admission. A retry key refers to the same request. Keep it after a connection loss. An original saved on disk can be recalled without rerendering.

## Requirements and boundaries

- Windows x64, Python 3.12, a local running ComfyUI installation, and a workflow with a literal text input and standard **Save Image** nodes. Keep your existing model files and custom nodes in ComfyUI.
- For ChatGPT, your account and workspace must allow private custom MCP plugins and have access to [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). This bridge has no internet-facing ComfyUI port.
- The bridge makes local ComfyUI calls. The official companion's Platform key authorizes the tunnel. The bridge makes no paid OpenAI inference calls. ChatGPT or Codex access, usage limits, and any third-party nodes in your workflow are separate.
- Import a graph only if you trust its author and nodes. It runs with the permissions of your ComfyUI process. See [security](SECURITY.md) for the full boundary.

## Project status

See [the changelog](CHANGELOG.md), [contribution guide](CONTRIBUTING.md), [third-party notices](THIRD-PARTY.md), [licence proposal](LICENSE-PROPOSAL.md), and [funding setup](docs/FUNDING.md). Distribution terms are pending owner approval for this candidate.
