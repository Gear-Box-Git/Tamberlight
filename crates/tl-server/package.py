"""Builds the self-host server download, then unzips it into an empty folder and checks that it runs.

python crates/tl-server/package.py            build/tamberlight-server-<system>.zip
"""

import os
import platform
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
WINDOWS = platform.system() == "Windows"
PROGRAM = "tamberlight-server.exe" if WINDOWS else "tamberlight-server"
NAME = "tamberlight-server"

BAT = "@echo off\r\ncd /d \"%~dp0\"\r\ntamberlight-server.exe %*\r\nset CODE=%errorlevel%\r\npause\r\nexit /b %CODE%\r\n"
SH = "#!/bin/sh\ncd \"$(dirname \"$0\")\" && exec ./tamberlight-server \"$@\"\n"


def build():
    subprocess.run(["cargo", "build", "--release", "--locked", "-p", "tl-server"], cwd=ROOT, check=True)
    target = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    system = "windows" if WINDOWS else platform.system().lower()
    out = ROOT / "build" / f"{NAME}-{system}.zip"
    out.parent.mkdir(exist_ok=True)

    def add(name, data, runs=False):
        info = zipfile.ZipInfo(f"{NAME}/{name}")
        info.create_system = 3  # so that Linux keeps the permission to run
        info.external_attr = (0o100755 if runs else 0o100644) << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        z.writestr(info, data)

    with zipfile.ZipFile(out, "w") as z:
        add(PROGRAM, (target / "release" / PROGRAM).read_bytes(), runs=True)
        commit = subprocess.check_output(["git", "show", "-s", "--format=%cs %h", "HEAD"], cwd=ROOT, text=True).strip()
        add("version.txt", commit + "\n")
        add("README.md", (HERE / "SELF-HOSTING.md").read_bytes())
        add("start-server.bat", BAT) if WINDOWS else add("start-server.sh", SH, runs=True)
        for f in sorted((ROOT / "data").rglob("*")):
            if f.is_file():
                add(f.relative_to(ROOT).as_posix(), f.read_bytes())
    return out


def unzip(package, folder):
    with zipfile.ZipFile(package) as z:
        for i in z.infolist():
            path = Path(z.extract(i, folder))
            path.chmod(i.external_attr >> 16)
    return folder / NAME


def start(home):
    """Starts it the way a player would, from another folder, and waits until it is ready."""
    script = ["cmd", "/c", str(home / "start-server.bat")] if WINDOWS else [str(home / "start-server.sh")]
    env = {k: v for k, v in os.environ.items() if not k.startswith("CARGO")}
    server = subprocess.Popen([*script, "--port", "0", "--bind", "127.0.0.1", "--with-parent"], cwd=home.parent, env=env,
                              stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    lines = queue.Queue()

    def listen():
        for line in server.stdout:
            lines.put(line)
        lines.put(None)

    threading.Thread(target=listen, daemon=True).start()
    said = []
    while True:
        line = lines.get(timeout=60)
        if line is None:
            sys.exit("the packaged server stopped:\n" + "".join(said))
        said.append(line)
        if line.startswith("LISTENING"):
            return server, lines, line.split("identity=")[1].strip()


def stop(server, lines):
    server.stdin.close()
    said = []
    while (line := lines.get(timeout=30)) is not None:
        said.append(line)
    if server.wait(timeout=30) != 0 or not any(line.startswith("STOPPED") for line in said):
        sys.exit(f"the packaged server did not stop cleanly: {server.returncode}\n" + "".join(said))


def check(package):
    folder = Path(tempfile.mkdtemp(prefix="tamberlight server "))  # a space, as in many real paths
    try:
        home = unzip(package, folder)
        server, lines, identity = start(home)
        stop(server, lines)
        world = home / "tamberlight-world"
        assert (world / "world.tlsave").is_file(), "no save beside the program"
        server, lines, again = start(home)
        stop(server, lines)
        assert identity == again, "a restart changed the server's identity"
    finally:
        shutil.rmtree(folder, ignore_errors=True)


if __name__ == "__main__":
    package = build()
    check(package)
    print(f"{package} ({package.stat().st_size / 1e6:.1f} MB): unzipped, started, stopped and started again")
