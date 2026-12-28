"""Run real MCP protocol traffic against a disposable local ComfyUI."""

from argparse import ArgumentParser
import asyncio
import base64
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

from comfy_bridge.comfy import Comfy
from comfy_bridge.config import save_settings
from comfy_bridge.server import IMAGE_VIEW
from tests.config_fixture import RAW, settings


async def wait_for(client, job, expected):
    seen = []
    for _ in range(80):
        reply = await client.call_tool("generation_status", {"generation_id": job})
        assert not reply.isError, reply
        seen.append(reply.structuredContent["status"])
        if seen[-1] == expected:
            return seen
        assert seen[-1] not in ("completed", "cancelled", "failed"), seen
        await asyncio.sleep(.2)
    raise AssertionError(seen)


async def exercise(launcher, runtime, root, port, destination, check_cancel=False):
    config = settings(port)
    comfy = Comfy(config["endpoint"])
    comfy.stats()
    assert "BridgeTestColorCard" in comfy.nodes(), "Use only a disposable ComfyUI with the test fixture"
    save_settings(root, RAW, config)
    params = StdioServerParameters(command=runtime,
        args=["-E", "-s", "-B", str(launcher), "serve", "--data", str(root)])
    first = []
    with destination.open("w", encoding="utf-8") as report:
        async with stdio_client(params, errlog=report) as (incoming, outgoing):
            async with ClientSession(incoming, outgoing) as client:
                await client.initialize()
                tools = (await client.list_tools()).tools
                catalog = sorted(tool.name for tool in tools)
                assert catalog == ["cancel_generation", "generate_image", "generate_images", "generation_status", "get_image"]
                view_tool = next(tool for tool in tools if tool.name == "get_image")
                assert view_tool.meta["ui"]["resourceUri"] == IMAGE_VIEW
                view = (await client.read_resource(IMAGE_VIEW)).contents[0]
                assert view.mimeType == "text/html;profile=mcp-app"
                assert "ui/notifications/tool-result" in view.text
                prompts = ["Sage and cream color card", "Indigo and copper color card", "Blue and silver card"]
                result = await client.call_tool("generate_images", {"prompts": prompts})
                assert not result.isError, result
                first = result.structuredContent["jobs"]
                retry_key = result.structuredContent["retry_key"]
                ids = [job["generation_id"] for job in first]
                assert len(set(ids)) == 3
        # The first MCP process exited. Start a second client using the same durable profile.
        receipts = []
        async with stdio_client(params, errlog=report) as (incoming, outgoing):
            async with ClientSession(incoming, outgoing) as client:
                await client.initialize()
                replay = await client.call_tool("generate_images", {"prompts": prompts, "retry_key": retry_key})
                assert not replay.isError, replay
                assert [job["generation_id"] for job in replay.structuredContent["jobs"]] == ids
                for submission in first:
                    key = submission["generation_id"]
                    seen = [submission["status"], *await wait_for(client, key, "completed")]
                    result = await client.call_tool("get_image", {"generation_id": key})
                    assert not result.isError, result
                    meta = json.loads(result.content[0].text)
                    mcp_bytes = base64.b64decode(result.content[1].data, validate=True)
                    path = root / "originals" / meta["original_file"]
                    disk_bytes = path.read_bytes()
                    assert disk_bytes == mcp_bytes
                    assert base64.b64decode(result.meta["image"]["data"], validate=True) == disk_bytes
                    assert sha256(disk_bytes).hexdigest() == meta["original_sha256"]
                    assert (meta["width"], meta["height"], meta["delivery"]) == (64, 64, "original")
                    receipts.append({"generation_id": key, "original_sha256": meta["original_sha256"],
                                     "observed_states": list(dict.fromkeys(seen)), "bytes": len(mcp_bytes)})
                cancellation = None
                if check_cancel:
                    holder = await client.call_tool("generate_image", {"prompt": "Hold queue for cancellation test"})
                    assert not holder.isError, holder
                    holder_id = holder.structuredContent["generation_id"]
                    await wait_for(client, holder_id, "running")
                    queued = await client.call_tool("generate_image", {"prompt": "Color card to cancel"})
                    assert not queued.isError, queued
                    queued_id = queued.structuredContent["generation_id"]
                    await wait_for(client, queued_id, "queued")
                    cancelled = await client.call_tool("cancel_generation", {"generation_id": queued_id})
                    assert not cancelled.isError and cancelled.structuredContent["status"] == "cancelled", cancelled
                    await wait_for(client, holder_id, "completed")
                    await wait_for(client, queued_id, "cancelled")
                    cancellation = {"queued_job": queued_id, "status": "cancelled",
                                    "other_running_job": holder_id, "other_job_status": "completed"}
        assert len({job["original_sha256"] for job in receipts}) == 3
    return {"tool_catalog": catalog, "reconnected_with_same_job_ids": True,
            "workflow_snapshot_unchanged": (root / f"workflow-{config['workflow_sha256']}.json").read_bytes() == RAW,
            "render": "ComfyUI CPU deterministic color-card fixture; no model",
            "jobs": receipts, "cancellation": cancellation}


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--port", type=int, default=18388)
    parser.add_argument("--installed-app", type=Path)
    parser.add_argument("--check-cancel", action="store_true")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    repo = Path(__file__).resolve().parent.parent
    application = args.installed_app.resolve() if args.installed_app else repo
    runtime = str(application / ".venv" / "Scripts" / "python.exe") if args.installed_app else sys.executable
    with TemporaryDirectory() as directory:
        rendered = asyncio.run(exercise(application / "bridge.py", runtime,
                                        Path(directory), args.port, args.output.with_suffix(".log"),
                                        args.check_cancel))
    args.output.write_text(json.dumps(rendered, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(rendered, indent=2))
