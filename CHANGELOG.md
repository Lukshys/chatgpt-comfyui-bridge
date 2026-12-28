# Changelog

## 0.1.0rc2

- Added `generate_images` for one to three ordered prompts with individual generation IDs and a shared retry key.
- Reserve all requested slots in one transaction. Reject the whole request when capacity is insufficient or queue data is invalid.
- Added retry, concurrency, capacity and validation tests. The stdio smoke test now checks three originals across a reconnect.
- Replaced account-specific setup screenshots with generic illustrations.

## 0.1.0rc1

- Local ComfyUI bridge with an owner-mapped API-format workflow and preserved original JSON.
- Pending and completed jobs persist across bridge restarts. Includes independent generation IDs, scoped queue cancellation, and original image hashes.
- Windows per-user installer, visual setup, private tunnel configuration with Windows Credential Manager, and a local Codex command.
- Beginner guides, test fixture, CI and security and release documentation.
- ChatGPT image card with the generation ID and original hash. Standard MCP clients continue to receive native image content.
- Setup detects standard ComfyUI ports and shows the Tunnel ID used to connect ChatGPT. Both verified optional support destinations are configured.
