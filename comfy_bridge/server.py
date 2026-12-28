"""MCP tools over stdio. There is no public bridge HTTP listener."""

import asyncio
import base64
import json
import logging
import os
from pathlib import Path
import sqlite3
from typing import Annotated, Any

from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.exceptions import ToolError
from mcp.types import CallToolResult, ImageContent, TextContent, ToolAnnotations
from pydantic import Field

from .config import BridgeError, read_settings
from .jobs import Bridge, LIMIT


IMAGE_VIEW = "ui://comfyui-bridge/image-result-v1.html"
IMAGE_VIEW_LIMIT = 3 * 1024 * 1024


def make_server(root):
    server = FastMCP("ComfyUI Bridge", log_level="ERROR", instructions=(
        "Use generate_images for up to three independent prompts in one call. "
        "Generate images on the owner's ComfyUI. Generation returns a job ID before images are ready. "
        "Poll generation_status using that same ID. Read each completed image by job ID and one-based "
        "image index. Keep separate generations as separate IDs. Never report queued work as finished."
    ))
    operations = asyncio.Semaphore(4)

    @server.resource(IMAGE_VIEW, mime_type="text/html;profile=mcp-app", meta={
        "ui": {"csp": {"connectDomains": [], "resourceDomains": []}},
    })
    def image_view() -> str:
        return Path(__file__).with_name("image-result.html").read_text(encoding="utf-8")

    def invoke(operation, *args):
        try:
            settings, graph = read_settings(root)
            return getattr(Bridge(root, settings, graph), operation)(*args)
        except BridgeError as error:
            raise ToolError(str(error)) from None
        except (OSError, sqlite3.Error, ValueError, TypeError, KeyError):
            raise ToolError("The local bridge could not read its state. Open Setup and check ComfyUI.") from None

    async def call(operation, *args):
        async with operations:
            return await asyncio.to_thread(invoke, operation, *args)

    @server.tool(annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False))
    async def generate_image(
        prompt: Annotated[str, Field(min_length=1, max_length=4000)],
        negative_prompt: Annotated[str | None, Field(max_length=4000)] = None,
        seed: Annotated[int | None, Field(ge=0, le=2**63 - 1, strict=True)] = None,
        width: Annotated[int | None, Field(ge=64, le=2048, strict=True)] = None,
        height: Annotated[int | None, Field(ge=64, le=2048, strict=True)] = None,
        batch_size: Annotated[int | None, Field(ge=1, le=4, strict=True)] = None,
        retry_key: Annotated[str | None, Field(max_length=36)] = None,
    ) -> dict[str, Any]:
        """Submit one generation. Supply optional fields only if mapped. For a repeat after uncertainty, reuse its retry key."""
        return await call("generate", prompt, negative_prompt, seed, width, height, batch_size, retry_key)

    @server.tool(annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, idempotentHint=False, openWorldHint=False))
    async def generate_images(
        prompts: Annotated[list[Annotated[str, Field(min_length=1, max_length=4000)]],
                           Field(min_length=1, max_length=LIMIT)],
        retry_key: Annotated[str | None, Field(max_length=36)] = None,
    ) -> dict[str, Any]:
        """Queue one to three independent prompts together. Keep every ID in order. Retry the entire
        ordered list with the same top-level retry key after uncertainty. Poll each job separately."""
        return await call("generate_many", prompts, retry_key)

    @server.tool(annotations=ToolAnnotations(readOnlyHint=True, openWorldHint=False))
    async def generation_status(generation_id: Annotated[str, Field(max_length=36)]) -> dict[str, Any]:
        """Check one existing generation without submitting another. Wait between status checks."""
        return await call("status", generation_id)

    @server.tool(annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=False, idempotentHint=True, openWorldHint=False),
        meta={"ui": {"resourceUri": IMAGE_VIEW}, "openai/outputTemplate": IMAGE_VIEW})
    async def get_image(generation_id: Annotated[str, Field(max_length=36)],
                        image_index: Annotated[int, Field(ge=1, le=16, strict=True)] = 1) -> CallToolResult:
        """Return one completed image and its SHA-256. Large originals are saved locally with an inline preview."""
        info, raw, mime = await call("result", generation_id, image_index)
        blocks = [TextContent(type="text", text=json.dumps(info))]
        view_data = None
        if raw is not None:
            image = ImageContent(type="image", data=base64.b64encode(raw).decode("ascii"), mimeType=mime)
            blocks.append(image)
            # Keep both native content and view-only bytes inside the hosted tunnel's envelope limit.
            if len(raw) <= IMAGE_VIEW_LIMIT:
                view_data = {"image": image.model_dump(mode="json")}
        return CallToolResult(content=blocks, structuredContent=info, _meta=view_data)

    @server.tool(annotations=ToolAnnotations(
        readOnlyHint=False, destructiveHint=True, idempotentHint=True, openWorldHint=False))
    async def cancel_generation(generation_id: Annotated[str, Field(max_length=36)]) -> dict[str, Any]:
        """Cancel only this job while it is waiting in the queue. Running renders and other jobs are left alone."""
        return await call("cancel", generation_id)

    return server


def serve(root):
    # The official tunnel may pass its environment down to its stdio child.
    for name in ("CONTROL_PLANE_API_KEY", "OPENAI_API_KEY"):
        os.environ.pop(name, None)
    logging.disable(logging.CRITICAL)
    make_server(root).run(transport="stdio")
