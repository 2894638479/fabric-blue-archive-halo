"""Native candidate preflight: prove local runs match the original binaries and public installs."""
import argparse
import hashlib
import io
import json
from pathlib import Path
import sys
import zipfile

import fml_smoke
import halo
import halo_coverage
import halo_status

CORE = halo_coverage.PROJECTS["core"]
BACKEND = halo_coverage.PROJECTS["headless"]
RUNTIMES = {"kotlinforforge-": "ordsPcFz", "kff-": "ordsPcFz", "kotlinlangforge-": "1vrSzlao",
            "preloading-tricks-": "FFeAJNCx"}


def required(review):
    return {("headless", review["headless"]), ("headless", review["bundle"]),
            ("direct", review["bundle"]), ("iris-off", review["bundle"]), ("shader", review["bundle"]),
            *(("edit", pin) for pin in review["graphics"])}


def confirmation(receipt, targets):
    """An operator acknowledgement scoped to this candidate, not a signature or remote execution."""
    native = {name: targets[name]["nativeReview"] for name in receipt["targets"]
              if targets[name]["family"] in halo.FML}
    if not native:
        return ""
    policy = {name: sorted(required(review)) for name, review in native.items()}
    payload = json.dumps([receipt, native, policy], sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(payload).hexdigest()


def public(blob, project, target, cache):
    digest = hashlib.sha512(blob).hexdigest()
    if digest not in cache:
        cache[digest] = halo_coverage.lookup(digest)
    v = cache[digest]
    if (v["project_id"] != project or v["status"] != "listed" or target["loader"] not in v["loaders"]
            or target["minecraft"] not in v["game_versions"]
            or not any(f["hashes"]["sha512"] == digest for f in v["files"])):
        raise ValueError(f"Not listed for {project} and this loader/MC: {v['id']}")
    return v


def dependencies(info):
    ids = {d["project_id"] for d in info["dependencies"] if d["dependency_type"] == "required"}
    # This exact universal Preloading Tricks 4.0.1 file declares Fabric API on
    # Modrinth; the native service path does not use it. Never add it to Forge.
    if info["project_id"] == "FFeAJNCx" and info["id"] == "IaZWHLw3":
        ids.discard("P7dR8mSH")
    return ids


def public_install(folder, mods, target, mode, cache):
    """Check the installed backend, actual Core bytes and the public Kotlin runtime chain."""
    review = target["nativeReview"]
    files = {name: folder / "mods" / name for name in mods}
    hosts = [name for name in files if name.lower().startswith(("kotlinmcui-backend-", "kotlinmcui-bundle-"))]
    if len(hosts) != 1:
        raise ValueError("Expected one KotlinMCUI backend")
    host = files.pop(hosts[0]).read_bytes()
    pin = hashlib.sha256(host).hexdigest()
    if (mode, pin) not in required(review):
        raise ValueError("Unreviewed backend or profile: " + hosts[0])
    split = pin == review["headless"]
    core_name = "kotlinmcui-" + review["core"] + ".jar"
    if split:
        core = files.pop(core_name).read_bytes()
    else:
        with zipfile.ZipFile(io.BytesIO(host)) as jar:
            core = jar.read("META-INF/jarjar/" + core_name)
    api = public(core, CORE, target, cache)
    backend = public(host, BACKEND, target, cache)
    expected = "required" if split else "embedded"
    if (api["version_number"] != review["core"] or BACKEND not in dependencies(api)
            or [d["dependency_type"] for d in backend["dependencies"] if d["project_id"] == CORE] != [expected]):
        raise ValueError("Wrong public Core version or Core/backend dependency")
    installed = {CORE: api, BACKEND: backend}
    for name, path in files.items():
        project = next((v for k, v in RUNTIMES.items() if name.lower().startswith(k)), None)
        if not project:
            if mode in ("shader", "iris-off") and name.lower().startswith(("oculus-", "embeddium-", "iris-", "sodium-")):
                continue
            raise ValueError("Unexpected runtime jar: " + name)
        if project in installed:
            raise ValueError("Duplicate runtime: " + name)
        installed[project] = public(path.read_bytes(), project, target, cache)
    # Check the actual transitive closure, not just the union of all installed projects.
    needed = {CORE}
    while True:
        if not needed <= installed.keys():
            raise ValueError(f"Missing runtime projects: {needed - installed.keys()}")
        extra = set().union(*(dependencies(installed[p]) for p in needed)) - needed
        if not extra:
            break
        needed.update(extra)
    if installed.keys() != needed:
        raise ValueError("Unexpected additional Kotlin provider")
    return pin, [v["id"] for v in installed.values()]


def check_cases(work, target, cases, cache):
    remaining = required(target["nativeReview"])
    for case in cases:
        folder = work / case["folder"]
        data = json.loads((folder / "case.json").read_bytes(), object_pairs_hook=halo.unique)
        mode = data["mode"]
        if mode == "full":  # UI creation alone does not exercise edit/save.
            continue
        if (case["result"] != "PASS" or data["loader"] != target["loader"] + " " + target["loaderVersion"]
                or fml_smoke.verify_result(folder, mode, 0, data.get("shader")) != "PASS"):
            raise ValueError("Failed or unreviewed native test: " + str(folder))
        pin, ids = public_install(folder, case["mods"], target, mode, cache)
        remaining.discard((mode, pin))
        print(case["batch"], case["pack"], "PASS", *ids)
    if remaining:
        raise ValueError("Missing native checks: " + ", ".join(f"{m}:{h[:12]}" for m, h in sorted(remaining)))


def preflight(candidate, sha):
    root = halo.ROOT
    targets = halo.check(root)
    # Verifies the release and rehashes installed jars, log, screenshots, shader and saved config.
    report = halo_status.summary(root, targets, candidate, sha)
    receipt = json.loads((candidate / "release.json").read_bytes(), object_pairs_hook=halo.unique)
    cache = {}
    for name, row in report["targets"].items():
        if targets[name]["family"] in halo.FML:
            check_cases(root / "build/production-test", targets[name], row["cases"], cache)
    return confirmation(receipt, targets)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--sha", required=True)
    args = parser.parse_args()
    try:
        print("native_qa=" + preflight(args.candidate, args.sha))
    except (ValueError, KeyError, TypeError, OSError, zipfile.BadZipFile) as exc:
        print(f"native preflight: {exc}", file=sys.stderr)
        raise SystemExit(1)
