"""Build a source ZIP from a clean, inspected Git commit."""

from argparse import ArgumentParser
from hashlib import sha256
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from zipfile import ZipFile


ROOT = Path(__file__).resolve().parent.parent
PREFIX = "chatgpt-comfyui-bridge/"


def git(*arguments):
    return subprocess.check_output(["git", "-C", str(ROOT), "-c", "core.autocrlf=false", *arguments])


def build(destination):
    if git("status", "--porcelain", "--untracked-files=normal"):
        raise SystemExit("Commit the reviewed public files before packaging.")
    tree = git("ls-tree", "-rz", "HEAD")
    tracked = {}
    for entry in tree.rstrip(b"\0").split(b"\0"):
        metadata, path = entry.split(b"\t", 1)
        mode, kind, object_id = metadata.decode("ascii").split()
        if mode not in ("100644", "100755") or kind != "blob":
            raise SystemExit("The source release requires ordinary files.")
        tracked[PREFIX + path.decode("utf-8")] = object_id

    destination = destination.resolve()
    if not destination.is_dir():
        raise SystemExit("Create the destination directory first.")
    with TemporaryDirectory(dir=destination) as temporary:
        staged = Path(temporary) / "chatgpt-comfyui-bridge.zip"
        git("archive", "--format=zip", "--prefix=" + PREFIX, "-o", str(staged), "HEAD")
        with ZipFile(staged) as archive:
            names = [entry.filename for entry in archive.infolist() if not entry.is_dir()]
            if len(names) != len(tracked) or set(names) != set(tracked):
                raise SystemExit("Archive contents differ from the reviewed commit.")
            for name in names:
                if archive.read(name) != git("cat-file", "blob", tracked[name]):
                    raise SystemExit(f"Archive file differs from Git: {name}")
        digest = sha256(staged.read_bytes()).hexdigest()
        staged.replace(destination / staged.name)
        (destination / "SHA256SUMS.txt").write_text(f"{digest}  {staged.name}\n", encoding="ascii")
    print(digest)


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    build(parser.parse_args().destination)
