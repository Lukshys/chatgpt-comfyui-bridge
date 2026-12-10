"""Provision a private stdio tunnel without storing its key in settings."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

from .config import BridgeError, atomic_write, decode_json, read_settings, read_small


TUNNEL_ID = re.compile(r"tunnel_(?:[a-z0-9]{4}_)?[a-z0-9]{32}\Z")
LABEL = "ComfyChatBridge/SecureMcpTunnel/"


def target(root):
    return LABEL + hashlib.sha256(str(root.resolve()).casefold().encode()).hexdigest()[:24]


def credentials():
    if os.name != "nt":
        raise BridgeError("Private tunnel setup uses Windows Credential Manager.")
    import win32cred
    return win32cred


def store_key(root, key):
    if (not isinstance(key, str) or not 16 <= len(key) <= 512 or any(c.isspace() for c in key)
            or not key.startswith("sk-")):
        raise BridgeError("Enter the restricted Platform runtime API key for this tunnel.")
    api = credentials()
    try:
        api.CredWrite({"Type": api.CRED_TYPE_GENERIC, "TargetName": target(root),
                       "CredentialBlob": key, "Persist": api.CRED_PERSIST_LOCAL_MACHINE,
                       "UserName": "Tunnel runtime"}, 0)
    except Exception:
        raise BridgeError("Windows did not save the runtime key. Check Credential Manager.") from None


def forget_key(root):
    api = credentials()
    try:
        api.CredDelete(target(root), api.CRED_TYPE_GENERIC, 0)
    except Exception as error:
        if getattr(error, "winerror", None) != 1168:
            raise BridgeError("Windows did not remove the bridge credential.") from None


def runtime_env(root):
    api = credentials()
    try:
        raw = api.CredRead(target(root), api.CRED_TYPE_GENERIC, 0)["CredentialBlob"]
        # pywin32 writes a Unicode string and returns its UTF-16LE bytes.
        key = raw.decode("utf-16-le") if isinstance(raw, bytes) else raw
    except Exception:
        raise BridgeError("Enter the tunnel runtime key in Setup.") from None
    # Inherit only system paths and certificate settings required by the companion.
    allowed = {"PATH", "SYSTEMROOT", "WINDIR", "SYSTEMDRIVE", "COMSPEC", "PATHEXT",
               "TEMP", "TMP", "USERPROFILE", "LOCALAPPDATA", "APPDATA"}
    env = {name: value for name, value in os.environ.items() if name.upper() in allowed}
    env["CONTROL_PLANE_API_KEY"] = key
    return env


def launcher_args(root, action="serve"):
    launcher = Path(__file__).resolve().parent.parent / "bridge.py"
    return [sys.executable, "-E", "-s", "-B", str(launcher), action, "--data", str(root)]


def profile(root, tunnel_id):
    if not isinstance(tunnel_id, str) or TUNNEL_ID.fullmatch(tunnel_id) is None:
        raise BridgeError("Copy the tunnel ID from Platform → Tunnels.")
    args = launcher_args(root)
    if any(re.search(r'["%!&|<>^\r\n]', arg) for arg in args):
        raise BridgeError("The install or profile path contains a character unsupported by the tunnel command.")
    command = subprocess.list2cmdline([arg.replace("\\", "/") for arg in args])
    return {
        "config_version": 1,
        "control_plane": {"base_url": "https://api.openai.com", "tunnel_id": tunnel_id,
                          "api_key": "env:CONTROL_PLANE_API_KEY"},
        "health": {"listen_addr": "127.0.0.1:0", "url_file": (root / "tunnel-ready.url").as_posix()},
        "admin_ui": {"open_browser": False},
        "log": {"level": "warn", "format": "json"},
        "mcp": {"commands": [{"channel": "main", "command": command}]},
    }


def save_tunnel(root, executable, tunnel_id, key):
    executable = Path(executable)
    if not executable.is_absolute() or executable.name.lower() != "tunnel-client.exe" or not executable.is_file():
        raise BridgeError("Choose tunnel-client.exe from the official OpenAI download.")
    payload = profile(root, tunnel_id)
    if key:
        store_key(root, key)
    else:
        runtime_env(root)
    atomic_write(root / "tunnel-config.json", json.dumps({"executable": str(executable), "tunnel_id": tunnel_id}).encode())
    return payload


def load_tunnel(root):
    config = decode_json(read_small(root / "tunnel-config.json", 8192))
    if not isinstance(config, dict) or set(config) != {"executable", "tunnel_id"}:
        raise BridgeError("Save the tunnel settings in Setup.")
    name = config["executable"]
    if not isinstance(name, str):
        raise BridgeError("Choose the official tunnel executable in Setup.")
    executable = Path(name)
    if not executable.is_absolute() or executable.name.lower() != "tunnel-client.exe" or not executable.is_file():
        raise BridgeError("The selected tunnel-client.exe is unavailable.")
    tunnel_id = config["tunnel_id"]
    if not isinstance(tunnel_id, str) or TUNNEL_ID.fullmatch(tunnel_id) is None:
        raise BridgeError("Copy the tunnel ID from Platform → Tunnels.")
    return executable, tunnel_id


def run_tunnel(root, process_ready=None):
    from .comfy import Comfy
    settings, _ = read_settings(root)
    Comfy(settings["endpoint"]).stats()
    executable, tunnel_id = load_tunnel(root)
    settings_file = root / "tunnel-profile.yaml"
    atomic_write(settings_file, (json.dumps(profile(root, tunnel_id), indent=2) + "\n").encode())
    (root / "tunnel-ready.url").unlink(missing_ok=True)
    env = runtime_env(root)
    try:
        inspection = subprocess.run([str(executable), "doctor", "--profile-file", str(settings_file)],
                                    env=env, timeout=30, capture_output=True, check=False)
        if inspection.returncode:
            raise BridgeError("Tunnel doctor failed. Check the selected download, network, tunnel ID and Tunnels Read + Use access.")
        process = subprocess.Popen(
            [str(executable), "run", "--profile-file", str(settings_file), "--cloudflared.managed=false",
             "--mcp.stdio-send-initialized-notification", "--mcp.stdio-failure-policy", "restart"],
            cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.TimeoutExpired):
        raise BridgeError("The tunnel client did not start. Check your download and internet connection.") from None
    finally:
        env.pop("CONTROL_PLANE_API_KEY", None)
    try:
        if process_ready is not None:
            process_ready(process)
        else:
            print("Private tunnel starting. Keep this window open. Press Ctrl+C to stop.", flush=True)
        return process.wait()
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=5)


def ready(root, process):
    executable, _ = load_tunnel(root)
    path = root / "tunnel-ready.url"
    if not path.is_file():
        return False
    # The CLI validates its own readiness file. Restrict it to a literal local URL first.
    url = read_small(path, 256).decode("ascii").strip()
    if not re.fullmatch(r"http://127\.0\.0\.1:[1-9]\d{0,4}/?", url):
        return False
    status = subprocess.run([str(executable), "health", "--url-file", str(path),
                             "--pid", str(process.pid), "--require-control-plane-poll"],
                            capture_output=True, timeout=4, check=False)
    return status.returncode == 0
