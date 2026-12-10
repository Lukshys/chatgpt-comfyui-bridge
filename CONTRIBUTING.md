# Contributing

Keep the bridge usable from a fresh Windows profile. Use synthetic prompts, a temporary state directory and a disposable loopback ComfyUI. Do not check in model files, tools downloaded as binaries, images from private workflows, credentials or local diagnostics.

On Windows x64 with Python 3.12, create a virtual environment and install the exact wheels in `requirements-win312.lock` with `pip install --require-hashes --only-binary=:all:`. Run `python -m unittest discover -v`. See [validation](docs/VALIDATION.md) for the optional disposable ComfyUI test. Add tests for endpoint, mapping, output and cancellation behavior before changing those boundaries.

Open an issue for compatibility questions using a minimal generic workflow. Use [the private disclosure process](SECURITY.md) for security issues.

## Prepare a source release

Review the committed files and entire Git history for secrets and private data. Run the Windows checks and the disposable integration test. From a clean checkout, run `python scripts/package.py <existing-output-directory>` with a destination outside the repository. The script archives the reviewed commit, verifies every file against Git, and writes a SHA-256 manifest. Test the extracted ZIP before publishing it. An approved licence belongs in the root of the repository before public distribution.
