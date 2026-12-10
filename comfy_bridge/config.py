"""Owner-only validation and configuration. The MCP client never supplies a graph."""

import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import urlsplit


class BridgeError(Exception):
    """A short explanation safe to return through MCP."""


MAX_GRAPH = 4 * 1024 * 1024
OUTPUT_PREFIX = "comfy-chat-bridge"
NODE_ID = re.compile(r"[A-Za-z0-9:_-]{1,80}\Z")
TEXT_FIELDS = {"text", "prompt", "positive", "negative", "string", "value"}
INTEGER_FIELDS = {"seed": {"seed", "noise_seed"}, "width": {"width"},
                  "height": {"height"}, "batch_size": {"batch_size"}}


def data_root():
    if os.name == "nt":
        return Path(os.environ["LOCALAPPDATA"]) / "ComfyChatBridge"
    return Path.home() / ".local" / "share" / "comfy-chat-bridge"


def endpoint(value):
    try:
        parsed = urlsplit(value)
        valid = (parsed.scheme == "http" and parsed.hostname == "127.0.0.1"
                 and parsed.netloc == f"127.0.0.1:{parsed.port}"
                 and parsed.port and parsed.path in ("", "/")
                 and not parsed.query and not parsed.fragment)
    except ValueError:
        valid = False
    if not valid:
        raise BridgeError("Use the local ComfyUI address, such as http://127.0.0.1:8188.")
    return f"http://127.0.0.1:{parsed.port}"


def read_small(path, limit=MAX_GRAPH):
    try:
        with path.open("rb") as stream:
            raw = stream.read(limit + 1)
    except OSError:
        raise BridgeError("The selected file could not be read.") from None
    if len(raw) > limit:
        raise BridgeError("The selected file is larger than the allowed size.")
    return raw


def decode_json(raw):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate field")
            result[key] = value
        return result

    def reject_constant(_):
        raise ValueError("non-finite number")

    try:
        return json.loads(raw.decode("utf-8-sig"), object_pairs_hook=unique,
                          parse_constant=reject_constant)
    except (UnicodeError, ValueError, RecursionError):
        raise BridgeError("This file is not valid UTF-8 JSON with unique keys.") from None


def graph_from_bytes(raw):
    graph = decode_json(raw)
    if isinstance(graph, dict) and isinstance(graph.get("nodes"), list):
        raise BridgeError("This is an editor workflow. Open it in ComfyUI and use Workflow → Export (API).")
    if not isinstance(graph, dict) or not 1 <= len(graph) <= 512:
        raise BridgeError("Select a ComfyUI API-format workflow containing 1 to 512 nodes.")
    for key, node in graph.items():
        if not NODE_ID.fullmatch(key) or not isinstance(node, dict):
            raise BridgeError("The API workflow contains an invalid node.")
        if (not isinstance(node.get("class_type"), str) or not node["class_type"]
                or not isinstance(node.get("inputs"), dict)):
            raise BridgeError(f"Node {key} is missing its type or input mapping.")
    return graph


def human_node(key, node):
    meta = node.get("_meta")
    title = meta.get("title") if isinstance(meta, dict) else None
    text = title if isinstance(title, str) and title.strip() else node["class_type"]
    return f"Node {key} · {' '.join(text.split())[:95]}"


def choices(graph, role):
    supported = TEXT_FIELDS if role in {"prompt", "negative"} else INTEGER_FIELDS.get(role, set())
    kind = str if role in {"prompt", "negative"} else int
    return {(key, field): f"{human_node(key, node)} · {field}"
            for key, node in graph.items() for field, value in node["inputs"].items()
            if field in supported and type(value) is kind}


def output_choices(graph):
    return {key: human_node(key, node) for key, node in graph.items()
            if node["class_type"] == "SaveImage" and type(node["inputs"].get("filename_prefix")) is str}


def reachable_graph(graph, outputs):
    pending = list(outputs)
    retained = set()
    while pending:
        key = pending.pop()
        if key in retained:
            continue
        if key not in graph:
            raise BridgeError("A selected output depends on a missing workflow node.")
        retained.add(key)
        for value in graph[key]["inputs"].values():
            if isinstance(value, list) and len(value) == 2 and isinstance(value[0], str) and type(value[1]) is int:
                pending.append(value[0])
    return {key: node for key, node in graph.items() if key in retained}


def dependency_issues(graph, object_info):
    problems = []
    for key, node in graph.items():
        spec = object_info.get(node["class_type"])
        if not isinstance(spec, dict):
            problems.append(f"{human_node(key, node)}: install the missing node type in ComfyUI.")
            continue
        for group in ("required", "optional"):
            fields = spec.get("input", {}).get(group, {})
            for field, definition in fields.items():
                supplied = node["inputs"].get(field)
                permitted = definition[0] if isinstance(definition, list) and definition else None
                if isinstance(supplied, str) and isinstance(permitted, list) and supplied not in permitted:
                    problems.append(f"{human_node(key, node)}: select an installed asset for {field} in ComfyUI.")
    return problems


def validate_settings(settings, graph):
    if (type(settings) is not dict or set(settings) != {"version", "endpoint", "workflow_sha256", "fields", "outputs"}
            or settings.get("version") != 1):
        raise BridgeError("Open Setup to create or repair the bridge configuration.")
    endpoint(settings["endpoint"])
    fields = settings["fields"]
    if not isinstance(fields, dict) or "prompt" not in fields or not set(fields) <= {"prompt", "negative", *INTEGER_FIELDS}:
        raise BridgeError("Use Setup to map the prompt and optional inputs.")
    used = set()
    for role, address in fields.items():
        if (not isinstance(address, list) or len(address) != 2
                or any(not isinstance(part, str) for part in address)
                or tuple(address) not in choices(graph, role) or tuple(address) in used):
            raise BridgeError(f"The {role} mapping is invalid or shares a field with another setting.")
        used.add(tuple(address))
    outputs = settings["outputs"]
    if (not isinstance(outputs, list) or not 1 <= len(outputs) <= 8
            or any(not isinstance(key, str) or key not in output_choices(graph) for key in outputs)
            or len(set(outputs)) != len(outputs)):
        raise BridgeError("Choose one to eight Save Image output nodes in Setup.")
    active = reachable_graph(graph, outputs)
    for role, address in fields.items():
        if address[0] not in active:
            raise BridgeError(f"The mapped {role} field does not feed any selected output.")


def read_settings(root):
    settings = decode_json(read_small(root / "settings.json", 64 * 1024))
    pin = settings.get("workflow_sha256") if isinstance(settings, dict) else None
    if not isinstance(pin, str) or re.fullmatch(r"[0-9a-f]{64}", pin) is None:
        raise BridgeError("Open Setup to review and save the workflow.")
    raw = read_small(root / f"workflow-{pin}.json")
    if pin != hashlib.sha256(raw).hexdigest():
        raise BridgeError("The local workflow copy differs from the approved version. Open Setup to review it again.")
    graph = graph_from_bytes(raw)
    validate_settings(settings, graph)
    return settings, graph


def save_settings(root, raw, settings):
    validate_settings(settings, graph_from_bytes(raw))
    pin = hashlib.sha256(raw).hexdigest()
    if settings["workflow_sha256"] != pin:
        raise BridgeError("The workflow changed during review.")
    root.mkdir(parents=True, exist_ok=True)
    atomic_write(root / f"workflow-{pin}.json", raw)
    atomic_write(root / "settings.json", (json.dumps(settings, indent=2) + "\n").encode())


def atomic_write(path, data):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
