#!/usr/bin/env python3
"""Validate and bundle reproducible release artifacts."""
import argparse
import hashlib
import json
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
MOD_ID = "blue-archive-halo"
PLATFORMS = {"modrinth", "curseforge", "github"}


class UniqueLoader(yaml.SafeLoader):
    pass


def _mapping(loader, node, deep=False):
    result = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if key in result:
            raise ValueError(f"duplicate YAML key: {key}")
        result[key] = loader.construct_object(value_node, deep=deep)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


def fail(message):
    raise ValueError(message)


def manifest(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?", version):
        fail("invalid version path")
    props = (ROOT / "gradle.properties").read_text(encoding="utf-8")
    match = re.search(r"(?m)^mod_version=(\S+)\s*$", props)
    if not match or match.group(1) != version:
        fail("version does not match gradle.properties")
    path = ROOT / "releases" / f"{version}.yml"
    if not path.is_file():
        fail("release manifest not found")
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader)
    if not isinstance(data, dict) or set(data) != {"version", "type", "targets", "platforms", "changelog"}:
        fail("manifest must contain exactly version, type, targets, platforms, changelog")
    if data["version"] != version or data["type"] not in {"alpha", "beta", "release"}:
        fail("invalid manifest version or type")
    targets_data = json.loads((ROOT / "gradle/targets.json").read_text(encoding="utf-8"))
    targets = data["targets"]
    platforms = data["platforms"]
    if not isinstance(targets, list) or not targets or len(set(targets)) != len(targets):
        fail("targets must be a non-empty unique list")
    if not set(targets) <= set(targets_data):
        fail("unknown target")
    if not isinstance(platforms, list) or not platforms or len(set(platforms)) != len(platforms) or not set(platforms) <= PLATFORMS:
        fail("platforms must be a non-empty unique list of supported platforms")
    if not isinstance(data["changelog"], str) or not data["changelog"].strip():
        fail("changelog must be non-empty text")
    for target in targets:
        config = targets_data[target]
        if not re.fullmatch(r"fabric-[0-9]+(?:\.[0-9]+)+", target) or target != f"{config['loader']}-{config['minecraft']}":
            fail(f"inconsistent or unsupported target: {target}")
    return data, targets_data


def artifact_name(version, config):
    return f"{MOD_ID}-{version}+{config['minecraft']}+{config['loader']}.jar"


def inspect_jar(path, version, config):
    try:
        with zipfile.ZipFile(path) as zf:
            names = zf.namelist()
            required = {"fabric.mod.json", "bahalo.accesswidener", "blue-archive-halo-client.mixin.json",
                        "io/github/u2894638479/bahalo/Entry.class"}
            if not required.issubset(names) or len(names) != len(set(names)) or zf.testzip():
                fail(f"incomplete, duplicate or corrupt entries in {path.name}")
            if any("gametest" in n.lower() or "test/" in n.lower() for n in names):
                fail(f"test classes in {path.name}")
            widener = ROOT / "src/adapters" / config["adapter"] / "main/resources/bahalo.accesswidener"
            if zf.read("bahalo.accesswidener").splitlines() != widener.read_bytes().splitlines():
                fail(f"wrong render adapter in {path.name}")
            meta = json.loads(zf.read("fabric.mod.json"))
    except (OSError, zipfile.BadZipFile, KeyError, json.JSONDecodeError) as exc:
        fail(f"invalid mod jar {path}: {exc}")
    expected_version = f"{version}+{config['minecraft']}+{config['loader']}"
    if meta.get("id") != MOD_ID or meta.get("version") != expected_version:
        fail(f"wrong mod id/version in {path.name}")
    depends = meta.get("depends", {})
    if depends.get("minecraft") != config["minecraft"]:
        fail(f"wrong Minecraft target in {path.name}")
    if set(depends) != {"fabricloader", "minecraft", "java", "fabric-api", "fabric-language-kotlin"}:
        fail(f"unexpected required dependencies in {path.name}: {list(depends)}")
    return hashlib.sha256(path.read_bytes()).hexdigest()


def plan(version):
    data, _ = manifest(version)
    print(json.dumps({k: data[k] for k in ("version", "type", "targets", "platforms")}, ensure_ascii=False, separators=(",", ":")))


def receipt(version, sha, data, configs, source, *, build_tree=False):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        fail("sha must be 40 lowercase hex characters")
    records = {}
    for target in data["targets"]:
        config = configs[target]
        name = artifact_name(version, config)
        directory = source / target / "libs" if build_tree else source
        digest = inspect_jar(directory / name, version, config)
        records[name] = {"target": target, "sha256": digest}
    return {**{k: data[k] for k in ("version", "type", "targets", "platforms")},
            "sha": sha, "files": records}


def bundle(version, sha, source, output):
    data, configs = manifest(version)
    source, output = Path(source), Path(output)
    payload = receipt(version, sha, data, configs, source, build_tree=True)
    output.mkdir(parents=True, exist_ok=True)
    if any(output.iterdir()):
        fail("output directory must be empty")
    for name, record in payload["files"].items():
        shutil.copyfile(source / record["target"] / "libs" / name, output / name)
    (output / "changelog.md").write_bytes((data["changelog"].rstrip() + "\n").encode())
    (output / "release.json").write_bytes((json.dumps(payload, ensure_ascii=False, indent=2) + "\n").encode())


def verify(version, sha, source):
    data, configs = manifest(version)
    source = Path(source)
    expected = receipt(version, sha, data, configs, source)
    if {p.name for p in source.iterdir()} != {"release.json", "changelog.md", *expected["files"]}:
        fail("bundle has missing or extra files")
    if (source / "changelog.md").read_bytes() != (data["changelog"].rstrip() + "\n").encode():
        fail("changelog mismatch")
    if json.loads((source / "release.json").read_text(encoding="utf-8")) != expected:
        fail("release metadata or artifact hashes do not match manifest, SHA and files")


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="cmd", required=True)
    for command in ("plan", "bundle", "verify"):
        p = subs.add_parser(command)
        p.add_argument("version")
        if command != "plan":
            p.add_argument("--sha", required=True)
            p.add_argument("--input", required=True, type=Path)
        if command == "bundle":
            p.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    try:
        if args.cmd == "plan":
            plan(args.version)
        elif args.cmd == "bundle":
            bundle(args.version, args.sha, args.input, args.output)
        else:
            verify(args.version, args.sha, args.input)
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
