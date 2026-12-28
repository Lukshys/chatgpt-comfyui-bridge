# FAQ and troubleshooting

| What you see | What to check |
| --- | --- |
| ComfyUI did not respond | Start ComfyUI and open its local web page. Use the port from that page with `127.0.0.1` in Setup. Check that the bridge runs on the same PC. |
| API export required | Open the normal workflow in ComfyUI and export the API form from the Workflow menu. Setup cannot reconstruct an editor graph, plugins, or subgraphs from a visual save. |
| A prompt or model mapping is unclear | Label the text nodes in ComfyUI, inspect which one controls the picture, and export again. Choose the matching ID and field in Setup. |
| The graph failed locally | Open the original in ComfyUI and run it there. Check the model, custom nodes, dimensions and available GPU memory. The bridge only changes the mapped inputs. |
| Tunnel permission or readiness failure | Check the current Platform organization, workspace association, runtime access, and the official client's executable. Keep outbound HTTPS to OpenAI available. |
| ChatGPT does not list a custom plugin | Check that your workspace permits it and that you created and installed it in the same workspace. Start the tunnel before refreshing tools. |
| Queue is full | Wait until the entire request fits within three active jobs. Use the matching ID to monitor it. Cancel a job only while it is queued. |
| The submission outcome is unconfirmed | Ask for the same ID after checking that ComfyUI is running. An ambiguous submission is never automatically sent a second time. If the backend lost both queue and history, inspect the local ComfyUI output before deciding whether to create a new job. For a fresh isolated bridge profile after reviewing old jobs, see below. |
| Image is shown as a small preview | Setup → Connect → Open saved originals. The bridge saves the original with a job-based filename and returns its SHA-256. |
| The conversation shows one image card | Check that the jobs have different IDs. Ask for `get_image` for the other ID in a follow-up. Every retrieved original is saved locally. |
| ChatGPT reports a hash but shows no image | With the tunnel running, use **Settings → Plugins → ComfyUI Bridge → Refresh tools**. Retrieve the job again. If that client still shows text alone, open the original from Bridge Setup. |
| Image failed validation | The initial version accepts original PNG, JPEG and WebP under 28 MiB and 16 megapixels. It collects only standard Save Image outputs with the reserved job prefix. Keep your work available through the ComfyUI output directory. |

## How do I retry a group?

Pass the original ordered `prompts` list and the same top-level `retry_key` to `generate_images`. The bridge returns the existing IDs and checks their status. It does not resubmit a failed or unconfirmed job. For a new attempt after checking the original, submit only the prompt you want to render again with a new key.

## What is local?

The workflow snapshot and job metadata are in your Windows profile. The original graph you exported in ComfyUI is separate. ComfyUI saves files under `comfy-chat-bridge` in its normal output folder. Images retrieved through the bridge also appear in its saved-originals folder. Personal ChatGPT or Codex conversations can receive prompts, preview images and originals through the connection.

## Can I use multiple models or enhancement nodes?

You can switch to a workflow you own in Setup. The bridge injects literal inputs. It does not install models or supply an enhancer. A configured checkpoint or graph dependency must already exist in your ComfyUI. The bundled diffusion graph is for reading the format and has a placeholder checkpoint. Export a working workflow from your own ComfyUI for normal use. Do not enable third-party nodes that send information to the internet unless that is intentional.

## How do I recover an old job after a restart?

Keep its generation ID. The bridge profile persists the mapping to the ComfyUI job. It can read the result after restarting the bridge as long as ComfyUI still holds the history, or if the completed result was already saved by the bridge. Resetting ComfyUI may erase in-memory history. Browse its output folder by job ID for remaining originals.

An uncertain reservation remains counted against the local queue cap until the bridge can resolve it. This is intentional. After stopping the bridge and confirming old jobs are no longer active, you can use a new profile without deleting anything. Ask a technical helper to launch the installed `bridge.py setup --data <new-profile-directory>`. Save a new workflow selection. Keep the former profile for reference and review its originals.

## Where can I get support?

Describe your Windows, bridge, Python and ComfyUI versions, the client surface, the channel used, and the exact short error text. Use a small generic workflow to reproduce the issue. Leave out personal prompts, usernames, paths, tunnel IDs, job databases and credentials. See [SECURITY.md](../SECURITY.md) for private vulnerability reporting.
