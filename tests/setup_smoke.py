"""Exercise the Setup controls and optionally capture the test window itself."""

from argparse import ArgumentParser
import ctypes
import hashlib
import importlib
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch

from tests.config_fixture import RAW


def capture(window, path):
    import win32con
    import win32gui
    import win32ui
    from PIL import Image

    window.update()
    hwnd = win32gui.GetAncestor(window.winfo_id(), win32con.GA_ROOT)
    _, _, width, height = win32gui.GetClientRect(hwnd)
    assert width >= 640 and height >= 400
    dc = win32gui.GetDC(hwnd)
    source = win32ui.CreateDCFromHandle(dc)
    target = source.CreateCompatibleDC()
    bitmap = win32ui.CreateBitmap()
    try:
        bitmap.CreateCompatibleBitmap(source, width, height)
        target.SelectObject(bitmap)
        print_window = ctypes.windll.user32.PrintWindow
        print_window.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
        assert print_window(hwnd, target.GetSafeHdc(), 3)
        pixels = bitmap.GetBitmapBits(True)
        image = Image.frombuffer("RGB", (width, height), pixels, "raw", "BGRX", 0, 1)
        assert len(image.getcolors(1) or []) != 1, "blank window image"
        image.save(path)
    finally:
        target.DeleteDC()
        source.DeleteDC()
        win32gui.ReleaseDC(hwnd, dc)
        win32gui.DeleteObject(bitmap.GetHandle())


def exercise(launcher, port, picture):
    sys.path.insert(0, str(launcher.resolve()))
    wizard = importlib.import_module("comfy_bridge.wizard")
    config = importlib.import_module("comfy_bridge.config")
    with TemporaryDirectory() as scratch:
        root = Path(scratch)
        fixture = root / "color-card-api.json"
        fixture.write_bytes(RAW)
        window = wizard.tk.Tk()
        try:
            view = wizard.Wizard(window, root / "profile")
            view.address.set(f"http://127.0.0.1:{port}")
            view.check()
            with patch.object(wizard, "Comfy") as endpoints:
                offline = endpoints.return_value
                offline.stats.side_effect = config.BridgeError("Synthetic offline endpoint")
                reachable = SimpleNamespace(stats=lambda timeout: None)
                endpoints.side_effect = [offline, reachable]
                view.find_local_comfy()
                assert view.address.get() == "http://127.0.0.1:8000"
            view.address.set(f"http://127.0.0.1:{port}")
            with patch.object(wizard.filedialog, "askopenfilename", return_value=str(fixture)):
                view.browse()
            try:
                view.save()
                raise AssertionError("an unreviewed workflow was accepted")
            except config.BridgeError:
                pass
            view.trusted.set(True)
            try:
                view.save()
                raise AssertionError("ambiguous or missing mappings were accepted")
            except config.BridgeError:
                pass
            view.inputs["prompt"].current(1)
            view.inputs["seed"].current(1)
            view.outputs.selection_set(0)
            view.save()
            settings, _ = config.read_settings(root / "profile")
            assert settings["fields"] == {"prompt": ["1", "text"], "seed": ["1", "seed"]}
            assert settings["outputs"] == ["2"]
            assert fixture.read_bytes() == RAW
            assert settings["workflow_sha256"] == hashlib.sha256(RAW).hexdigest()
            with patch.object(view, "clipboard") as clipboard:
                view.copy_command()
                assert clipboard.call_args.args[0].startswith("codex mcp add comfyui-bridge --")
            # The optional screenshot uses only the disposable test window and a generic file.
            if picture:
                view.status.set("Workflow saved. The prompt and Save Image mapping are ready.")
                capture(window, picture)
            return {"selected_file_preserved": True, "refused_missing_mapping": True,
                    "desktop_port_detection": "passed with synthetic endpoint responses",
                    "dependency_validation": True, "codex_command_generated": True,
                    "file_picker_exercised": "Setup callback with a disposable file selection"}
        finally:
            window.destroy()


if __name__ == "__main__":
    parser = ArgumentParser()
    parser.add_argument("--installed-app", type=Path, required=True)
    parser.add_argument("--port", type=int, default=18388)
    parser.add_argument("--screenshot", type=Path)
    args = parser.parse_args()
    print(json.dumps(exercise(args.installed_app, args.port, args.screenshot), indent=2))
