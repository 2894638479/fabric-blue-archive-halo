"""Read-only Modrinth listing discovery and separate checks of pinned KotlinMCUI files."""
import hashlib
import io
import json
from urllib.request import Request, urlopen
import zipfile


PROJECTS = {"core": "q8Q5ZFT7", "headless": "FjVgWB2Y", "bundle": "FjVgWB2Y"}


def lookup(digest):
    request = Request(f"https://api.modrinth.com/v2/version_file/{digest}?algorithm=sha512",
                      headers={"User-Agent": "2894638479/blue-archive-halo/2.0 (dependency review)"})
    with urlopen(request, timeout=25) as response:
        return json.load(response)


def coverage(props, standalone, bundle):
    """Only look up pinned artifacts. The nested Core must itself be listed."""
    files = {"headless": standalone.read_bytes(), "bundle": bundle.read_bytes()}
    for role, key in [("headless", "kotlinmcui_headless_sha256"), ("bundle", "kotlinmcui_headless_bundle_sha256")]:
        if hashlib.sha256(files[role]).hexdigest() != props[key]:
            raise ValueError(f"Unrecognized {role} file; expected the pinned SHA-256")
    version = props["kotlinmcui_version"]
    with zipfile.ZipFile(io.BytesIO(files["bundle"])) as jar:
        files["core"] = jar.read(f"META-INF/jars/kotlinmcui-{version}.jar")

    results = {}
    for role, project in PROJECTS.items():
        digest = hashlib.sha512(files[role]).hexdigest()
        info = lookup(digest)
        if (info["project_id"] != project or info["status"] != "listed" or "fabric" not in info["loaders"]
                or not any(f["hashes"]["sha512"] == digest for f in info["files"])
                or (role == "core" and info["version_number"] != version)
                or not isinstance(info["game_versions"], list)):
            raise ValueError(f"Missing or inconsistent Modrinth metadata for {role}")
        results[role] = dict(id=info["id"], sha512=digest, minecraft=info["game_versions"])
    return results


def listed(project):
    request = Request(f"https://api.modrinth.com/v2/project/{project}/version",
                      headers={"User-Agent": "2894638479/blue-archive-halo/2.0 (dependency review)"})
    with urlopen(request, timeout=25) as response:
        rows = json.load(response)
    return [v for v in rows if v["status"] == "listed" and v["project_id"] == project]


def discover(targets, version):
    """Index Modrinth listings only; never use these as an artifact review or to enable release."""
    core = listed(PROJECTS["core"])
    hosts = listed(PROJECTS["headless"])
    latest = max(core, key=lambda v: v["date_published"])["version_number"] if core else None
    rows = {}
    for name, target in targets.items():
        loader, mc = target["loader"], target["minecraft"]

        def matches(v):
            return loader in v["loaders"] and mc in v["game_versions"]

        ids = [v["id"] for v in core if v["version_number"] == version and matches(v)]
        row = dict(core=ids, headless=[], bundle=[], graphics=[], graphicsBundle=[])
        # Do not infer game support from Core's cross-product of loaders and MC versions.
        gui = {"neoforge": "neo", "forge": "forge", "fabric": "fabric"}[loader]
        for v in hosts:
            if not matches(v) or not v["version_number"].startswith(version + "+"):
                continue
            primary = [f["filename"] for f in v["files"] if f["primary"]]
            if len(primary) != 1:
                continue
            for kind, relation in (("backend", "required"), ("bundle", "embedded")):
                prefix = f"KotlinMCUI-{kind}-{version}+"
                if not primary[0].startswith(prefix):
                    continue
                deps = [d for d in v["dependencies"] if d["project_id"] == PROJECTS["core"]]
                if len(deps) != 1 or deps[0]["dependency_type"] != relation:
                    continue
                if deps[0].get("version_id") and deps[0]["version_id"] not in ids:
                    continue
                suffix = primary[0][len(prefix):]
                if suffix == f"headless+{loader}.jar":
                    row["headless" if kind == "backend" else "bundle"].append(v["id"])
                elif suffix in {f"{gui}+{provider}{mc}.jar" for provider in ("", "kff+", "klf+")}:
                    row["graphics" if kind == "backend" else "graphicsBundle"].append(v["id"])
        missing = [role for role in ("core", "headless", "bundle") if not row[role]]
        rows[name] = dict(**row, missing=missing, releaseReady=target["releaseReady"])
    return dict(pinned=version, latestListed=latest, targets=rows)


def show(report):
    print("Modrinth listings only; pinned Core:", report["pinned"], "latest:", report["latestListed"])
    for name, row in report["targets"].items():
        if row["missing"]:
            result = "missing " + ",".join(row["missing"])
        else:
            result = "listed" if row["releaseReady"] else "review needed"
        print(name, result, "GUI bundles:", ",".join(row["graphicsBundle"]) or "-", sep="\t")
