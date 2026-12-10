from argparse import ArgumentParser
from pathlib import Path

from .config import BridgeError, data_root, read_settings


def main():
    parser = ArgumentParser(description="Use an owner-configured local ComfyUI workflow through MCP.")
    parser.add_argument("command", choices=("setup", "serve", "doctor", "tunnel", "forget-key"))
    parser.add_argument("--data", type=Path, default=data_root(), help="Use a separate local profile.")
    args = parser.parse_args()
    root = args.data.resolve()
    try:
        if args.command == "serve":
            from .server import serve
            serve(root)
        elif args.command == "setup":
            from .wizard import launch
            launch(root)
        elif args.command == "doctor":
            from .comfy import Comfy
            settings, _ = read_settings(root)
            Comfy(settings["endpoint"]).stats()
            print("ComfyUI responds. The approved workflow and local settings match.")
        elif args.command == "forget-key":
            from .tunnel import forget_key
            forget_key(root)
        else:
            from .tunnel import run_tunnel
            return run_tunnel(root)
    except BridgeError as error:
        parser.exit(1, f"{error}\n")
    except OSError:
        parser.exit(1, "Could not access local files or start the selected program. Open Setup and check your profile.\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
