"""Windows setup for an owner reviewed workflow and optional private tunnel."""

import hashlib
import os
import queue
import subprocess
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
import webbrowser

from .comfy import Comfy
from .config import (BridgeError, choices, dependency_issues, endpoint, graph_from_bytes,
                     output_choices, read_settings, read_small, save_settings, reachable_graph)
from .tunnel import forget_key, launcher_args, load_tunnel, ready, run_tunnel, save_tunnel


FIELDS = (
    ("prompt", "Image prompt"), ("negative", "Negative prompt (optional)"),
    ("seed", "Seed (optional)"), ("width", "Width (optional)"),
    ("height", "Height (optional)"), ("batch_size", "Batch size (optional)"),
)
SKIP = "Keep workflow setting"
PLUGINS = "https://chatgpt.com/plugins"
TUNNELS = "https://platform.openai.com/settings/organization/tunnels"
DOWNLOAD = "https://github.com/openai/tunnel-client/releases/latest"


class Wizard:
    def __init__(self, window, root):
        self.window, self.root = window, root
        self.graph = None
        self.raw = None
        self.process = None
        self.closing = False
        self.tunnel_busy = False
        self.messages = queue.SimpleQueue()
        self.address = tk.StringVar(value="http://127.0.0.1:8188")
        self.source = tk.StringVar(value="Choose an API workflow file")
        self.trusted = tk.BooleanVar(value=False)
        self.trust_label = "I reviewed this workflow and trust its installed nodes."
        self.status = tk.StringVar(value="Start ComfyUI, then choose your workflow.")
        self.exe, self.tunnel_id, self.key = (tk.StringVar() for _ in range(3))
        self.inputs, self.addresses = {}, {}
        window.title("ComfyUI Bridge Setup")
        window.minsize(760, 590)
        window.columnconfigure(0, weight=1)
        window.rowconfigure(0, weight=1)
        tabs = ttk.Notebook(window)
        tabs.grid(row=0, column=0, sticky="nsew", padx=14, pady=(14, 8))
        workflow, tunnel, clients = [ttk.Frame(tabs, padding=14) for _ in range(3)]
        for panel, name in zip((workflow, tunnel, clients), ("1. Workflow", "2. Private tunnel", "3. Connect")):
            tabs.add(panel, text=name)
            panel.columnconfigure(1, weight=1)
        self.build_workflow(workflow)
        self.build_tunnel(tunnel)
        self.build_connect(clients)
        ttk.Label(window, textvariable=self.status, wraplength=730).grid(row=1, column=0, sticky="ew", padx=16, pady=(2, 14))
        self.restore()
        window.protocol("WM_DELETE_WINDOW", self.close)
        window.after(300, self.tick)

    def button(self, parent, label, function, row, column=0, **options):
        ttk.Button(parent, text=label, command=lambda: self.safe(function)).grid(
            row=row, column=column, padx=4, pady=5, sticky="w", **options)

    def entry(self, parent, title, variable, row, show=None):
        ttk.Label(parent, text=title).grid(row=row, column=0, sticky="w", padx=4, pady=5)
        ttk.Entry(parent, textvariable=variable, show=show).grid(row=row, column=1, sticky="ew", padx=4)

    def build_workflow(self, panel):
        self.entry(panel, "Local ComfyUI address", self.address, 0)
        self.button(panel, "Check ComfyUI", self.check, 0, 2)
        self.button(panel, "Browse for workflow…", self.browse, 1)
        ttk.Label(panel, textvariable=self.source, wraplength=390).grid(row=1, column=1, columnspan=2, sticky="w")
        for row, (role, label) in enumerate(FIELDS, 2):
            ttk.Label(panel, text=label).grid(row=row, column=0, sticky="w", padx=4, pady=4)
            combo = ttk.Combobox(panel, state="readonly")
            combo.grid(row=row, column=1, columnspan=2, sticky="ew", padx=4)
            self.inputs[role] = combo
        ttk.Label(panel, text="Save Image outputs\nCtrl+click to select more").grid(row=8, column=0, sticky="nw", padx=4, pady=4)
        self.outputs = tk.Listbox(panel, selectmode=tk.EXTENDED, exportselection=False, height=5)
        self.outputs.grid(row=8, column=1, sticky="ew", padx=4)
        scroll = ttk.Scrollbar(panel, orient="vertical", command=self.outputs.yview)
        scroll.grid(row=8, column=2, sticky="nsw")
        self.outputs.configure(yscrollcommand=scroll.set)
        ttk.Checkbutton(panel, text=self.trust_label, variable=self.trusted).grid(row=9, column=0, columnspan=3, sticky="w", pady=8)
        self.button(panel, "Validate and save", self.save, 10)
        self.button(panel, "Export instructions", lambda: webbrowser.open(
            "https://docs.comfy.org/development/comfyui-server/comms_routes"), 10, 1)
        self.button(panel, "Find local ComfyUI", self.find_local_comfy, 10, 2)

    def build_tunnel(self, panel):
        notice = ("Optional for local Codex. For ChatGPT, create your own Secure MCP Tunnel, associate it with the intended "
                  "workspace, and use a restricted runtime key. Keep this window open while using the private connection.")
        ttk.Label(panel, text=notice, wraplength=690).grid(row=0, column=0, columnspan=3, sticky="w", pady=7)
        self.button(panel, "Open Platform Tunnels", lambda: webbrowser.open(TUNNELS), 1)
        self.button(panel, "Get official tunnel-client", lambda: webbrowser.open(DOWNLOAD), 1, 1)
        self.entry(panel, "Official executable", self.exe, 2)
        self.button(panel, "Browse…", lambda: self.exe.set(filedialog.askopenfilename(
            filetypes=[("Tunnel executable", "tunnel-client.exe")])), 2, 2)
        self.entry(panel, "Tunnel ID", self.tunnel_id, 3)
        self.entry(panel, "Runtime key", self.key, 4, show="•")
        ttk.Label(panel, text="Leave the key blank to reuse the key saved in Windows Credential Manager.",
                  wraplength=600).grid(row=5, column=0, columnspan=3, sticky="w", padx=4)
        self.button(panel, "Save connection", self.save_connection, 6)
        self.button(panel, "Start private tunnel", self.start, 6, 1)
        self.button(panel, "Stop tunnel", self.stop, 7)
        self.button(panel, "Forget saved key", self.remove_key, 7, 1)

    def build_connect(self, panel):
        text = ("ChatGPT Chat or Work\nOpen Plugins → Add custom MCP server → Connection: Tunnel. "
                "Select or paste the Tunnel ID used in Setup. Install the private plugin, then mention it with @ in a conversation.\n\n"
                "Local Codex\nCopy the command below and run it in PowerShell with Codex CLI installed. "
                "Start a new Codex session and check the MCP tool list. This local route does not require a tunnel.\n\n"
                "First generation\nAsk the bridge to make a picture, wait for its generation ID, check status, then retrieve image 1.")
        ttk.Label(panel, text=text, wraplength=670, justify="left").grid(row=0, column=0, columnspan=3, sticky="nw", pady=8)
        self.button(panel, "Open ChatGPT Plugins", lambda: webbrowser.open(PLUGINS), 1)
        self.button(panel, "Copy Tunnel ID", self.copy_id, 1, 1)
        self.button(panel, "Copy Codex command", self.copy_command, 2)
        self.button(panel, "Open saved originals", self.open_originals, 2, 1)
        self.button(panel, "ChatGPT connection help", lambda: webbrowser.open(
            "https://developers.openai.com/api/docs/guides/secure-mcp-tunnels#connect-from-chatgpt"), 3)

    def safe(self, action):
        try:
            action()
        except (BridgeError, OSError, ValueError, subprocess.SubprocessError) as error:
            self.status.set(str(error) if isinstance(error, BridgeError) else "Check the selected file or program and try again.")

    def restore(self):
        try:
            settings, self.graph = read_settings(self.root)
            self.raw = read_small(self.root / f"workflow-{settings['workflow_sha256']}.json")
            self.address.set(settings["endpoint"])
            self.source.set("Saved workflow")
            self.trusted.set(True)
            self.populate(settings)
        except BridgeError:
            pass
        try:
            executable, tunnel_id = load_tunnel(self.root)
            self.exe.set(str(executable))
            self.tunnel_id.set(tunnel_id)
        except BridgeError:
            pass

    def populate(self, settings=None):
        initial = settings or {"fields": {}, "outputs": []}
        for role, _ in FIELDS:
            options = choices(self.graph, role)
            self.addresses[role] = {label: address for address, label in options.items()}
            self.inputs[role]["values"] = (["Choose a prompt field"] if role == "prompt" else [SKIP]) + list(options.values())
            saved = initial["fields"].get(role)
            self.inputs[role].set(options.get(tuple(saved) if saved else (), self.inputs[role]["values"][0]))
        self.output_keys = list(output_choices(self.graph))
        self.outputs.delete(0, tk.END)
        for index, key in enumerate(self.output_keys):
            self.outputs.insert(tk.END, output_choices(self.graph)[key])
            if key in initial["outputs"]:
                self.outputs.selection_set(index)

    def browse(self):
        path = filedialog.askopenfilename(title="Select a ComfyUI API workflow", filetypes=[("JSON workflow", "*.json")])
        if not path:
            return
        raw = read_small(Path(path))
        graph = graph_from_bytes(raw)
        self.raw, self.graph = raw, graph
        self.source.set(Path(path).name)
        self.trusted.set(False)
        self.populate()
        self.status.set("Choose the prompt field and the Save Image output. The original file will be preserved.")

    def check(self):
        Comfy(self.address.get().strip()).stats()
        self.status.set("ComfyUI is responding on this computer.")

    def find_local_comfy(self):
        running = []
        for port in (8188, 8000):
            address = f"http://127.0.0.1:{port}"
            try:
                Comfy(address).stats(timeout=1.2)
            except BridgeError:
                continue
            running.append(address)
        if len(running) == 1:
            self.address.set(running[0])
            self.status.set("Found ComfyUI at " + running[0] + ". Select your workflow to continue.")
        elif running:
            self.status.set("Both standard ports respond. Enter the address of the ComfyUI you want to use.")
        else:
            self.status.set("Start ComfyUI, or enter its browser port and select Check ComfyUI.")

    def save(self):
        if self.graph is None or not self.trusted.get():
            raise BridgeError("Choose a workflow and confirm that you trust its installed nodes.")
        url = endpoint(self.address.get().strip())
        fields = {role: list(self.addresses[role][combo.get()]) for role, combo in self.inputs.items()
                  if combo.get() in self.addresses[role]}
        outputs = [self.output_keys[index] for index in self.outputs.curselection()]
        if "prompt" not in fields or not outputs:
            raise BridgeError("Choose the prompt field and at least one Save Image output.")
        problems = dependency_issues(reachable_graph(self.graph, outputs), Comfy(url).nodes())
        if problems:
            raise BridgeError(" ".join(problems[:4]))
        settings = {"version": 1, "endpoint": url, "fields": fields, "outputs": outputs,
                    "workflow_sha256": hashlib.sha256(self.raw).hexdigest()}
        save_settings(self.root, self.raw, settings)
        self.status.set("Workflow saved and dependencies checked. Use Connect or set up the optional private tunnel.")

    def save_connection(self):
        read_settings(self.root)
        try:
            save_tunnel(self.root, self.exe.get().strip(), self.tunnel_id.get().strip(), self.key.get())
        finally:
            self.key.set("")
        self.status.set("Tunnel settings saved. Start the tunnel to check readiness.")

    def remove_key(self):
        if self.tunnel_busy:
            raise BridgeError("Stop the private tunnel before removing the key.")
        if messagebox.askyesno("Forget credential", "Remove only this bridge profile's saved runtime key?"):
            forget_key(self.root)
            self.status.set("Saved runtime key removed.")

    def start(self):
        if self.tunnel_busy:
            raise BridgeError("The private tunnel is already starting or running.")
        self.tunnel_busy = True
        self.status.set("Checking the private tunnel…")

        def start_worker():
            try:
                code = run_tunnel(self.root, lambda process: self.messages.put(("process", process)))
                self.messages.put(("stopped", f"Private tunnel stopped (status {code})."))
            except (BridgeError, OSError) as error:
                self.messages.put(("stopped", str(error) if isinstance(error, BridgeError) else "The tunnel could not start."))

        threading.Thread(target=start_worker, daemon=True).start()

    def stop(self):
        if self.process and self.process.poll() is None:
            self.process.terminate()

    def close(self):
        if self.tunnel_busy and self.process is None:
            self.closing = True
            self.status.set("Waiting for the tunnel check to finish before closing…")
            return
        self.stop()
        self.window.destroy()

    def tick(self):
        while not self.messages.empty():
            kind, value = self.messages.get()
            if kind == "process":
                self.process = value
                self.status.set("Waiting for the first successful tunnel poll…")
                process = value

                def verify():
                    import time
                    for _ in range(22):
                        if process.poll() is not None:
                            return
                        try:
                            if ready(self.root, process):
                                self.messages.put(("ready", "Private tunnel ready. Open ChatGPT Plugins to add this connection."))
                                return
                        except (OSError, BridgeError, subprocess.SubprocessError, UnicodeError):
                            pass
                        time.sleep(1)
                    self.messages.put(("ready", "The tunnel has not reported ready. Check permissions or restart the tunnel."))

                if not self.closing:
                    threading.Thread(target=verify, daemon=True).start()
            elif kind == "ready" and self.tunnel_busy:
                self.status.set(value)
            elif kind == "stopped":
                self.tunnel_busy = False
                self.process = None
                self.status.set(value)
        if self.closing and (self.process is not None or not self.tunnel_busy):
            self.close()
        else:
            self.window.after(300, self.tick)

    def clipboard(self, value, label):
        self.window.clipboard_clear()
        self.window.clipboard_append(value)
        self.status.set(f"{label} copied.")

    def copy_id(self):
        _, tunnel_id = load_tunnel(self.root)
        self.clipboard(tunnel_id, "Tunnel ID")

    def copy_command(self):
        read_settings(self.root)
        args = " ".join("'" + arg.replace("'", "''") + "'" for arg in launcher_args(self.root))
        self.clipboard(f"codex mcp add comfyui-bridge -- {args}", "Codex setup command")

    def open_originals(self):
        path = self.root / "originals"
        path.mkdir(parents=True, exist_ok=True)
        os.startfile(path)


def launch(root):
    window = tk.Tk()
    Wizard(window, root)
    window.mainloop()
