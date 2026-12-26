"""Read-only Modrinth coverage for the exact KotlinMCUI files tested by Halo."""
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
