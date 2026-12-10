# Connect ChatGPT Chat, ChatGPT Work, or Codex

Check [validation status](VALIDATION.md) before relying on a client in production. All three routes use the same bridge and ComfyUI workflow.

## ChatGPT Chat

### Set up the private tunnel

1. Sign in to [ChatGPT](https://chatgpt.com/) with your existing personal login and switch to the workspace you intend to use.
2. Open [OpenAI Platform Tunnels](https://platform.openai.com/settings/organization/tunnels) using the intended login. Select your Platform organization. A Platform project is where credentials may be managed. Your ChatGPT workspace is where you enable the plugin. Check both rather than assuming they are the same.
3. Create a private Secure MCP Tunnel and include the ChatGPT workspace in its associations. If the page is unavailable, ask your Platform admin for tunnel access. Tunnels **Read + Manage** allows creation. The operator and runtime credential need **Read + Use**. The account and its workspace also need permission for private custom MCP plugins.
4. In [Platform → Runtime API keys](https://platform.openai.com/settings/organization/api-keys), create a restricted runtime key in the intended organization. Use **Tunnels Read + Use** and verify the association and permissions before leaving Platform. Paste the key directly into Setup's masked field. See the [official tunnel onboarding guide](https://github.com/openai/tunnel-client/blob/master/docs/onboarding.md) and the [permission reference](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels#permissions-and-access).
5. Download the Windows companion from the [official tunnel-client releases](https://github.com/openai/tunnel-client/releases/latest). Extract it into a folder you control and keep companion files together. Use verified release checksums when provided. Nothing from this download needs to be installed as a service.
6. Open **ComfyUI Bridge Setup → Private tunnel**. Browse to **tunnel-client.exe**, paste your **Tunnel ID**, then paste the **Runtime key** in its masked field. Select **Save connection** and **Start private tunnel**. The key is saved in Windows Credential Manager. Wait for **Private tunnel ready**. Keep this window and ComfyUI open.

### Add the connection and generate your first image

![Illustration of the ChatGPT connection flow](connect-guide.svg)

1. On the ChatGPT web app, open [Plugins](https://chatgpt.com/#settings/Connectors) in the same workspace. Select **+** and **Add custom MCP server**.
2. Name the connection **ComfyUI Bridge**. Set **Connection** to **Tunnel**. Select your associated tunnel or paste the exact **Tunnel ID** from Setup. In Setup, **Connect → Show and copy hosted MCP URL** displays the corresponding OpenAI-managed transport URL for reference. For ChatGPT, use the ID in the **Tunnel** field.
3. For this single-owner stdio setup, choose **No authentication** in the app's optional upstream authentication field. The private tunnel itself uses the scoped Platform runtime key and OpenAI's workspace and organization access controls. Use the tunnel only in a context restricted to people you trust with full use of this workflow. If your workspace requires additional OAuth, ask its admin. This bridge does not implement independent OAuth.
4. Review the warning, confirm that you trust this server, and choose **Create as a plugin**. Install the new private plugin. If it was created in the wrong workspace, return to the correct workspace and check the tunnel association before retrying.
5. Open a new Chat, enter **@**, and select your **ComfyUI Bridge** plugin. Confirm that the plugin has tools named `generate_image`, `generation_status`, `get_image` and `cancel_generation`. If the tool list is missing, keep the tunnel running and use the plugin's refresh action.
6. Ask it to generate an image and wait for a generation ID. Ask it to check status and call `get_image` for image 1. Approve the generation action if ChatGPT prompts you. When a large original is shown as a preview, open the full original from Setup on your PC.

If the **+** action or **Tunnel** option is missing, your client or workspace may lack access or have restrictions such as Lockdown. The supported alternative is local Codex. Do not expose ComfyUI to get around this restriction. The labels above come from the [current ChatGPT custom MCP guide](https://developers.openai.com/api/docs/guides/custom-mcp-server) and [Secure MCP Tunnel guide](https://developers.openai.com/api/docs/guides/secure-mcp-tunnels). The diagram is an illustration.

## ChatGPT Work

Create and install the same private plugin on the web using the steps above. Open Work in the same workspace. Start a new task and select the installed plugin using **@**. Ask it to generate one image, poll using its original job ID, and retrieve the result. If the plugin is unavailable in Work, review workspace settings and confirm it is enabled for that conversation. Hosted Work needs the private tunnel. The bridge's local Windows files are accessible only on the PC.

Acceptance means a Work conversation actually invoked the plugin and rendered or returned a result. Successful Chat setup alone does not establish Work compatibility. See [ChatGPT plugins](https://learn.chatgpt.com/docs/plugins) and [Work setup](https://learn.chatgpt.com/docs/get-started-with-work).

## Codex

Use Codex on the same PC for a local connection. Finish and save the workflow in Setup. On the **Connect** tab, use **Copy Codex command**. Paste the generated command into PowerShell on a PC with the Codex CLI. It registers a local stdio command with an absolute path to the installed bridge. Start a new session and use `/mcp` to check that **comfyui-bridge** is listed. Ask Codex to generate a picture and retrieve its result. A tunnel key is unnecessary for local stdio. [Codex MCP instructions](https://learn.chatgpt.com/docs/extend/mcp?surface=cli).

For the IDE extension, use its MCP server settings and add a **STDIO** server with the command and arguments after the `--` in the copied command. Restart the extension. A hosted Codex session cannot start your Windows executable. Hosted acceptance requires a surface that supports the same private connection and has access to the associated tunnel. See the [OpenAI tunnel-client transport overview](https://github.com/openai/tunnel-client#secure-mcp-tunnel-client) and check [validation status](VALIDATION.md).

## Tool shapes

| Tool | What you give it | What comes back |
| --- | --- | --- |
| `generate_image` | Prompt and optional mapped image settings. Use the same retry key after an uncertain response. | Generation ID, retry key, and queue state. |
| `generation_status` | Generation ID. | A current state and, when completed, the number of images. |
| `get_image` | Generation ID and optional one-based image number. | Native image content where supported, original filename and SHA-256. |
| `cancel_generation` | Generation ID. | Cancellation result for that job if it was still queued. |
