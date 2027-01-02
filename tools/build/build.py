#!/usr/bin/env python3
"""Builds the Rust library and puts it where Godot looks. Works on Linux and Windows.

  build.py              debug build, then let Godot import new files
  build.py --run        the same, then start the game
  build.py --smoke      the same, then start without a screen, fly on a real server, run every
                        client/*/tests/run.gd, and fail on any error. --part live does only what plays on a server,
                        and --part still only the rest, several at a time
  build.py --templates  the same, and fetch what Godot needs to export the game
  build.py --capture P  the same, then save one picture to P (needs xvfb-run and a Vulkan driver)
  build.py --views      the same, then count what each fixed view draws, and fail if one is over its budget
                        (client/look/lab/view_costs.gd; needs xvfb-run, a Vulkan driver and 10 GB of memory)
  build.py --export     release build and a playable folder in build/<system>, and the installer in
                        build/setup-<system>. On Linux this also packs
                        the game's files for Windows, in build/windows.pck, because compiling the
                        shaders ahead of time needs a Vulkan driver (and xvfb-run)
  build.py --export --pack build/windows.pck
                        the same with files that are already packed, on a machine without a driver

Godot is taken from $GODOT, then PATH, then downloaded to build/godot.
"""
import argparse, atexit, hashlib, json, os, platform, re, shutil, signal, stat, struct, subprocess, sys, tempfile, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import speech_model
from touches import tell

ROOT = Path(__file__).resolve().parents[2]
CLIENT = ROOT / "client"
VERSION = "4.8-stable"
BASE = f"https://github.com/godotengine/godot/releases/download/{VERSION}/"
WINDOWS = platform.system() == "Windows"
# Ubuntu 24.04 has 2.39.
NEWEST_GLIBC = 39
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
        return dest
    name = f"Godot_v{VERSION}_export_templates.tpz"
    tpz = ROOT / "build/godot" / name
    if not tpz.exists():
        fetch(name, tpz)
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(tpz) as z:
        for w in wanted:
            (dest / w).write_bytes(z.read("templates/" + w))
    tpz.unlink()  # over a gigabyte, and all that is needed from it is out
    return dest


def program(name):
    """One of our own that `library` has built for release."""
    return Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target")) / "release" / (name + (".exe" if WINDOWS else ""))


def library(release, more=()):
    cmd = ["cargo", "build", "-p", "tl-client", "-p", "tl-server", *more] + (["--release"] if release else [])
    subprocess.run(cmd, cwd=ROOT, check=True)
    names = ["tl_client.dll", "tamberlight-server.exe"] if WINDOWS else ["libtl_client.so", "tamberlight-server"]
    target = Path(os.environ.get("CARGO_TARGET_DIR", ROOT / "target"))
    (CLIENT / "bin").mkdir(exist_ok=True)
    for name in names:
        # Replace the file rather than write into it, in case a game is still using the old one.
        new = CLIENT / "bin" / (name + ".new")
        shutil.copy2(target / ("release" if release else "debug") / name, new)
        os.replace(new, CLIENT / "bin" / name)


def export(g, *how):
    """Runs Godot's export with a driver, so that it compiles the shaders."""
    checked(["xvfb-run", "-a", g, "--path", str(CLIENT), "--rendering-driver", "vulkan", "--audio-driver", "Dummy", *how], 1500, "baking_shaders")


def ready_shaders(pck):
    """How many shaders in the package are made already. The name of each is in the list at the end."""
    with pck.open("rb") as f:
        f.seek(32)
        f.seek(*struct.unpack("<Q", f.read(8)))
        return f.read().count(b".vulkan.cache")


def needs_no_runtime(program: Path):
    """A new Windows lacks Microsoft's C library, unless a game or program has brought it."""
    if b"vcruntime140" in program.read_bytes().lower():
        sys.exit(f"{program.name} needs VCRUNTIME140.dll, which a new PC does not have. See .cargo/config.toml.")


def pack_pictures():
    """Godot unpacks the pictures inside ship and cargo models, with import settings that git does not hold. Makes
    sure each is stored compressed on the graphics card (a quarter of the memory or less, and faster to draw),
    and with the best compression for the ship that players live in. Pictures of bumps get the kind made for them:
    the plain kind rounds gentle bumps off in squares, which show as blotches where a lamp shines on polished wood.
    True if Godot must import again."""
    changed = 0
    for f in CLIENT.glob("assets/*/*/*.jpg.import"):
        old = f.read_text("utf-8")
        if 'importer="texture"' not in old or "generator_parameters" not in old:
            continue
        new = old.replace("compress/mode=0", "compress/mode=2")
        if f.parent.name == "tern":  # BC7 takes 50 times as long to make as BC1, so not for every ship
            new = new.replace("compress/high_quality=false", "compress/high_quality=true")
        elif f.name.endswith("_nrm.jpg.import"):
            new = new.replace("compress/normal_map=0", "compress/normal_map=1")
        if new != old:
            f.write_text(new, "utf-8")
            changed += 1
    return changed > 0


def fresh_player():
    """Checks start as a new player, and never touch the real one's identity or saved world."""
    home = tempfile.mkdtemp(prefix="tamberlight-check-")
    atexit.register(shutil.rmtree, home, ignore_errors=True)
    return dict(os.environ, **{"APPDATA" if WINDOWS else "XDG_DATA_HOME": home})


# What an import says when pictures from an earlier one have been deleted since. The next import is clean.
GONE = re.compile(r"ERROR: (Unrecognized UID: \"uid://\w+\"\.|Can't find file 'uid://\w+' during file reimport\.|Condition \"f\.is_null\(\)\" is true\. Continuing\.)")


# The walk is at walking pace and takes 230 seconds on any computer.
WALK = 420
# All 1,535 files of the game together take Godot under three minutes on a machine of GitHub's.
STILL = 240
# How a program ends that somebody stops: with Ctrl+C on Windows, or a signal elsewhere.
STOPPED = (0xC000013A, -2, -15)


class Stopped(SystemExit):
    """Ended from outside, as when another check of the same group has failed. That says nothing about the game."""


def watched(cmd, seconds, still):
    """Runs Godot's import. Gives its exit code and what it said, or no code if it was stopped for saying nothing new for `still` seconds.

    Now and then it waits for one picture for ever, and says that one's name again every second."""
    with tempfile.TemporaryFile() as said:
        p = subprocess.Popen(cmd, stdout=said, stderr=subprocess.STDOUT)
        began = since = time.monotonic()
        last, code = b"", None
        while code is None:
            try:
                code = p.wait(min(2, still / 4))
            except subprocess.TimeoutExpired:
                said.seek(max(0, os.fstat(said.fileno()).st_size - 4000))
                line = said.read().strip().rpartition(b"\n")[2]
                now = time.monotonic()
                if line != last:
                    last, since = line, now
                if now - since > still or now - began > seconds:
                    p.kill()
                    p.wait()
                    break
        said.seek(0)
        return code, said.read().decode("utf-8", "replace")


def checked(cmd, seconds, must_say=None, env=None, forgive=None, still=None):
    """Godot often reports errors and still exits with 0, so read what it says. True if `forgive` had to overlook some, or
    to let it off for standing `still` that many seconds."""
    try:
        if still:
            code, text = watched(cmd, seconds, still)
            out = subprocess.CompletedProcess(cmd, code, text)
            if code is None:
                print(text, f"stood still or ran for over {seconds} seconds, so it was stopped", sep="\n", flush=True)
                return True if forgive else sys.exit("failed: the import stood still")
        else:
            out = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=seconds, env=env, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired as e:
        said = e.stdout or ""                         # bytes on Linux, text on Windows
        print(said if isinstance(said, str) else said.decode("utf-8", "replace"), flush=True)
        sys.exit(f"failed: still running after {seconds} seconds")
    print(out.stdout, flush=True)
    # "Unreferenced static string" and leak notes at exit are Godot's own.
    bad = [l for l in out.stdout.splitlines() if "SCRIPT ERROR" in l or "Parse Error" in l or l.startswith("ERROR:") or "panicked" in l]
    known = [l for l in bad if forgive and forgive.fullmatch(l.strip())]
    if known and len(known) == len(bad) and not out.returncode:
        return True
    if out.returncode in STOPPED:
        raise Stopped(f"stopped from outside: exit code {out.returncode}")
    if out.returncode or bad or (must_say and must_say not in out.stdout):
        sys.exit(f"failed: exit code {out.returncode}, {len(bad)} error lines" + (f", expected '{must_say}'" if must_say else ""))


def share(todo, part):
    """What still1 or still2 does of it: every other one, so that the long ones are shared too. Anyone else does all."""
    return todo[int(part[-1]) - 1::2] if part in ("still1", "still2") else todo


def ships_by_size():
    """The names of all ships, the one that takes longest to test first."""
    weight = {d.name: sum(f.stat().st_size for f in d.glob("*.glb")) for d in (CLIENT / "assets/ships").iterdir() if d.is_dir()}
    return sorted(weight, key=weight.get, reverse=True)


# Any one of these alone lets us ship a crate with its notice kept.
FREE = {"MIT", "Apache-2.0", "BSD-2-Clause", "BSD-3-Clause", "ISC", "Zlib", "0BSD", "CC0-1.0", "Unlicense", "Unicode-3.0",
        "Apache-2.0 WITH LLVM-exception", "BSL-1.0", "CDLA-Permissive-2.0", "MIT-0", "MPL-2.0"}


def allowed(expression):
    """True if a choice in this SPDX expression needs only licences in FREE."""
    text = expression.replace("/", " OR ")
    for name in sorted(FREE, key=len, reverse=True):
        text = re.sub(rf"(?<![\w.-]){re.escape(name)}(?![\w.-])(?! WITH)", "True", text)
    text = re.sub(r"[\w.-]*[A-Z][\w.-]*( WITH [\w.-]+)?", lambda m: m[0] if m[0] in ("True", "OR", "AND") else "False", text)
    return bool(eval(text.replace("OR", "or").replace("AND", "and"), {"__builtins__": {}}))


def needs_common_linux(program: Path):
    """A program built on a newer Linux can ask for a system library that players do not have yet."""
    newest = max((int(m[1]) for m in re.finditer(rb"GLIBC_2\.(\d+)", program.read_bytes())), default=0)
    if newest > NEWEST_GLIBC:
        sys.exit(f"{program.name} needs glibc 2.{newest}, and players may only have 2.{NEWEST_GLIBC}. Build on an older Linux.")


def licences(out, engine):
    """Writes the notices that must travel with the game, and stops if a crate's terms are not ones we accept."""
    out.mkdir()
    shutil.copy2(ROOT / "docs/LICENCES.md", out / "overview.md")
    for f in (CLIENT / "assets/fonts").glob("OFL*"):
        shutil.copy2(f, out)
    said = subprocess.run([engine, "--headless", "--path", str(CLIENT), "-s", str(ROOT / "tools/build/engine_licences.gd")], capture_output=True, encoding="utf-8", errors="replace", timeout=120).stdout
    if "END OF LICENCES" not in said:
        sys.exit("could not read the engine's licences")
    (out / "godot.txt").write_text(said[said.index("GODOT ENGINE"):], encoding="utf-8")
    host = next(l.split()[1] for l in subprocess.check_output(["rustc", "-vV"], text=True).splitlines() if l.startswith("host:"))
    meta = json.loads(subprocess.check_output(["cargo", "metadata", "--format-version", "1", "--filter-platform", host], cwd=ROOT, encoding="utf-8"))
    parts, bad = [], []
    for c in meta["packages"]:
        if c["source"] is None:
            continue
        terms = c["license"] or "none given"
        if not c["license"] or not allowed(terms):
            bad.append(f"{c['name']} {c['version']}: {terms}")
        folder = Path(c["manifest_path"]).parent
        texts = [f.read_text("utf-8", "replace") for f in sorted(folder.iterdir()) if f.is_file() and re.match("(licen[cs]e|copying|notice|unlicense)", f.name, re.I)]
        parts.append("\n".join([f"{c['name']} {c['version']}", f"Licence: {terms}", f"Source: {c['repository'] or 'crates.io'}", f"Authors: {', '.join(c['authors'])}", ""] + texts))
    if bad:
        sys.exit("these crates need a decision before we ship them:\n" + "\n".join(bad))
    (out / "rust-crates.txt").write_text(("\n\n" + "=" * 80 + "\n\n").join(parts), encoding="utf-8")


def import_again(model):
    """Forgets that Godot has imported this model, which it does not notice by itself."""
    for done in (CLIENT / ".godot/imported").glob(model.name + "-*.md5"):
        done.unlink()
    os.utime(model)


def unpacked_pictures(model):
    """The files that Godot unpacks the pictures inside a model to."""
    with model.open("rb") as f:
        head = f.read(20)
        inside = json.loads(f.read(struct.unpack("<I", head[12:16])[0]))
    for n, picture in enumerate(inside.get("images", [])):
        if "bufferView" in picture:
            yield model.with_name(f"{model.stem}_{picture.get('name') or n}.{picture['mimeType'].split('/')[1].replace('jpeg', 'jpg')}")


def models_without_pictures():
    """Has Godot import those models again whose unpacked pictures are gone although Godot's copy is there. That
    happens when only one of the two was kept, as a cache of the build machines did with the rover."""
    for how in CLIENT.glob("assets/**/*.glb.import"):
        if "embedded_image_handling=1" in how.read_text("utf-8"):
            model = how.with_suffix("")
            if model.exists() and not all(p.exists() for p in unpacked_pictures(model)):
                import_again(model)


def import_script_changed():
    """Has Godot import models again if the scripts that finish them or the materials have changed, which it does not notice itself.
    Returns what to call once they are imported."""
    now = hashlib.md5(b"".join((CLIENT / f).read_bytes().replace(b"\r", b"") for f in ("places/shades.gd", "places/shade_import.gd", "places/place_glow.gd", "assets/places/materials.json"))).hexdigest()
    last = CLIENT / ".godot/imported/shades.md5"
    if not last.exists() or last.read_text() != now:
        for how in CLIENT.glob("assets/**/*.glb.import"):
            if "shade_import.gd" in how.read_text(encoding="utf-8"):
                import_again(how.with_suffix(""))
    return lambda: last.write_text(now)


def windows_program(g, exe):
    """Godot's program for Windows with our icon and name in place of its own, which no export of packed files gives it.
    Exports a game with nothing in it, by the same preset, and keeps only the program."""
    with tempfile.TemporaryDirectory(prefix="tamberlight-program-") as made:
        empty = Path(made) / "empty"
        (empty / "boot").mkdir(parents=True)
        (empty / "project.godot").write_text('config_version=5\n[application]\nconfig/name="Tamberlight"\n')
        shutil.copy2(CLIENT / "boot/icon.ico", empty / "boot")
        presets = (CLIENT / "export_presets.cfg").read_text("utf-8")
        (empty / "export_presets.cfg").write_text(presets.replace("shader_baker/enabled=true", "shader_baker/enabled=false"), "utf-8")
        out = Path(made) / "Tamberlight.exe"
        checked([g, "--headless", "--path", str(empty), "--export-release", "windows", str(out)], 300)
        if not has_icon(out.read_bytes(), (CLIENT / "boot/icon.ico").read_bytes()):
            sys.exit("the program for Windows lacks the game's icon")
        shutil.copy2(out, exe)


def has_icon(program, ico):
    """True if the program holds every size of the icon."""
    sizes = (struct.unpack_from("<II", ico, 6 + 16 * i + 8) for i in range(struct.unpack_from("<H", ico, 4)[0]))
    return all(ico[at:at + long] in program for long, at in sizes)


def exported_for_trying(g):
    """The game as Godot exports it, without the shaders, which take long and need a graphics driver. Its release build is stricter than the tools."""
    templates()
    out = ROOT / "build/tried"
    shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)
    exe = out / "Tamberlight.x86_64"
    exported = CLIENT / ".godot/exported"
    shutil.rmtree(exported, ignore_errors=True)
    checked([g, "--headless", "--path", str(CLIENT), "--export-release", "linux", str(exe)], 600)
    shutil.rmtree(exported, ignore_errors=True)  # or the next real export would leave shaders out
    shutil.copy2(CLIENT / "bin/tamberlight-server", out)
    shutil.copytree(ROOT / "data", out / "data")
    return str(exe)


def main():
    sys.stdout.reconfigure(errors="replace")  # a Windows build machine cannot print every character Godot does
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for flag in ("run", "smoke", "views", "export", "release", "templates"):
        p.add_argument("--" + flag, action="store_true")
    p.add_argument("--capture", metavar="PNG")
    p.add_argument("--pack", metavar="PCK")
    p.add_argument("--part", choices=("live", "live1", "live2", "still", "still1", "still2"))
    a = p.parse_args()
    library(a.release or a.export, ["-p", "tl-update"] if a.export else [])
    g = godot()
    if a.run:
        try:
            speech_model.fetch()
        except OSError as e:
            print("no model for writing down speech, so that setting does nothing:", e)
    if a.templates:
        templates()
    # Godot crashes if it first meets the Rust library half way through an import, so list it beforehand.
    listed = CLIENT / ".godot/extension_list.cfg"
    if not listed.exists():
        listed.parent.mkdir(exist_ok=True)
        listed.write_text("res://tamberlight.gdextension\n")
    if not a.pack:
        models_without_pictures()
        imported = import_script_changed()
        for again in range(2):
            stale = checked([g, "--headless", "--path", str(CLIENT), "--import"], 1200, forgive=None if again else GONE, still=STILL)
            if not pack_pictures() and not stale:
                break
        imported()
    if a.smoke:
        # All of them, so that one fault does not hide the next until the next try.
        failed = []

        def tried(cmd, *rest):
            try:
                checked(cmd, *rest)
            except Stopped as e:  # no fault of its own, so the merge train is told of none
                print(e, flush=True)
                os._exit(1)
            except SystemExit as e:
                failed.append(f"{' '.join(cmd[4:] if cmd[0] == g else cmd[1:])}: {e}")
                print(failed[-1], flush=True)
                if os.environ.get("STOP_EARLY"):  # the merge train needs only the first, and waits for no other
                    print(tell(failed[-1]), flush=True)
                    os._exit(1)

        def script(path, *rest, seconds=900):
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://" + path, *(("--", *rest) if rest else ())], seconds)

        # Any folder can have tests/run.gd: a SceneTree script that quits with 1 on failure.
        still = {t.relative_to(CLIENT).as_posix(): t for t in sorted(CLIENT.glob("*/tests/run.gd")) if t.parts[-3] != "ships"}
        live = [path for path, t in still.items() if "tamberlight-server" in t.read_text("utf-8")]
        # The plays are shared between live1 and live2, which take about as long as each other.
        if a.part in (None, "live", "live1"):
            # These play on a real server, in real time. Anything beside them makes it stall for a second and more,
            # and then a player misses what is only on offer for a moment.
            tried([g, "--headless", "--path", str(CLIENT), "--", "--smoke"], 120, "SMOKE OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://test/tests/live.gd"], 180, "TEST MODE OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://boot/tests/interdiction.gd"], 300, "INTERDICTION OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://boot/tests/follow_lights.gd"], 180, "FOLLOW LIGHTS OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://fight/tests/try_row.gd"], 90, "TRY ROW OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "--", "--walkabout"], WALK, "WALKABOUT OK", fresh_player())
        if a.part in (None, "live", "live2"):
            # On Linux as on a slow computer, where the key once went to the wrong door. That failed on Windows now and then.
            slow = ["--max-fps", "8"] if sys.platform == "linux" else []
            tried([g, "--headless", "--path", str(CLIENT), *slow, "-s", "res://boot/tests/spacewalk.gd"], 240, "SPACEWALK OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://engineering/tests/live.gd"], 180, "HATCHES OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://boot/tests/first_day.gd"], 300, "FIRST DAY OK", fresh_player())
            tried([g, "--headless", "--path", str(CLIENT), "-s", "res://boot/tests/rover.gd"], 120, "ROVER OK", fresh_player())
            for path in live:
                script(path, seconds=300)
            # Every row of the test mode's list, in the game as players get it. Once is enough, and Linux has the time.
            # A script that calls what only Godot's tools forgive stopped a release, with every other check green.
            if sys.platform == "linux":
                try:
                    exe = exported_for_trying(g)
                except SystemExit as e:
                    sys.exit(f"failed: the export: {e}")
                tried([exe, "--headless", "--", "--try-all"], 480, "TRY ALL OK", fresh_player())
        if a.part in (None, "still", "still1", "still2"):
            # Whoever is free takes the next. The Meridian's one great cabin takes as long as all other ships, so she goes in parts.
            ships = [("ships/tests/run.gd", "meridian", f"sight={how}") for how in ("shut", "open", "mixed", "none")]
            # The short ones come first, because most faults show there.
            todo = [(path,) for path in still if path not in live] + ships + [("ships/tests/run.gd", ship) for ship in ships_by_size() if ship != "meridian"]
            with ThreadPoolExecutor(min(4, os.cpu_count() or 1)) as many:
                list(many.map(lambda what: script(*what), share(todo, a.part)))
        if failed:
            sys.exit(tell(", ".join(failed)))
    if a.capture:
        out = Path(a.capture).resolve()
        checked(["xvfb-run", "-a", g, "--path", str(CLIENT), "--resolution", "1280x720", "--audio-driver", "Dummy", "--", f"--capture={out}"], 600, "CAPTURED", fresh_player())
    if a.views:
        # One at a time, because drawing without a graphics card needs more memory with every view.
        names = re.findall(r'^\t"(\w+)": \{"set"', (CLIENT / "look/speed_views.gd").read_text(), re.M)
        bad = [] if names else ["no views found"]
        result, log = ROOT / "build/view.txt", ROOT / "build/view.log"
        for name in names:
            result.unlink(missing_ok=True)
            with log.open("w") as said:
                run = subprocess.Popen(["xvfb-run", "-a", g, "--path", str(CLIENT), "--fixed-fps", "30", "--rendering-driver", "vulkan", "--audio-driver", "Dummy",
                    "-s", "res://look/lab/view_costs.gd", "--", f"shots={name}", f"result={result}"], stdout=said, stderr=said, start_new_session=True,
                    env={**os.environ, "MALLOC_ARENA_MAX": "1"})  # needs less memory
                # Its answer counts, not its end: with little memory left it can hang as it closes.
                until = time.time() + 900
                while run.poll() is None and not result.exists() and time.time() < until:
                    time.sleep(1)
                try:
                    run.wait(15)
                except subprocess.TimeoutExpired:
                    os.killpg(run.pid, signal.SIGKILL)
                    run.wait()
            over, _, row = result.read_text().partition("\n") if result.exists() else ("", "", "")
            print(row or log.read_text(errors="replace")[-3000:], flush=True)
            if over != "0" or not row:
                bad.append(name)
        if bad:
            sys.exit("over budget, or not counted: " + "; ".join(bad))
    if a.export:
        templates()
        system, exe = ("windows", "Tamberlight.exe") if WINDOWS else ("linux", "Tamberlight.x86_64")
        out = ROOT / "build" / system
        shutil.rmtree(out, ignore_errors=True)
        out.mkdir(parents=True)
        if a.pack:
            # The same three files that Godot's own export writes.
            if WINDOWS:
                windows_program(g, out / exe)
            else:
                shutil.copy2(templates() / "linux_release.x86_64", out / exe)
            shutil.copy2(a.pack, out / "Tamberlight.pck")
            lib = "tl_client.dll" if WINDOWS else "libtl_client.so"
            shutil.copy2(CLIENT / "bin" / lib, out / lib)
        else:
            # Godot remembers what it has exported, and then leaves the shaders of all that out of the next pack.
            # Players would wait for them to be made, and see the game stop, the first time they start it.
            for how in (["--export-release", system, str(out / exe)], ["--export-pack", "windows", str(ROOT / "build/windows.pck")]):
                shutil.rmtree(CLIENT / ".godot/exported", ignore_errors=True)
                export(g, *how)
            packs = [out / "Tamberlight.pck", ROOT / "build/windows.pck"]
            shaders = [ready_shaders(p) for p in packs]
            print("shaders made already:", shaders)
            if min(shaders) < 100 or len(set(shaders)) > 1:
                sys.exit("a package lacks shaders, so the game would stop to make them while people play")
            # Smaller, and the same in the next release where nothing changed.
            subprocess.run([program("tl-release"), "tidy", *packs], check=True)
        if not (out / exe).exists():
            sys.exit("export made no program")
        server = "tamberlight-server" + (".exe" if WINDOWS else "")
        shutil.copy2(CLIENT / "bin" / server, out / server)
        setup = ROOT / "build" / f"setup-{system}" / ("Tamberlight-Setup.exe" if WINDOWS else "tamberlight-setup")
        setup.parent.mkdir(exist_ok=True)
        shutil.copy2(program("tamberlight-setup"), setup)
        if WINDOWS:
            for made in (setup, out / server, out / "tl_client.dll"):
                needs_no_runtime(made)
        else:
            subprocess.run(["strip", setup], check=True)
            shutil.copy2(program("tl-release"), setup.parent)
            for made in (setup, setup.parent / "tl-release", out / server, *out.glob("*.so")):
                needs_common_linux(made)
        shutil.copytree(ROOT / "data", out / "data")
        shutil.copytree(speech_model.fetch(), out / "speech")
        shutil.copy2(ROOT / "tools/build/how_to_play.txt", out / "HOW TO PLAY.txt")
        commit = subprocess.check_output(["git", "log", "-1", "--format=%cs %h"], cwd=ROOT, text=True).strip()
        (out / "version.txt").write_text(commit + "\n")
        licences(out / "licences", g)
        checked([str(out / exe), "--headless", "--", "--smoke"], 120, "SMOKE OK", fresh_player())
        checked([str(out / exe), "--headless", "--", "--walkabout"], WALK, "WALKABOUT OK", fresh_player())
        checked([str(out / exe), "--headless", "--", "--try-all"], 480, "TRY ALL OK", fresh_player())
        log = out / "frame-rate.txt"
        if "Graphics card:" not in log.read_text("utf-8"):
            sys.exit("the frame rate log is empty")
        log.unlink()
        print("playable build in", out)
    if a.run:
        subprocess.run([g, "--path", str(CLIENT)], check=True)


if __name__ == "__main__":
    main()
