"""Start a real Minecraft client inside a private Linux display, locally or via WSL2.

The host prepares a case exactly as for the native launcher. The guest copies it
into a temporary directory on Linux and returns only evidence and saved config.
No fallback to the host desktop. This isolates I/O, not untrusted mod code.
"""
from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import shutil
import subprocess
import sys
import tempfile
from urllib.request import urlopen

MARKER = "HALO ISOLATED Xvfb"


def configure(parser):
    parser.add_argument("--runtime", choices=["isolated", "windows"], default="isolated",
                        help="default: Linux/Xvfb (WSL2 on Windows); windows explicitly uses the desktop")
    parser.add_argument("--wsl-distro", default="Ubuntu", help="WSL distribution with Xvfb and Linux JDKs")
    parser.add_argument("--linux-root", default="/", help="optional Linux prefix for unpacked Xvfb/JDK packages")
    parser.add_argument("--offline", action="store_true", help="no Gradle or Linux library downloads")


@dataclass(frozen=True)
class Settings:
    wsl_distro: str
    linux_root: str
    offline: bool


def settings(args):
    return Settings(args.wsl_distro, args.linux_root, args.offline) if args.runtime == "isolated" else None


def validate(args):
    if args.runtime == "windows" and os.name != "nt":
        raise ValueError("native Windows runtime requires Windows")
    if os.name != "nt" and not sys.platform.startswith("linux"):
        raise ValueError("isolated runtime requires Linux or WSL2")


def native_library(cache, artifact, offline):
    """Resolve a Linux-only library from the verified client's Mojang manifest."""
    sha = artifact["sha1"]
    name = Path(artifact["path"]).name
    if (not name.endswith(".jar") or len(sha) != 40 or any(c not in "0123456789abcdef" for c in sha)):
        raise ValueError("Invalid Linux library metadata")
    dest = cache / sha / name
    if dest.is_file():
        if hashlib.sha1(dest.read_bytes()).hexdigest() != sha:
            raise ValueError(f"Corrupt Linux library: {dest}")
        return dest
    if offline:
        raise FileNotFoundError(f"Missing Linux library: {dest}; prepare once without --offline")
    url = artifact["url"]
    if not url.startswith("https://libraries.minecraft.net/"):
        raise ValueError(f"Unexpected Linux library source for {name}")
    with urlopen(url, timeout=40) as response:
        content = response.read()
    if hashlib.sha1(content).hexdigest() != sha:
        raise ValueError(f"Wrong Linux library hash: {name}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        source = Path(tmp) / name
        source.write_bytes(content)
        source.replace(dest)
    return dest


def linux_path(path):
    if isinstance(path, PureWindowsPath):
        if not path.is_absolute() or len(path.drive) != 2 or not path.drive[0].isalpha():
            raise ValueError(f"Expected a local drive mounted under /mnt: {path}")
        return "/mnt/" + path.drive[0].lower() + path.as_posix()[2:]
    return str(path)


def game_java(mc):
    if mc.startswith("26."):
        return 25
    return 17 if mc in ("1.20.1", "1.20.4") else 21


def launch(folder, args, settings, timeout, *, fml=None):
    mc = args[args.index("--version") + 1]
    major = game_java(mc)
    args = list(args)
    spec = dict(args=args, java=major, timeout=timeout, prefix=settings.linux_root)
    cp = args.index("-cp") + 1
    spec["libraries"] = [linux_path(Path(p).resolve()) for p in args[cp].split(os.pathsep)]
    if fml:
        # FML resolves some jars by Maven path. Keep only the manifest in the report;
        # never retain a second copy of the patched game for each test case.
        spec["fml"] = {rel: [linux_path(src), hashlib.sha256(src.read_bytes()).hexdigest()]
                       for rel, src in fml.items()}
    spec["mods"] = hashes(folder)
    assets = args.index("--assetsDir") + 1
    args[assets] = linux_path(Path(args[assets]).resolve())
    args[cp] = "<linux-classpath>"
    (folder / "isolated.json").write_text(json.dumps(spec, indent=2), encoding="utf8")
    command = ["/usr/bin/python3", "-I", linux_path(Path(__file__).resolve()), linux_path(folder.resolve())]
    if os.name == "nt":
        command = ["wsl.exe", "-d", settings.wsl_distro, "--exec", *command]
    log = folder / "run.log"
    with log.open("wb") as stream:
        proc = subprocess.run(command, cwd=folder, stdout=stream, stderr=subprocess.STDOUT,
                              timeout=timeout + 180, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    output = log.read_text(encoding="utf8", errors="replace")
    if MARKER not in output:
        raise ValueError("Isolated runtime unavailable; check Linux JDK, namespaces, Xvfb and run.log")
    if proc.returncode == 0 and "OpenAL initialized on device No Output" not in output:
        raise ValueError("No evidence of null audio in isolated client")
    return proc.returncode


def hashes(folder):
    return {p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in (folder / "mods").glob("*.jar")}


# unshare isolates abstract X11 sockets as well as the filesystem mount. WSLg
# sockets and the user's PulseAudio/Wayland environment must never be inherited.
ISOLATE = r"""
set -eu
mount --make-rprivate /
if [ "$PREFIX" != / ]; then
    mount -t overlay -o "lowerdir=$PREFIX/usr/bin:/usr/bin" overlay /usr/bin
fi
[ -d /tmp/.X11-unix ] || mkdir -m 1777 /tmp/.X11-unix
mount -t tmpfs -o mode=1777 tmpfs /tmp/.X11-unix
if [ -d /mnt/wslg ]; then mount -t tmpfs tmpfs /mnt/wslg; fi
ip link set lo up
command -v Xvfb >/dev/null
command -v xauth >/dev/null
exec xvfb-run -a -n 142 -e ./xvfb.log -s "-screen 0 1280x720x24 -nolisten tcp -noreset" \
    /bin/bash -ec '
        test "$DISPLAY" != :0
        test -S "/tmp/.X11-unix/X${DISPLAY#:}"
        echo "HALO ISOLATED Xvfb $DISPLAY"
        exec "$@"
    ' halo "$@"
"""


def stage_fml(work, libraries):
    root = (work / "fml-libraries").resolve()
    for rel, (source, expected) in libraries.items():
        if (not rel.endswith(".jar") or "\\" in rel or ":" in rel
                or any(part in ("", ".", "..") for part in rel.split("/"))):
            raise ValueError(f"Invalid FML library path: {rel}")
        dest = (root / rel).resolve()
        if not dest.is_relative_to(root):
            raise ValueError(f"Invalid FML library path: {rel}")
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, dest)
        if hashlib.sha256(dest.read_bytes()).hexdigest() != expected:
            raise ValueError(f"FML library hash mismatch: {rel}")


def guest_command(spec, work, env):
    jdk = f"usr/lib/jvm/java-{spec['java']}-openjdk-amd64/bin/java"
    java = Path(env["PREFIX"]) / jdk
    if not java.is_file():
        java = Path("/") / jdk
    if not java.is_file():
        raise FileNotFoundError(f"Linux JDK {spec['java']} not found: {java}")
    args = spec["args"]
    libraries = work / "libraries"
    libraries.mkdir()
    jars = []
    for index, item in enumerate(spec["libraries"]):
        src = Path(item)
        target = libraries / str(index) / src.name
        target.parent.mkdir()
        shutil.copyfile(src, target)
        jars.append(str(target))
    args[args.index("-cp") + 1] = ":".join(jars)
    args[args.index("--gameDir") + 1] = str(work)
    for i, value in enumerate(args):
        if value.startswith("-Dhalo.jar="):
            args[i] = "-Dhalo.jar=" + str(work / "mods" / PureWindowsPath(value.partition("=")[2]).name)
        if value.startswith("-Dfabric.client.gametest.testModResourcesPath="):
            args[i] = "-Dfabric.client.gametest.testModResourcesPath=" + str(work / "testresources")
    return ["unshare", "-Urnm", "--", "/bin/bash", "-ec", ISOLATE, "halo",
            "timeout", "-k", "12", str(spec["timeout"]), str(java), "-Duser.home=" + env["HOME"], *args]


def guest(folder):
    if not sys.platform.startswith("linux"):
        raise ValueError("Linux guest required")
    spec = json.loads((folder / "isolated.json").read_text(encoding="utf8"))
    prefix = Path(spec["prefix"])
    if not prefix.is_absolute() or not prefix.is_dir():
        raise ValueError("Expected an absolute Linux tools prefix")
    with tempfile.TemporaryDirectory(prefix="halo-", dir="/tmp") as tmp:
        work = Path(tmp)
        for name in ("mods", "config", "saves", "testresources", "shaderpacks"):
            if (folder / name).is_dir():
                shutil.copytree(folder / name, work / name)
        stage_fml(work, spec.get("fml", {}))
        shutil.copyfile(folder / "options.txt", work / "options.txt")
        if hashes(work) != spec["mods"]:
            raise ValueError("Installed mod hash mismatch")
        for name in ("home", "runtime"):
            (work / name).mkdir(mode=0o700)
        env = dict(HOME=str(work / "home"), USER="halo", LANG="C.UTF-8", XDG_RUNTIME_DIR=str(work / "runtime"),
                   PATH="/usr/bin:/bin:/usr/sbin:/sbin", PREFIX=str(prefix),
                   LIBGL_ALWAYS_SOFTWARE="1", GALLIUM_DRIVER="llvmpipe", LP_NUM_THREADS="4",
                   ALSOFT_DRIVERS="null", SDL_AUDIODRIVER="dummy", PULSE_SERVER="unix:/nonexistent")
        if prefix != Path("/"):
            env["LD_LIBRARY_PATH"] = str(prefix / "usr/lib/x86_64-linux-gnu")
        command = guest_command(spec, work, env)
        result = subprocess.run(command, cwd=work, env=env)
        for name in ("screenshots", "crash-reports", "config"):
            if (work / name).is_dir():
                shutil.copytree(work / name, folder / name, dirs_exist_ok=True)
        if (work / "xvfb.log").exists():
            shutil.copyfile(work / "xvfb.log", folder / "xvfb.log")
        return result.returncode


if __name__ == "__main__":
    sys.exit(guest(Path(sys.argv[1])))
