"""Trusted, explicit per-installation native profiles for halo.py verify."""
from dataclasses import dataclass
from pathlib import Path
import json
import subprocess
from types import SimpleNamespace
import zipfile

import fml_smoke
import halo


@dataclass(frozen=True)
class Case:
    instance: Path
    mode: str
    mods: tuple[Path, ...]
    pack: Path | None = None

    def describe(self):
        names = ", ".join(p.name for p in self.mods)
        suffix = ":" + self.pack.name if self.pack else ""
        return f"{self.mode}{suffix} [{names}]"


def load(path, targets):
    if not path:
        return {}
    installs = json.loads(path.read_bytes(), object_pairs_hook=halo.unique)
    if not isinstance(installs, dict) or not installs:
        raise ValueError("Expected a non-empty --native map keyed by Forge/NeoForge target")
    for name, cfg in installs.items():
        if name not in targets or targets[name]["family"] not in halo.FML:
            raise ValueError(f"Unknown or non-native target in --native: {name}")
        if targets[name]["family"] == "neoforge-modern":
            raise ValueError(f"{name}: 26.x needs a Java 25 native probe, not the legacy Java 21 driver")
        if not isinstance(cfg, dict) or set(cfg) - {"instance", "bare", "split", "edit", "graphics"}:
            raise ValueError(f"{name}: invalid native profile keys")
    return installs


def plan(args, name, cfg, graphics):
    if args.runtime != "isolated" or args.baseline:
        raise ValueError("Native profiles require isolated runtime without --baseline")
    base = args.native.resolve().parent

    def path(value):
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f"{name}: expected an explicit native path")
        return (base / value).resolve()

    def jars(items):
        if not isinstance(items, list) or not items:
            raise ValueError(f"{name}: expected a non-empty list of native jars")
        return tuple(path(item) for item in items)

    instance = path(cfg.get("instance"))
    cases = []

    def add(mode, mods, pack=None):
        names = {m.name.lower() for m in mods}
        if (len(names) != len(mods) or any(m.suffix != ".jar" for m in mods)
                or any(n.startswith(("fabric-", "modmenu-", "blue-archive-halo-", "halo-probe")) for n in names)):
            raise ValueError(f"{name}: duplicate or foreign jar in native {mode}")
        cases.append(Case(instance, mode, mods, pack))

    modes = list(args.mode or (["bare", "direct"] + (["full"] if "edit" in cfg else [])))
    if graphics and "bare" not in modes:
        modes.insert(0, "bare")
    for mode in modes:
        if mode == "menu":
            raise ValueError("Mod Menu is Fabric-only; native full tests both GUI entry points")
        if mode == "full":
            if not isinstance(cfg.get("edit"), list) or not cfg["edit"]:
                raise ValueError(f"{name}: no native edit profiles")
            for group in cfg["edit"]:
                add("edit", jars(group))
        elif mode == "bare":
            add("headless", jars(cfg.get("bare")))
            if "split" in cfg:
                add("headless", jars(cfg["split"]))
        else:
            add("direct", jars(cfg.get("bare")))
    if graphics:
        mods = jars(cfg.get("bare")) + jars(cfg.get("graphics"))
        add("iris-off", mods)
        for pack in args.pack:
            add("shader", mods, pack)
    return cases


def run(args, target, cases, binary, sha, folder):
    for i, case in enumerate(cases, 1):
        leaf = folder / f"{i:02d}-{case.mode}"
        (leaf / "mods").mkdir(parents=True)
        (leaf / "config").mkdir()
        options = SimpleNamespace(instance=case.instance, cache=Path.home() / ".gradle/caches",
                                  mode=case.mode, pack=case.pack, mod=case.mods, offline=args.offline,
                                  wsl_distro=args.wsl_distro, linux_root=args.linux_root)

        def launch():
            for jar in case.mods:
                if not jar.is_file():
                    raise FileNotFoundError(f"Missing native dependency: {jar}")
            return fml_smoke.launch(leaf, options, target, binary)

        try:
            fml_smoke.record(leaf, target, binary, case.mode, case.mods, case.pack, launch,
                             expected=sha, standalone=False)
        except (OSError, ValueError, KeyError, TypeError, IndexError, zipfile.BadZipFile, subprocess.SubprocessError):
            # Only continue if the runner recorded the failed attempt.
            if not (leaf / "case.json").is_file():
                raise
