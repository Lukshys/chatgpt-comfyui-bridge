# Install ComfyUI Bridge on Windows

## Before opening the installer

You need Windows x64, [Python 3.12 for Windows x64](https://www.python.org/downloads/windows/) with the launcher and Tcl/Tk options, and a working local ComfyUI. Python manages the bridge's own small runtime. Generation uses the ComfyUI hardware and model you already use. Run a small image in ComfyUI first to make sure the workflow itself works.

## Step 1. Export the workflow

In ComfyUI, open the workflow and choose **Workflow → Export (API)**. In some versions the command is available through the workflow menu and requires the developer options setting. An editor save contains a visual node layout. An API export contains the inputs the server can execute. If Setup says the editor file is unsupported, export again from ComfyUI. The bridge preserves your selected JSON byte for byte. [ComfyUI server reference](https://docs.comfy.org/development/comfyui-server/comms_routes).

## Step 2. Run the installer

Extract the entire ZIP into a folder. Open that folder and double-click **Install.cmd**. The installer checks Python, creates a private environment in your Windows profile, validates dependency hashes, and opens **ComfyUI Bridge Setup**. A normal Windows account is sufficient. The installer downloads dependency wheels from PyPI. Keep the extracted folder for repairs.

## Step 3. Map the workflow

1. Start ComfyUI. Select **Find local ComfyUI** to try the standard Desktop and portable ports, 8000 and 8188. For a different port, look at the local address in your ComfyUI browser and enter it in Setup as `http://127.0.0.1:PORT`. Select **Check ComfyUI** to confirm the address. Setup connects to the running installation without needing its program directory.
2. Use **Browse for workflow** and select the API export.
3. For **Image prompt**, choose the node and field you want the chat message to control. When the workflow has positive and negative text inputs, select the incoming prompt on the positive input. Use your node names from the ComfyUI canvas to resolve ties.
4. For **Save Image outputs**, select the output that holds your finished image. Ctrl+click to select additional outputs. Preview nodes are temporary and unsupported.
5. Leave optional inputs at **Keep workflow setting** unless you want the client to change them. If you map Seed, each generation without an explicit seed uses a new seed. Width and height overrides must be multiples of eight. A mapped batch size supports one to four.
6. Review and trust your workflow and installed nodes, then select **Validate and save**. A missing node or model must be installed or replaced in ComfyUI before you use it with the bridge.

![Illustrated setup steps](workflow-guide.svg)

![Bridge Setup with a generic sample workflow and explicit input and output mappings](setup-window.png)

The screenshot shows a disposable ComfyUI instance with a test port. Use the address of your running instance.

## Step 4. Connect a client

Switch to **Connect** for the local Codex command, or use the **Private tunnel** tab to prepare a ChatGPT connection. Follow the complete [client setup guide](CONNECT.md).

## Repair or make a change

Close the wizard, tunnel and any Codex sessions using the bridge. Run **Install.cmd** again from the extracted release to refresh the program files and reinstall the pinned dependencies. Open **ComfyUI Bridge Setup** from the Start menu. Import or remap a workflow there. Close and restart the tunnel after changing its settings. You can rotate the runtime key by pasting a replacement into Setup and saving the connection.

## Uninstall

Close the wizard, tunnel and sessions using it. Run **Uninstall.cmd** from the extracted ZIP and type `REMOVE` at the prompt. This removes the bridge program directory, its own Start menu shortcut, and its saved Windows credential. It keeps your workflow snapshots, bridge job history and saved originals. Your own ComfyUI files, models and images stay where they are. Disable or remove the custom MCP plugin in ChatGPT, revoke the tunnel runtime key in Platform when appropriate, and use `codex mcp remove comfyui-bridge` if you registered the local Codex server.
