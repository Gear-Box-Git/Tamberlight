#!/usr/bin/env python3
"""Builds the Rust library and puts it where Godot looks. Works on Linux and Windows.

  build.py              debug build, then let Godot import new files
  build.py --run        the same, then start the game
  build.py --smoke      the same, then start without a screen, fly the demo, run every
                        client/*/tests/run.gd, and fail on any error
  build.py --capture P  the same, then save one picture to P (needs xvfb-run and a Vulkan driver)
  build.py --export     release build and a playable folder in build/<system>

Godot is taken from $GODOT, then PATH, then downloaded to build/godot.
"""
import argparse, hashlib, os, platform, shutil, stat, subprocess, sys, urllib.request, zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / "client"
VERSION = "4.8-stable"
BASE = f"https://github.com/godotengine/godot/releases/download/{VERSION}/"
WINDOWS = platform.system() == "Windows"
SUMS = {}
for line in (Path(__file__).parent / "godot.sha512").read_text().splitlines():
    digest, name = line.split()
    SUMS[name] = digest


def fetch(name, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    print("downloading", name, flush=True)
    urllib.request.urlretrieve(BASE + name, dest)
    got = hashlib.sha512(dest.read_bytes()).hexdigest()
    if got != SUMS[name]:
        dest.unlink()
        sys.exit(f"{name}: checksum does not match")


def godot():
    found = os.environ.get("GODOT") or shutil.which("godot")
    if found:
        return found
    exe = f"Godot_v{VERSION}_win64_console.exe" if WINDOWS else f"Godot_v{VERSION}_linux.x86_64"
    path = ROOT / "build/godot" / exe
    if not path.exists():
        name = f"Godot_v{VERSION}_win64.exe.zip" if WINDOWS else f"{exe}.zip"
        fetch(name, path.parent / name)
        zipfile.ZipFile(path.parent / name).extractall(path.parent)
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
    return str(path)


def templates():
    base = Path(os.environ["APPDATA"]) / "Godot" if WINDOWS else Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share")) / "godot"
    dest = base / "export_templates" / VERSION.replace("-", ".")
    wanted = ["windows_release_x86_64.exe", "windows_release_x86_64_console.exe", "linux_release.x86_64", "version.txt"]
    if all((dest / w).exists() for w in wanted):
        return
    name = f"Godot_v{VERSION}_export_templates.tpz"
    tpz = ROOT / "build/godot" / name
    if not tpz.exists():
        fetch(name, tpz)
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tpz) as z:
        for w in wanted:
            (dest / w).write_bytes(z.read("templates/" + w))


def library(release):
    cmd = ["cargo", "build", "--locked", "-p", "tl-client"] + (["--release"] if release else [])
    subprocess.run(cmd, cwd=ROOT, check=True)
    name = "tl_client.dll" if WINDOWS else "libtl_client.so"
    target = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    (CLIENT / "bin").mkdir(exist_ok=True)
    shutil.copy2(target / ("release" if release else "debug") / name, CLIENT / "bin" / name)


def checked(cmd, seconds, must_say=None):
    """Godot often reports errors and still exits with 0, so read what it says."""
    out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds, encoding="utf-8", errors="replace")
    print(out.stdout, flush=True)
    # "Unreferenced static string" and leak notes at exit are Godot's own.
    bad = [l for l in out.stdout.splitlines() if "SCRIPT ERROR" in l or "Parse Error" in l or l.startswith("ERROR:") or "panicked" in l]
    if out.returncode or bad or (must_say and must_say not in out.stdout):
        sys.exit(f"failed: exit code {out.returncode}, {len(bad)} error lines" + (f", expected '{must_say}'" if must_say else ""))


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("run", "smoke", "export", "release"):
        p.add_argument("--" + flag, action="store_true")
    p.add_argument("--capture", metavar="PNG")
    a = p.parse_args()
    library(a.release or a.export)
    g = godot()
    # Godot crashes if it first meets the Rust library half way through an import, so list it beforehand.
    listed = CLIENT / ".godot/extension_list.cfg"
    if not listed.exists():
        listed.parent.mkdir(exist_ok=True)
        listed.write_text("res://tamberlight.gdextension\n")
    checked([g, "--headless", "--path", str(CLIENT), "--import"], 1200)
    if a.smoke:
        checked([g, "--headless", "--path", str(CLIENT), "--", "--smoke"], 120, "SMOKE OK")
        # Any folder can have tests/run.gd: a SceneTree script that quits with 1 on failure.
        for test in sorted(CLIENT.glob("*/tests/run.gd")):
            checked([g, "--headless", "--path", str(CLIENT), "-s", "res://" + test.relative_to(CLIENT).as_posix()], 300)
    if a.capture:
        out = Path(a.capture).resolve()
        checked(["xvfb-run", "-a", g, "--path", str(CLIENT), "--resolution", "1280x720", "--audio-driver", "Dummy", "--", f"--capture={out}"], 600, "CAPTURED")
    if a.export:
        templates()
        system, exe = ("windows", "Tamberlight.exe") if WINDOWS else ("linux", "Tamberlight.x86_64")
        out = ROOT / "build" / system
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        checked([g, "--headless", "--path", str(CLIENT), "--export-release", system, str(out / exe)], 1200)
        if not (out / exe).exists():
            sys.exit("export made no program")
        checked([str(out / exe), "--headless", "--", "--smoke"], 120, "SMOKE OK")
        print("playable build in", out)
    if a.run:
        subprocess.run([g, "--path", str(CLIENT)], check=True)


main()
