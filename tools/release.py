#!/usr/bin/env python3
"""Validate and bundle reproducible release artifacts."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import zipfile
from pathlib import Path

import yaml

import halo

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


def validate_version(version):
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+(?:-[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*)?", version):
        fail("invalid version path")


def manifest(version, *, root=None):
    validate_version(version)
    root = root or ROOT
    props = halo.properties(root / "gradle.properties")
    if props.get("mod_version") != version:
        fail("version does not match gradle.properties")
    path = root / "releases" / f"{version}.yml"
    if not path.is_file():
        fail("release manifest not found")
    data = yaml.load(path.read_text(encoding="utf-8"), Loader=UniqueLoader)
    fields = {"version", "type", "targets", "platforms", "changelog"}
    if not isinstance(data, dict) or set(data) != fields:
        fail("expected version, type, targets, platforms, changelog")
    if data["version"] != version or data["type"] not in {"alpha", "beta", "release"}:
        fail("invalid manifest version or type")
    targets_data = json.loads((root / "gradle/targets.json").read_text(encoding="utf-8"), object_pairs_hook=halo.unique)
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
        if not re.fullmatch(r"(?:fabric|forge|neoforge)-[0-9]+(?:\.[0-9]+)+", target) or target != f"{config['loader']}-{config['minecraft']}":
            fail(f"inconsistent or unsupported target: {target}")
        if not halo.release_enabled(config, props):
            fail(f"target not enabled for release: {target}")
        if config["family"] in halo.FML:
            unreviewed = set(platforms) - {"github"} - set(config["nativeReview"]["stores"])
            if unreviewed:
                fail(f"unreviewed store for {target}: {sorted(unreviewed)}")
    return data, targets_data


def artifact_name(version, config):
    return f"{MOD_ID}-{version}+{config['minecraft']}+{config['loader']}.jar"


def inspect_jar(path, version, config, *, root=None):
    try:
        binary_version = f"{version}+{config['minecraft']}+{config['loader']}"
        halo.inspect_binary(root or ROOT, path, binary_version, config)
        return hashlib.sha256(path.read_bytes()).hexdigest()
    except (OSError, zipfile.BadZipFile, KeyError, ValueError) as exc:
        fail(f"invalid mod jar {path.name}: {exc}")


def release_fields(data):
    return {k: data[k] for k in ("version", "type", "targets", "platforms")}


def publication_plan(version, channels="all"):
    data, _ = manifest(version)
    fields = release_fields(data)
    if channels != "all":
        requested = [name.strip() for name in channels.split(",")]
        approved = fields["platforms"]
        if len(set(requested)) != len(requested) or not set(requested) <= set(approved):
            fail("channels must be all or a unique subset of the approved platforms")
        fields["platforms"] = [name for name in approved if name in requested]
    return fields


def plan(version, channels="all"):
    print(json.dumps(publication_plan(version, channels), ensure_ascii=False, separators=(",", ":")))


def receipt(version, sha, data, configs, source, *, build_tree=False, root=None):
    if not re.fullmatch(r"[0-9a-f]{40}", sha):
        fail("sha must be 40 lowercase hex characters")
    records = {}
    for target in data["targets"]:
        config = configs[target]
        name = artifact_name(version, config)
        directory = source / target / "libs" if build_tree else source
        digest = inspect_jar(directory / name, version, config, root=root)
        records[name] = {"target": target, "sha256": digest}
    return {**release_fields(data), "sha": sha, "files": records}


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


def verify(version, sha, source, *, root=None):
    data, configs = manifest(version, root=root)
    source = Path(source)
    expected = receipt(version, sha, data, configs, source, root=root)
    if {p.name for p in source.iterdir()} != {"release.json", "changelog.md", *expected["files"]}:
        fail("bundle has missing or extra files")
    if (source / "changelog.md").read_bytes() != (data["changelog"].rstrip() + "\n").encode():
        fail("changelog mismatch")
    if json.loads((source / "release.json").read_text(encoding="utf-8"), object_pairs_hook=halo.unique) != expected:
        fail("release metadata or artifact hashes do not match manifest, SHA and files")


def main():
    parser = argparse.ArgumentParser()
    subs = parser.add_subparsers(dest="cmd", required=True)
    for command in ("plan", "bundle", "verify"):
        p = subs.add_parser(command)
        p.add_argument("version")
        if command == "plan":
            p.add_argument("--channels", default="all", help="comma-separated subset of approved platforms")
        else:
            p.add_argument("--sha", required=True)
            p.add_argument("--input", required=True, type=Path)
        if command == "bundle":
            p.add_argument("--output", required=True, type=Path)
        if command == "verify":
            p.add_argument("--require-native-qa", action="store_true", help="publish only: check NATIVE_QA")
    args = parser.parse_args()
    try:
        if args.cmd == "plan":
            plan(args.version, args.channels)
        elif args.cmd == "bundle":
            bundle(args.version, args.sha, args.input, args.output)
        else:
            verify(args.version, args.sha, args.input)
            if args.require_native_qa:
                import native_qa
                receipt = json.loads((args.input / "release.json").read_bytes(), object_pairs_hook=halo.unique)
                if native_qa.confirmation(receipt, halo.check(ROOT)) != os.environ.get("NATIVE_QA", ""):
                    fail("missing or stale native_qa; run tools/native_qa.py on this candidate first")
    except (ValueError, KeyError, TypeError, OSError, yaml.YAMLError) as exc:
        print(f"release: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
