# Security policy

This software runs one owner-selected workflow through a local ComfyUI service. It does not listen for public HTTP requests. A local client launches it over stdio, and the official Secure MCP Tunnel provides private remote transport with OpenAI account, organization and workspace access controls. The tunnel control plane runtime key is stored in Windows Credential Manager and passed only to the companion's process, never printed or put in a profile file. Treat access to the Windows account and its processes as trusted. Profile files and saved originals inherit filesystem permissions. Keep them inside your user profile.

## Boundaries

- The Comfy endpoint is literal IPv4 loopback, with bounded requests and no redirects or proxies. A remote caller cannot choose the endpoint, supply an API graph, specify an output path, read a file by path or install a node.
- Input names and outputs are mapped locally from an API export. The bridge submits the dependencies of the selected outputs and assigns an output prefix bound to each job. It only retrieves matching references from the selected completed job. It limits prompt, image, queue and original sizes.
- A local ComfyUI custom node is executable Python and can have side effects, make network calls or reinterpret prompts. The bridge cannot sandbox it. Use only trusted workflows and nodes. Prefer ComfyUI's account or process isolation and keep it loopback-only.
- Anyone given access to this private connection can use the selected workflow through its tools. This release is intended for a single owner or trusted collaborators within one permission boundary. It does not implement tenant-level job isolation, OAuth or a public HTTP listener.
- The client can send prompts and receive image bytes. The private transport protects network access. It does not make content invisible to the client or to its policies and logging.
- The optional image card loads a fixed, packaged layout. It displays bounded image bytes from the tool response and requests no external network access. It accepts PNG, JPEG and WebP. Code and markup from prompts or image metadata are never executed by the card.
- Uncertain submissions stay reserved until state is reconciled. The queue cap limits bridge admissions, while direct users of ComfyUI can still fill the shared queue outside the bridge. Cancel affects the exact queued job only.
- ComfyUI adds its usual metadata to PNGs. Original delivery preserves those bytes, including graph and prompt metadata. Review outputs before sharing them. The inline JPEG preview generated for large originals has no copied PNG metadata.

## Report a vulnerability

Use the repository's private **Report a vulnerability** form once enabled by its owner. If it is unavailable, contact the maintainer privately before sharing technical details. Include versions, an impact description, and a minimal reproduction with synthetic data. Do not include secrets, private endpoints or a real personal graph. Candidate builds do not have a published support SLA.
