# ChatGPT ↔ ComfyUI Bridge

![ChatGPT and ComfyUI Bridge](docs/bridge-banner.svg)

**Your imagination. Your hardware. Your AI.**

Use a workflow from your own ComfyUI installation in an MCP client. Keep ComfyUI on your Windows PC. Choose the workflow and its prompt field once in Setup, then ask for images in a conversation.

> Release candidate. See [compatibility and test results](docs/VALIDATION.md) for the Windows, Chat, Work, and Codex checks.

## What you can do

1. Use your own ComfyUI workflows and models. Keep the workflows, models, and custom nodes you already have. Bridge Setup guides you through selecting the prompt input and image outputs.
Generate images directly from ChatGPT. Request images in ChatGPT Chat, ChatGPT Work, or local Codex. Your Windows PC runs the generation through your own ComfyUI installation.
2. Generate from your phone, too. Use the ChatGPT mobile app on Android or iPhone, where the connected bridge is available, to request images while your Windows PC does the rendering. No ComfyUI installation or GPU is needed on your phone.
3. Keep multiple generations organised. Each render receives a unique job ID, allowing you to track separate requests, check their progress, and retrieve completed images. Retrieved originals are saved with SHA-256 verification.
4. View your images inside ChatGPT. See generated results directly in the conversation using the built-in image viewer, whether you're using a supported desktop, web, or mobile client. Your original images remain accessible on your PC.

Generate on your PC. Create from your phone.

## Get started

1. Start your existing ComfyUI installation. Open a workflow that already generates an image, then choose **Workflow → Export (API)**. Save the JSON file.
2. Install [Python 3.12 for Windows x64](https://www.python.org/downloads/windows/) with the **Python launcher** and **Tcl/Tk**. Skip this if you have it.
3. Download the Windows ZIP from [Releases](https://github.com/Lukshys/chatgpt-comfyui-bridge/releases). Extract it and run **Install.cmd** as your normal Windows user. Use **Browse for workflow** in Setup. Pick the text field and each **Save Image** output you want. Select **Validate and save**.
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

MCP is the protocol a conversation uses to ask the bridge to run a tool. The bridge changes mapped inputs in a copy of your workflow. ComfyUI renders and saves the images. The job ID lets the client retrieve an image even after the bridge reconnects.

![An original color card displayed by the bridge inside ChatGPT](docs/chat-image-result2.png)

### First request

> Use ComfyUI Bridge to generate a realistic photograph of a red apple in soft natural daylight. Wait for the generation to complete, then retrieve image 1 and display it in ChatGPT.

### Separate images

> Use ComfyUI Bridge to submit two separate generations. Make one image of a red bicycle beside a brick wall, and a second image of a yellow bicycle on a tree-lined path. Keep both generation IDs and retrieve image 1 from each completed job.

The bridge uses one queue for its clients and caps the combined active queue at three during admission. A retry key refers to the same request. Keep it after a connection loss. If the conversation shows one image card, ask for the other job by ID in a follow-up.

## Requirements and boundaries

- Windows x64, Python 3.12, a local running ComfyUI installation, and a workflow with a literal text input and standard **Save Image** nodes. Keep your existing model files and custom nodes in ComfyUI.
- For ChatGPT, your account and workspace must allow private custom MCP plugins and have access to [Secure MCP Tunnel](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). This bridge has no internet-facing ComfyUI port.
- The bridge makes local ComfyUI calls. The official companion's Platform key authorizes the tunnel. The bridge makes no paid OpenAI inference calls. ChatGPT or Codex access, usage limits, and any third-party nodes in your workflow are separate.
- Import a graph only if you trust its author and nodes. It runs with the permissions of your ComfyUI process. See [security](SECURITY.md) for the full boundary.

## Project status

The bridge is released under the [MIT licence](LICENSE). See the [changelog](CHANGELOG.md), [contribution guide](CONTRIBUTING.md), [third-party notices](THIRD-PARTY.md), and [funding setup](docs/FUNDING.md).

## Support the project

You can help with a bug report, a workflow compatibility example, or an optional tip. The bridge is fully usable without donations. [Ko-fi](https://ko-fi.com/lukshys) · [Buy Me a Coffee](https://buymeacoffee.com/lukshys)
