"""Restore an approved GitHub release for one missing store upload, never a rebuild."""
import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

import yaml

import distribution
import halo
import release
import widener


def read_pin(root, version):
    release.validate_version(version)
    path = root / "releases/verified" / f"{version}.json"
    pin = json.loads(path.read_bytes(), object_pairs_hook=halo.unique)
    ids = ("candidate_run", "artifact", "release_id")
    hashes = ("receipt_sha256", "changelog_sha256")
    if (set(pin) != {"version", "sha", *ids, *hashes} or pin["version"] != version
            or not re.fullmatch("[0-9a-f]{40}", pin["sha"])
            or not all(type(pin[k]) is int and pin[k] > 0 for k in ids)
            or not all(re.fullmatch("[0-9a-f]{64}", pin[k]) for k in hashes)):
        raise ValueError("Invalid reviewed release pin")
    return pin


def command(*args):
    return subprocess.run(args, cwd=release.ROOT, check=True, stdout=subprocess.PIPE,
                          creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout


def github(resource, *, binary=False):
    args = ["-H", "Accept: application/octet-stream"] if binary else []
    data = command("gh", "api", "repos/" + os.environ["GITHUB_REPOSITORY"] + "/" + resource, *args)
    return data if binary else json.loads(data, object_pairs_hook=halo.unique)


def metadata(pin, source):
    """Read only data from the tagged tree. Never run its scripts or Gradle files."""
    def copy(name):
        path = source / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(command("git", "show", f"{pin['sha']}:{name}"))

    version = pin["version"]
    for name in ("gradle.properties", "gradle/targets.json", f"releases/{version}.yml"):
        copy(name)
    data, configs = release.manifest(version, root=source)
    for key in data["targets"]:
        spec = configs[key]
        if not re.fullmatch(r"[0-9]+(?:\.[0-9]+)+", spec["adapter"]):
            raise ValueError("Invalid historical adapter")
        if spec["family"] not in halo.FML:
            copy(widener.source_path(Path(), spec).as_posix())
    return data, configs


def check_hash(blob, digest, name):
    if hashlib.sha256(blob).hexdigest() != digest:
        raise ValueError(f"SHA-256 mismatch: {name}")


def restore(pin, output, store, target):
    version, sha = pin["version"], pin["sha"]
    source, candidate = output / "source", output / "candidate"
    data, configs = metadata(pin, source)
    distribution.task_for(data, store, target)
    info = github(f"releases/{pin['release_id']}")
    changelog = (data["changelog"].rstrip() + "\n").encode()
    check_hash(changelog, pin["changelog_sha256"], "changelog.md")
    if ("github" not in data["platforms"] or info["id"] != pin["release_id"]
            or info["tag_name"] != "v" + version or info["draft"] is not False
            or info["prerelease"] is not (data["type"] != "release")
            or info["body"].replace("\r\n", "\n").rstrip() != data["changelog"].rstrip()):
        raise ValueError("GitHub release does not match reviewed release")
    names = [release.artifact_name(version, configs[k]) for k in data["targets"]]
    assets = {item["name"]: item for item in info["assets"]}
    if len(assets) != len(info["assets"]) or set(assets) != {"release.json", *names}:
        raise ValueError("Unexpected GitHub release assets")

    candidate.mkdir()

    def fetch(name, digest):
        item = assets[name]
        if (type(item["id"]) is not int or item["id"] <= 0 or item["state"] != "uploaded"
                or item["digest"] != "sha256:" + digest):
            raise ValueError(f"Unexpected asset metadata: {name}")
        blob = github(f"releases/assets/{item['id']}", binary=True)
        check_hash(blob, digest, name)
        (candidate / name).write_bytes(blob)
        return blob

    # Use only names derived from the reviewed manifest, not paths supplied by the API.
    receipt = json.loads(fetch("release.json", pin["receipt_sha256"]), object_pairs_hook=halo.unique)
    for name in names:
        fetch(name, receipt["files"][name]["sha256"])
    (candidate / "changelog.md").write_bytes(changelog)
    release.verify(version, sha, candidate, root=source)
    return receipt


def authorize(version, store, target):
    branch = os.environ.get("DEFAULT_BRANCH")
    if (not branch or os.environ.get("GITHUB_ACTIONS") != "true"
            or os.environ.get("GITHUB_EVENT_NAME") != "workflow_dispatch"
            or os.environ.get("GITHUB_REF") != "refs/heads/" + branch
            or os.environ.get("CONFIRMATION") != f"v{version}:{store}:{target}"):
        raise ValueError("Requires confirmed manual dispatch on the default branch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("action", choices=["preview", "claim"])
    parser.add_argument("version")
    parser.add_argument("store", choices=["modrinth", "curseforge"])
    parser.add_argument("target")
    args = parser.parse_args()
    preview = args.action == "preview"
    if not preview:
        authorize(args.version, args.store, args.target)
    pin = read_pin(release.ROOT, args.version)
    dest = release.ROOT / "build/restore"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        raise ValueError("Use a fresh checkout or move build/restore before retrying")
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        receipt = restore(pin, Path(tmp), args.store, args.target)
        Path(tmp).rename(dest)
    print(f"Verified v{args.version} at {pin['sha']} ({len(receipt['files'])} jars)")
    key = distribution.claim(receipt, pin["candidate_run"], pin["artifact"], args.store, args.target,
                             supplement=True, preview=preview)
    distribution.output_deployment(key)


if __name__ == "__main__":
    try:
        main()
    except (KeyError, ValueError, TypeError, OSError, subprocess.SubprocessError, yaml.YAMLError) as exc:
        sys.exit(f"supplement: {exc}")
