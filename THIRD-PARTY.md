# Third-party software

The source ZIP contains bridge code, original documentation and setup visuals. The installer downloads the pinned Python wheels separately from PyPI. It does not bundle Python, ComfyUI, the tunnel companion, model weights, custom nodes, third-party workflows, or third-party binaries. Follow each provider's terms if you install those components.

The table records the licence declarations in the Windows CPython 3.12 wheels from `requirements-win312.lock`. Package names and versions are pinned there. Consult the notices and any component-level licences in the wheel or upstream project before separately redistributing it.

| Declaration | Packages |
| --- | --- |
| MIT | annotated-types, anyio, attrs, h11, httpx-sse, jsonschema, jsonschema-specifications, mcp, pydantic, pydantic_core, pydantic-settings, PyJWT, referencing, rpds-py, typing-inspection |
| BSD-3-Clause | click, httpcore, httpx, idna, pycparser, python-dotenv, sse-starlette, starlette, uvicorn |
| Apache-2.0 | python-multipart |
| Apache-2.0 OR BSD-3-Clause | cryptography |
| MIT-0 | cffi |
| MIT-CMU | Pillow |
| MPL-2.0 | certifi (licence classifier) |
| Python Software Foundation License | pywin32 (licence classifier) |
| PSF-2.0 | typing_extensions |

ComfyUI executes files and models obtained by the owner separately. The bridge does not impose a licence on those files or the resulting images. Review the licence for your chosen workflow, model and custom nodes before sharing either those files or their outputs.
