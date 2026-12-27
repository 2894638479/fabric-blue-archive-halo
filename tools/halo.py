#!/usr/bin/env python3
"""Check the source layout and run the correct Gradle build for a registered target."""
import argparse
import json
import os
from pathlib import Path
import random
import re
import subprocess
import sys
import time
import zipfile

import widener

ROOT = Path(__file__).resolve().parents[1]
FML_YARN = {"neoforge-yarn": "neoforge", "forge-yarn": "forge"}
FML_MODERN = {"neoforge-modern": "neoforge", "forge-modern": "forge"}
FML = {**FML_YARN, **FML_MODERN}
MODERN = {"fabric-modern", *FML_MODERN}
BUILDS = {"fabric-modern": ".", "fabric-legacy": "builds/fabric-legacy",
          **{family: "builds/" + family for family in FML_MODERN},
          **{family: "builds/" + loader for family, loader in FML_YARN.items()}}
PACKAGE = "io/github/u2894638479/bahalo"
UI_MARKER = "META-INF/kotlinmcui/entries"
LEGACY_MARKER = "META-INF/services/io.github.u2894638479.kotlinmcui.entry.DslEntryGui"


def properties(path):
    return dict(line.split("=", 1) for line in path.read_text(encoding="utf-8").splitlines()
                if "=" in line and not line.startswith("#"))


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key: {key}")
        result[key] = value
    return result


def neo_host(target):
    return "fml2" if target["fmlMajor"] == "2" else "current"


def forge_bus(t):
    return "typed" if int(t["fmlMajor"]) >= 56 else "classic"


def valid_forge_pack(major, formats):
    if not isinstance(formats, dict):
        return False
    if major == "47":
        return formats == {"pack_format": 15}
    if int(major) >= 59:
        lo, hi = formats.get("min_format"), formats.get("max_format")
        if set(formats) != {"min_format", "max_format"}:
            return False
    else:
        span = formats.get("supported_formats")
        if not isinstance(span, list) or len(span) != 2:
            return False
        lo, hi = span
        if formats != {"pack_format": lo, "supported_formats": span}:
            return False
    return type(lo) is type(hi) is int and 0 < lo < hi


def requires_phase_rules(t):
    return (t["family"] in FML_YARN and (t.get("renderHook") == "entity-120"
            or (t["loader"] == "forge" and t.get("renderHook") in {"entity", "state"})))


def check_sources(src, target):
    fml = target["family"] in FML
    modern = target["family"] in MODERN
    family = src / "families" / ("fabric-modern" if modern else "fabric-legacy") / "client"
    loader = src / "loaders" / target["loader"]
    adapter = src / "adapters" / target["adapter"]
    roots = [src / "core", src / "common", family, adapter / "client"]
    required = [src / "core" / "kotlin" / PACKAGE / "config/RingShare.kt",
                src / "core" / "kotlin" / PACKAGE / "render/RingGeometry.kt",
                src / "common" / "kotlin" / PACKAGE / "config/Config.kt",
                adapter / "main/resources/bahalo.accesswidener"]
    roots.append(loader)
    if fml:
        if not modern:
            if requires_phase_rules(target):
                required.append(src / "loaders/fml/phase.accesswidener")
            roots.append(src / "loaders/fml")
            required.append(src / "loaders/fml/kotlin" / PACKAGE / "FmlClient.kt")
        if target["loader"] == "neoforge":
            host = loader / "host" / neo_host(target)
            roots.append(host)
            required.append(host / "kotlin" / PACKAGE / "NeoHost.kt")
            stages = ("modern",) if modern else ("enum", "typed", "queued")
        else:
            required.append(loader / "resources/pack.mcmeta")
            bus = loader / "bus" / forge_bus(target)
            roots.append(bus)
            required.append(bus / "kotlin" / PACKAGE / "ForgeEvents.kt")
            api = loader / ("stages/modern" if modern else "yarn")
            if not modern:
                roots.append(api)
                if forge_bus(target) == "typed":
                    roots.append(bus / "yarn")
                    required.append(bus / "yarn/kotlin" / PACKAGE / "RenderBus.kt")
            required.append(api / "kotlin" / PACKAGE / "ForgeMods.kt")
            profile = target.get("renderHook")
            if modern:
                stages = ("modern",)
            elif profile in {"entity", "entity-120"}:
                stages = ("event",)
            elif profile in {"queued", "queued-setup"}:
                stages = ("queued",)
            else:
                stages = ("pass",)
        if target.get("levelStage") not in stages:
            raise ValueError(f"missing or unknown {target['loader']} levelStage")
        stage = loader / "stages" / target["levelStage"]
        roots.append(stage)
        required.append(stage / "kotlin" / PACKAGE / "BeaconStage.kt")
        if target["loader"] == "forge" and target["levelStage"] == "queued":
            required.append(stage / "yarn.tiny")
        if target["levelStage"] == "pass":
            required += [stage / "java" / PACKAGE / "mixin/BeaconPassMixin.java",
                         stage / "resources/bahalo-pass.json"]
        descriptor = "neoforge.mods.toml" if target["loader"] == "neoforge" else "mods.toml"
        required.extend([loader / "resources/META-INF" / descriptor,
                         loader / "kotlin" / PACKAGE / "Entry.kt"])
    else:
        required.extend([loader / "kotlin" / PACKAGE / name for name in ("ModMenuEntry.kt", "ConfigDirectory.kt")])
    if not modern:
        profiles = json.loads((family.parent / "hooks.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
        profile = target.get("renderHook")
        if not isinstance(profile, str) or not re.fullmatch("[a-z0-9-]+", profile) or profile not in profiles:
            raise ValueError("missing or unknown legacy renderHook")
        parts = profiles[profile]
        if not isinstance(parts, list) or not parts or not all(
                isinstance(part, str) and re.fullmatch("[a-z0-9-]+", part) for part in parts):
            raise ValueError(f"invalid renderHook parts: {profile}")
        if len(parts) != len(set(parts)):
            raise ValueError(f"duplicate renderHook part: {profile}")
        for part in parts:
            hooks = family.parent / "hooks" / part
            if not hooks.is_dir():
                raise ValueError(f"missing renderHook part: {part}")
            roots.append(hooks)
        if fml:
            if (target.get("levelStage") == "queued") != ("queued" in parts):
                raise ValueError("levelStage must match queued rendering")
            queued = "queued" in parts
            support = src / "loaders/fml" / ("queued" if queued else "buffered")
            roots.append(support)
            required.append(support / "kotlin" / PACKAGE / ("RenderHooks.kt" if queued else "BufferedBeacons.kt"))
        if "argb" in parts:
            # A wrong or missing world hook can silently drop cached beacons.
            if len({"buffered", "queued"}.intersection(parts)) != 1:
                raise ValueError(f"expected one render output in {profile}")
            if "queued" in parts:
                required.append(family.parent / "hooks/queued/java" / PACKAGE / "mixin/QueuedWorldMixin.java")
                if not fml:
                    required.append(family.parent / "hooks/queued/fabric/kotlin" / PACKAGE / "QueuedWorld.kt")
            elif not fml:
                required.append(family.parent / "hooks/buffered/fabric/kotlin" / PACKAGE / "BufferedWorld.kt")
        if not fml:
            roots += [root / "fabric" for root in roots if (root / "fabric").is_dir()]
        legacy_sources = [
            f"kotlin/{PACKAGE}/Entry.kt", f"kotlin/{PACKAGE}/RenderHooks.kt",
            f"kotlin/{PACKAGE}/ChunkPass.kt", f"kotlin/{PACKAGE}/RingLayer.kt",
            f"kotlin/{PACKAGE}/render/BeaconHaloRenderer.kt",
            f"java/{PACKAGE}/mixin/PlayerEntityRendererMixin.java",
            f"java/{PACKAGE}/mixin/BackgroundRendererMixin.java",
        ]
        if "pipeline" in parts:
            legacy_sources.append(f"kotlin/{PACKAGE}/LayerFactory.kt")
            if not fml:
                legacy_sources.append(f"kotlin/{PACKAGE}/IrisPresence.kt")
        for rel in legacy_sources:
            if not any((root / rel).is_file() for root in roots):
                raise ValueError(f"missing {rel} in {profile}")
    else:
        if "renderHook" in target:
            raise ValueError("legacy renderHook on modern target")
        if not fml:
            roots.append(family / "fabric")
            required.append(family / "fabric/kotlin" / PACKAGE / "FabricClient.kt")
        required.extend([family / "kotlin" / PACKAGE / "ModernClient.kt",
                         family / "kotlin" / PACKAGE / "HaloPipeline.kt",
                         family / "kotlin" / PACKAGE / "render/BeaconHaloRenderer.kt",
                         adapter / "client/java" / PACKAGE / "mixin/LevelRendererMixin.java",
                         family / "java" / PACKAGE / "mixin/RenderSetupMixin.java"])
    if not any((root / "resources/blue-archive-halo-client.mixin.json").is_file() for root in roots):
        raise ValueError(f"missing mixin configuration for {target['family']}")
    gui = src / "gui"
    required.append(gui / "kotlin" / PACKAGE / "GuiEntry.kt")
    required.append(gui / "resources" / UI_MARKER)
    for path in required:
        if not path.is_file():
            raise ValueError(f"missing {path}")
    # Check only roots compiled together. Two different MC adapters may intentionally
    # define the same class; neither may shadow a shared source or resource.
    owners = {}
    for root in roots + [gui]:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix not in (".kt", ".java", ".json", ".png"):
                continue
            relative = path.relative_to(root).as_posix()
            if (relative.startswith("fabric/") or (root == loader and relative.startswith(("stages/", "bus/")))
                    or (root == src / "loaders/fml" and relative.startswith("buffered/"))):
                continue  # only selected loader-specific roots are compiled
            if relative in owners:
                raise ValueError(f"duplicate source: {owners[relative]} and {path}")
            owners[relative] = path
            if path.suffix not in (".kt", ".java"):
                continue
            body = path.read_text(encoding="utf-8")
            if root == src / "core" and re.search(r"(?m)^\s*import (net\.|com\.mojang\.)", body):
                raise ValueError(f"game dependency in core: {path}")
            if fml and re.search(r"(?m)^\s*import (net\.fabricmc|com\.terraformersmc|"
                                 r"thedarkcolour\.kotlinforforge|dev\.nyon\.klf)\.", body):
                raise ValueError(f"foreign loader dependency in FML target: {path}")
            if root != gui and path != loader / "kotlin" / PACKAGE / "ModMenuEntry.kt" and re.search(r"(?m)^\s*import .*\.(kotlinmcui|modmenu)\.", body):
                raise ValueError(f"GUI dependency outside GUI: {path}")


def release_enabled(target, props):
    if target.get("family") in FML:
        import fml
        return fml.release_enabled(target, props)
    # A graphical backend is optional. Require explicit review of the public
    # Core/Headless pair for this exact MC version, not just a broad loader range.
    core = props.get("kotlinmcui_version")
    pins = [props.get(key, "") for key in ("kotlinmcui_headless_sha256", "kotlinmcui_headless_bundle_sha256")]
    if (not core or core != props.get("kotlinmcui_headless_reviewed_core")
            or target.get("minecraft") not in props.get("kotlinmcui_headless_minecraft", "").split(",")
            or pins[0] == pins[1] or not all(re.fullmatch(r"[0-9a-f]{64}", p) for p in pins)):
        return False
    for key in ("modMenu", "backend"):
        if key == "backend" and key not in target:
            continue
        if not isinstance(target.get(key), str) or not target[key].strip():
            return False
    if ("nativeReview" in target or target.get("releaseReady") is not True or target.get("family") not in BUILDS
            or target.get("loader") != "fabric"
            or not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", target.get("adapter", ""))):
        return False
    if target["family"] == "fabric-legacy":
        digest = target.get("widenerSha256")
        return (str(target.get("yarn")).startswith(target["minecraft"] + "+")
                and isinstance(digest, str) and bool(re.fullmatch(r"[0-9a-f]{64}", digest)))
    return not target.get("yarn")


def check(root):
    targets = json.loads((root / "gradle/targets.json").read_text(encoding="utf-8"), object_pairs_hook=unique)
    props = properties(root / "gradle.properties")
    if not props.get("kotlinmcui_version"):
        raise ValueError("missing KotlinMCUI Core pin")
    if not isinstance(targets, dict) or not targets:
        raise ValueError("empty target registry")
    if any(p.is_file() for p in (root / "src/client").rglob("*")):
        raise ValueError("unassigned source in src/client; choose common, family or adapter")
    for name, target in targets.items():
        if not isinstance(target, dict):
            raise ValueError(f"invalid target: {name}")
        family = target.get("family")
        loader = FML.get(family, "fabric")
        if (not re.fullmatch(loader + r"-[0-9]+(?:\.[0-9]+)+", name) or target.get("loader") != loader
                or name != f"{loader}-{target.get('minecraft')}" or family not in BUILDS):
            raise ValueError(f"inconsistent target: {name}")
        if not (root / BUILDS[family] / "build.gradle").is_file():
            raise ValueError(f"{name}: missing build for {family}")
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", target.get("adapter", "")):
            raise ValueError(f"{name}: invalid adapter")
        legacy = family not in MODERN
        yarn = target.get("yarn")
        if legacy != bool(yarn) or (legacy and not str(yarn).startswith(target["minecraft"] + "+")):
            raise ValueError(f"{name}: wrong mappings for {family}")
        if {"uiAdapter", "uiCore", "uiLoader", "uiFabricKotlin"}.intersection(target):
            raise ValueError(f"{name}: per-target UI overrides are obsolete")
        required = ["fabricApi", "modMenu"]
        if loader == "forge":
            runtime = {"1.20.1": ("47", None), "1.20.4": ("49", "srg"),
                       "1.20.6": ("50", "official"), "1.21.1": ("52", "official"),
                       "1.21.3": ("53", "official"), "1.21.4": ("54", "official"),
                       "1.21.5": ("55", "official"), "1.21.6": ("56", "official"),
                       "1.21.7": ("57", "official"), "1.21.8": ("58", "official"),
                       "1.21.9": ("59", "official"), "1.21.10": ("60", "official"),
                       "1.21.11": ("61", "official"), "26.1": ("62", "official"),
                       "26.1.1": ("63", "official"), "26.1.2": ("64", "official"),
                       "26.2": ("65", "official")}
            major, naming = runtime.get(target["minecraft"], (None, None))
            if (not major or (family in FML_MODERN) != target["minecraft"].startswith("26.")
                    or target.get("forgeBootstrap") != naming or target.get("fmlMajor") != major
                    or not re.fullmatch(major + r"\.\d+\.\d+", str(target.get("loaderVersion")))
                    or (naming and ("nativeReview" in target or target.get("releaseReady") is not False))):
                raise ValueError(f"{name}: invalid Forge runtime or release status")
            if not valid_forge_pack(major, target.get("forgePack")):
                raise ValueError(f"{name}: invalid Forge pack formats")
        elif "forgeBootstrap" in target or "forgePack" in target:
            raise ValueError(f"{name}: Forge metadata on a foreign loader")
        if family in FML:
            required = ["loaderVersion", "fmlMajor"]
            base = targets.get("fabric-" + target["minecraft"], {})
            if loader == "neoforge" and (target["minecraft"] == "1.20.4" or target.get("fmlMajor") == "2"):
                if (target["minecraft"] != "1.20.4" or target.get("fmlMajor") != "2"
                        or not re.fullmatch(r"20\.4\.\d+", str(target.get("loaderVersion")))
                        or target.get("levelStage") != "enum" or target.get("releaseReady") is not False
                        or "nativeReview" in target):
                    raise ValueError(f"{name}: invalid NeoForge FML 2 runtime or release status")
            profiles = {"entity", "entity-120", "state", "pipeline", "pipeline-fog", "queued", "queued-setup"}
            if not legacy:
                mc = target["minecraft"]
                prefix = mc + (".0" if mc.count(".") == 1 else "")
                if (base.get("family") != "fabric-modern" or "yarn" in target or "nativeReview" in target
                        or target.get("releaseReady") is not False):
                    raise ValueError(f"{name}: invalid official-name FML target or release status")
                if loader == "neoforge" and (target.get("fmlMajor") != "11" or not re.fullmatch(
                        re.escape(prefix) + r"\.\d+(?:-beta)?", str(target.get("loaderVersion")))):
                    raise ValueError(f"{name}: invalid official NeoForge target")
            if (any(target.get(field) != base.get(field) for field in ("renderHook", "adapter", "yarn"))
                    or (legacy and target.get("renderHook") not in profiles)
                    or not re.fullmatch(r"[1-9][0-9]*", str(target.get("fmlMajor", "")))
                    or {"fabricApi", "modMenu", "backend", "kotlinForForge", "kff", "klf"}.intersection(target)):
                raise ValueError(f"{name}: invalid FML adapter or loader dependencies")
        if "backend" in target:
            required.append("backend")
        if any(not isinstance(target.get(k), str) or not target[k].strip() for k in required):
            raise ValueError(f"{name}: missing dependency")
        if type(target.get("releaseReady")) is not bool or (target["releaseReady"] and not release_enabled(target, props)):
            raise ValueError(f"{name}: invalid release status")
        check_sources(root / "src", target)
    return targets


def binary_path(root, name, target):
    props = properties(root / "gradle.properties")
    version = f"{props['mod_version']}+{target['minecraft']}+{target['loader']}"
    path = root / "build/targets" / name / "libs" / f"{props['archives_base_name']}-{version}.jar"
    return path, version


def check_jar(root, name, target):
    path, version = binary_path(root, name, target)
    inspect_binary(root, path, version, target)
    print(f"Verified {path}")


def inspect_binary(root, path, version, target):
    """Build, candidate assembly and candidate revalidation must agree on the binary."""
    props = properties(root / "gradle.properties")
    if target.get("family") in FML:
        import fml
        return fml.inspect_binary(path, version, target, props)
    with zipfile.ZipFile(path) as jar:
        files = set(jar.namelist())
        meta = json.loads(jar.read("fabric.mod.json"), object_pairs_hook=unique)
        required = {f"{PACKAGE}/Entry.class", f"{PACKAGE}/config/RingShare.class", "bahalo.accesswidener",
                    "blue-archive-halo-client.mixin.json", "assets/blue-archive-halo/lang/zh_cn.json"}
        if not required <= files or len(files) != len(jar.namelist()) or jar.testzip():
            raise ValueError(f"incomplete, duplicate or corrupt entries in {path}")
        if any("test/" in n.lower() or "gametest" in n.lower() for n in files):
            raise ValueError(f"contaminated binary: test classes in {path}")
        if meta.get("id") != "blue-archive-halo" or meta.get("version") != version:
            raise ValueError(f"wrong mod id/version in {path}")
        if meta["depends"].get("minecraft") != target["minecraft"]:
            raise ValueError(f"wrong Minecraft target in {path}")
        if (set(meta["depends"]) != {"fabricloader", "java", "minecraft", "fabric-api", "fabric-language-kotlin", "kotlinmcui"}
                or meta["depends"]["kotlinmcui"] != props["kotlinmcui_version"]):
            raise ValueError(f"unexpected required dependencies in {path}")
        if (meta.get("environment") != "client" or meta.get("accessWidener") != "bahalo.accesswidener"
                or meta.get("mixins") != ["blue-archive-halo-client.mixin.json"]):
            raise ValueError(f"wrong client metadata in {path}")
        widener.verify(root, target, jar)
        mixins = json.loads(jar.read("blue-archive-halo-client.mixin.json"))
        entries = mixins.get("mixins", []) + mixins.get("client", [])
        mixin_path = mixins["package"].replace(".", "/")
        declared = {f"{mixin_path}/{entry}.class" for entry in entries}
        if not declared or not declared <= files:
            raise ValueError(f"missing mixin in {path}")
        stale = {f for f in files - declared if f.startswith(mixin_path + "/") and f.endswith(".class")
                 and "$" not in f}
        if stale:
            raise ValueError(f"undeclared mixin classes in {path}: {sorted(stale)}")
        package = PACKAGE.replace("/", ".")
        expected = [[package + ".GuiEntry", "client"]]
        if (UI_MARKER not in files or LEGACY_MARKER in files or
                [line.split() for line in jar.read(UI_MARKER).decode("utf-8").splitlines() if line.strip()] != expected):
            raise ValueError(f"wrong GUI entry declaration in {path}")
        gui_keys = {"modmenu", "kotlinmcui", "kotlinmcuibackend"}
        # Historical Fabric 26.x jars used Entry directly; new jars separate loader callbacks.
        modern_entry = f"{PACKAGE}/ModernClientKt.class" in files
        if modern_entry != (f"{PACKAGE}/FabricClient.class" in files):
            raise ValueError(f"incomplete modern client entry in {path}")
        client = "FabricClient" if modern_entry else "Entry"
        for key, name in (("client", client), ("modmenu", "ModMenuEntry")):
            if meta.get("entrypoints", {}).get(key) != [{"value": f"{package}.{name}", "adapter": "kotlin"}]:
                raise ValueError(f"wrong {key} entry in {path}")
        if (not {f"{PACKAGE}/GuiEntry.class", f"{PACKAGE}/ModMenuEntry.class"} <= files
                or gui_keys.intersection(meta.get("suggests", {})) != {"modmenu"}
                or any(gui_keys.intersection(meta.get(key, {})) for key in ("breaks", "conflicts", "recommends"))):
            raise ValueError(f"wrong GUI metadata in {path}")


def affected(targets, changed, root=ROOT):
    """Narrow only paths with known owners; shared or unknown inputs run the whole set."""
    hooks = json.loads((root / "src/families/fabric-legacy/hooks.json").read_text(encoding="utf8"))
    selected = set()
    for path in changed:
        if path.startswith(("docs/", "releases/")) or path.lower() in ("readme.md", "license"):
            continue
        parts = path.split("/")
        if parts[:2] == ["src", "adapters"] and len(parts) > 2:
            owners = [n for n, t in targets.items() if t["adapter"] == parts[2]]
        elif parts[:4] == ["src", "families", "fabric-legacy", "hooks"] and len(parts) > 4:
            owners = [n for n, t in targets.items() if parts[4] in hooks.get(t.get("renderHook"), [])
                      and (parts[5:6] != ["fabric"] or t["loader"] == "fabric")]
        elif parts[:3] == ["src", "families", "fabric-legacy"]:
            owners = [n for n, t in targets.items() if t["family"] not in MODERN]
        elif parts[:3] == ["src", "families", "fabric-modern"]:
            owners = [n for n, t in targets.items() if t["family"] in MODERN
                      and (parts[3:5] != ["client", "fabric"] or t["loader"] == "fabric")]
        elif path == "src/loaders/fml/phase.accesswidener":
            owners = [n for n, t in targets.items() if requires_phase_rules(t)]
        elif parts[:3] == ["src", "loaders", "fml"] and len(parts) > 3 and parts[3] in {"buffered", "queued"}:
            owners = [n for n, t in targets.items() if t["family"] in FML_YARN
                      and (t.get("levelStage") == "queued") == (parts[3] == "queued")]
        elif parts[:4] == ["src", "loaders", "neoforge", "host"] and len(parts) > 4:
            owners = [n for n, t in targets.items() if t["loader"] == "neoforge" and neo_host(t) == parts[4]]
        elif parts[:4] == ["src", "loaders", "forge", "yarn"]:
            owners = [n for n, t in targets.items() if t["family"] == "forge-yarn"]
        elif parts[:4] == ["src", "loaders", "forge", "bus"] and len(parts) > 4:
            owners = [n for n, t in targets.items() if t["loader"] == "forge" and forge_bus(t) == parts[4]
                      and (parts[5:6] != ["yarn"] or t["family"] == "forge-yarn")]
        elif (parts[:2] == ["src", "loaders"] and len(parts) > 4
              and parts[2] in {"forge", "neoforge"} and parts[3] == "stages"):
            owners = [n for n, t in targets.items() if t["loader"] == parts[2] and t.get("levelStage") == parts[4]]
        elif parts[:2] == ["src", "loaders"] and len(parts) > 2:
            owners = [n for n, t in targets.items() if t["loader"] == parts[2]
                      or (parts[2] == "fml" and t["family"] in FML_YARN)]
        elif parts[:2] == ["src", "families"] and len(parts) > 2:
            owners = [n for n, t in targets.items() if t["family"] == parts[2]]
        elif path == "gradle/halo-fml-modern.gradle":
            owners = [n for n, t in targets.items() if t["family"] in FML_MODERN]
        elif len(parts) > 2 and parts[0] == "builds" and parts[1] in FML_MODERN:
            owners = [n for n, t in targets.items() if t["family"] == parts[1]]
        elif path.startswith("builds/fabric-legacy/"):
            owners = [n for n, t in targets.items() if t["family"] == "fabric-legacy"]
        else:
            return list(targets)
        if not owners:
            return list(targets)
        selected.update(owners)
    return [name for name in targets if name in selected]


def changed_paths(revision):
    def names(*args):
        output = subprocess.run(["git", *args], cwd=ROOT, check=True, stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return set(output.stdout.decode("utf-8", errors="replace").split("\0")) - {""}
    if not revision or revision.startswith("-"):
        raise ValueError("expected a Git revision for --affected")
    # Without rename detection both the original and new source owners are checked.
    return names("diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", revision, "--") | names(
        "ls-files", "-z", "--others", "--exclude-standard")


def selection(parser):
    parser.add_argument("targets", nargs="*", help="registry keys")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--all", action="store_true", help="all registered targets")
    selection.add_argument("--affected", nargs="?", const="HEAD", metavar="BASE",
                           help="select source owners since BASE (default: uncommitted changes)")


def selected_names(args, targets, *, default=None):
    if args.targets and (args.all or args.affected is not None):
        raise ValueError("choose --all, --affected or explicit targets")
    if args.affected is not None:
        return affected(targets, changed_paths(args.affected))
    if args.all:
        return list(targets)
    names = args.targets or ([default] if default else [])
    if not names or len(set(names)) != len(names) or any(n not in targets for n in names):
        raise ValueError("missing, duplicate or unknown target")
    return names


def kotlin_plugin_failure(output):
    """Match the configuration-time plugin resolution diagnostic, never task/test failures."""
    return (b"> Task " not in output and b"Execution failed for task" not in output
            and re.search(rb"(?m)^Plugin \[id: 'org\.jetbrains\.kotlin\.(?:jvm|plugin\.serialization)'"
                          rb", (?:version|artifact): '[^']+'[^\r\n]*\] was not found in any of the following sources:", output)
            is not None and b"could not resolve plugin artifact 'org.jetbrains.kotlin" in output)


def central_rate_limit(output):
    """Retry a single dependency-resolution failure, never a compiler or test diagnostic."""
    if b"> Task " in output or b"Execution failed for task" in output:
        # Gradle also resolves classpaths lazily, after other tasks have succeeded.
        # Require the actual failure header, task and its matching configuration.
        failed = re.findall(rb"(?m)^> Task :(\S+) FAILED\r?$", output)
        if (len(failed) != 1 or not re.fullmatch(rb"compile(?:Client)?(?:Kotlin|Java)", failed[0])
                or output.count(b"Execution failed for task") != 1
                or output.count(b"FAILURE: Build failed with an exception.") != 1):
            return False
        task = failed[0]
        config = b"clientCompileClasspath" if b"Client" in task else b"compileClasspath"
        reason = output.partition(b"* What went wrong:")[2].partition(b"* Try:")[0].strip()
        lines = reason.splitlines()
        if (len(lines) < 3 or not lines[0].startswith(b"Execution failed for task ':" + task + b"'")
                or lines[1] != b"> Could not resolve all files for configuration ':" + config + b"'."):
            return False
        output = reason
    elif b"A problem occurred configuring root project " not in output:
        return False
    return (re.search(rb"(?m)^\s*> Could not resolve all (?:files|artifacts|dependencies) for configuration ", output)
            is not None and not re.search(rb"Received status code (?!429 )\d+ from server:", output)
            and re.search(rb"(?m)^\s*> Could not (?:GET|HEAD) 'https://repo\.maven\.apache\.org/maven2/[^'\r\n]+'"
                          rb"\. Received status code 429 from server:", output) is not None)


def gradle(root, name, target, task, offline=False):
    java_home = os.environ.get("JAVA_HOME")
    java = str(Path(java_home) / "bin/java") if java_home else "java"
    cmd = [java, "-classpath", str(root / "gradle/wrapper/gradle-wrapper.jar"),
           "org.gradle.wrapper.GradleWrapperMain", "--no-daemon", "--console=plain",
           f"-PhaloTarget={name}", task]
    if os.name == "nt":
        cmd.extend(["-Pkotlin.compiler.execution.strategy=in-process", "--max-workers=3"])
    if offline:
        cmd.append("--offline")
    retry = task == "build" and not offline and os.environ.get("GITHUB_ACTIONS") == "true"
    for attempt in range(2):
        result = subprocess.run(cmd, cwd=root / BUILDS[target["family"]],
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        sys.stdout.buffer.write(result.stdout)
        sys.stdout.buffer.flush()
        if attempt or not retry or not result.returncode:
            result.check_returncode()
            return
        if central_rate_limit(result.stdout):
            # Avoid a simultaneous second wave from the matrix.
            reason, delay = "Maven Central HTTP 429", random.randint(20, 45)
        elif kotlin_plugin_failure(result.stdout):
            reason, delay = "Kotlin plugin resolution failed", 10
        else:
            result.check_returncode()
            return
        print(f"::warning::{reason}; retrying once in {delay}s", flush=True)
        cmd = [*cmd, "--info"]
        time.sleep(delay)


def build(root, name, target, offline=False):
    gradle(root, name, target, "build", offline)
    check_jar(root, name, target)
    if target["family"] in FML_MODERN:
        import fml_modern
        fml_modern.check_game(root, name, target)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("list")
    commands.add_parser("check")
    coverage = commands.add_parser("coverage", help="read-only Modrinth Core and backend discovery across loaders")
    coverage.add_argument("--json", action="store_true", help="include public version IDs")
    status = commands.add_parser("status", help="summarize the latest matrix evidence for matching jars")
    status.add_argument("--modrinth", nargs=2, type=Path, metavar=("HEADLESS", "BUNDLE"),
                        help="check public Fabric metadata for the two pinned Headless jars and nested Core")
    status.add_argument("--candidate", type=Path, help="verified release directory instead of local builds")
    status.add_argument("--sha", help="required full commit SHA with --candidate")
    run = commands.add_parser("build")
    selection(run)
    run.add_argument("--plan", action="store_true", help="show targets without running Gradle")
    run.add_argument("--offline", action="store_true")
    commands.add_parser("preflight-report", help="compare recent native probes offline; not release evidence")
    preflight = commands.add_parser("preflight", help="batch isolated native probes; no Halo or UI verification")
    if sys.argv[1:2] == ["preflight"]:
        import native_preflight
        native_preflight.configure(preflight)
    verify = commands.add_parser("verify", help="verify production jars; requires tools/requirements-release.txt")
    if sys.argv[1:2] == ["verify"]:
        import halo_matrix
        halo_matrix.configure(verify)
    args = parser.parse_args()
    targets = check(ROOT)
    if args.command == "preflight-report":
        import native_compare
        return native_compare.run(targets)
    if args.command == "preflight":
        sys.exit(native_preflight.run(args, targets))
    if args.command == "verify":
        sys.exit(halo_matrix.verify(args, targets))
    if args.command == "coverage":
        import halo_coverage
        data = halo_coverage.discover(targets, properties(ROOT / "gradle.properties")["kotlinmcui_version"])
        if args.json:
            print(json.dumps(data, indent=2))
        else:
            halo_coverage.show(data)
        return
    if args.command == "status":
        import halo_status
        return halo_status.run(ROOT, targets, args)
    if args.command == "list":
        for name, t in targets.items():
            status = "release" if t["releaseReady"] else "build-only"
            review = t.get("nativeReview", {})
            gui = review["core"] if review.get("graphics") else t.get("backend", "pending")
            print(name, t["family"], t["adapter"], gui, status, sep="\t")
    elif args.command == "check":
        print(f"Checked {len(targets)} targets")
    else:
        names = selected_names(args, targets)
        print("Build:", ", ".join(names) or "no affected targets", flush=True)
        if not args.plan:
            for name in names:
                build(ROOT, name, targets[name], args.offline)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile, subprocess.CalledProcessError) as exc:
        sys.exit(str(exc))
