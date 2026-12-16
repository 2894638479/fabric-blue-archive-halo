"""Offline checks for the actual access widener bundled by each Loom family."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def source_path(root, target):
    return root / "src/adapters" / target["adapter"] / "main/resources/bahalo.accesswidener"


def rows(data, namespace):
    lines = (line.partition("#")[0].split() for line in data.decode("utf-8").splitlines())
    header, *entries = [line for line in lines if line] or [[]]
    if header != ["accessWidener", "v2", namespace] or not entries:
        raise ValueError(f"expected v2 {namespace} access widener")
    for entry in entries:
        if len(entry) < 2 or len(entry) != {"class": 3, "method": 5, "field": 5}.get(entry[1]):
            raise ValueError(f"unsupported access widener rule: {' '.join(entry)}")
    return entries


def fingerprint(target, named, remapped):
    # Ignore comments, indentation and line endings, not JVM descriptors or modifiers.
    data = json.dumps([target["yarn"], named, remapped], separators=(",", ":"))
    return hashlib.sha256(data.encode("utf-8")).hexdigest()


def verify(root, target, jar):
    legacy = target["family"] == "fabric-legacy"
    namespace = "intermediary" if legacy else "official"
    manifest = jar.read("META-INF/MANIFEST.MF").decode("utf-8").splitlines()
    for key, value in (("Fabric-Minecraft-Version", target["minecraft"]),
                       ("Fabric-Mapping-Namespace", namespace)):
        if [line for line in manifest if line.startswith(key + ":")] != [f"{key}: {value}"]:
            raise ValueError(f"wrong {key}, expected {value}")
    source = source_path(root, target).read_bytes()
    actual = jar.read("bahalo.accesswidener")
    if not legacy:
        if source.splitlines() != actual.splitlines():
            raise ValueError("wrong render adapter")
        rows(actual, namespace)
        return

    named = rows(source, "named")
    remapped = rows(actual, namespace)
    if [r[:2] for r in named] != [r[:2] for r in remapped]:
        raise ValueError("wrong render adapter: remapped rules differ")
    expected = target.get("widenerSha256")
    if (expected or target.get("releaseReady")) and fingerprint(target, named, remapped) != expected:
        raise ValueError("wrong render adapter: Yarn remap fingerprint mismatch")


def remap(named, tiny):
    """Translate just the class, field and method references in our v2 declarations.

    Yarn Tiny v2 descriptors use the first namespace (intermediary). Look up the
    full descriptor as well as the owner and member name to distinguish overloads.
    """
    if tiny.readline().rstrip() != b"tiny\t2\t0\tintermediary\tnamed":
        raise ValueError("expected intermediary -> named Yarn Tiny v2")
    classes, members = {}, {}
    owners = {entry[2] for entry in named}
    owner = None
    for raw in tiny:
        if raw.startswith(b"c\t"):
            _, mapped, owner = raw.decode().rstrip().split("\t")
            classes[owner] = mapped
        elif owner in owners and raw.startswith((b"\tf\t", b"\tm\t")):
            _, kind, desc, mapped, name = raw.decode().rstrip().split("\t")
            members[owner, kind, name, desc] = mapped

    def map_class(name):
        return classes[name] if name.startswith("net/minecraft/") else name

    for access, kind, name, *member in named:
        result = [access, kind, classes[name]]
        if kind in ("field", "method"):
            key, desc = member
            desc = re.sub(r"L([^;]+);", lambda m: f"L{map_class(m[1])};", desc)
            result += [key if key == "<init>" else members[name, kind[0], key, desc], desc]
        elif kind != "class" or member:
            raise ValueError(f"unsupported widener rule: {kind} {name}")
        yield result


def main():
    parser = argparse.ArgumentParser(description="Print a legacy target's expected widenerSha256 from cached Yarn, never from a candidate jar.")
    parser.add_argument("target")
    args = parser.parse_args()
    target = json.loads((ROOT / "gradle/targets.json").read_text(encoding="utf-8")).get(args.target)
    if not target or target.get("family") != "fabric-legacy":
        parser.error("select a registered legacy target")
    version = target["yarn"]
    home = Path(os.environ.get("GRADLE_USER_HOME", Path.home() / ".gradle"))
    folder = home / "caches/modules-2/files-2.1/net.fabricmc/yarn" / version
    matches = list(folder.glob(f"*/yarn-{version}-v2.jar"))
    if len(matches) != 1 or hashlib.sha1(matches[0].read_bytes()).hexdigest() != matches[0].parent.name.zfill(40):
        parser.error(f"expected one intact cached Yarn v2 jar in {folder}")
    named = rows(source_path(ROOT, target).read_bytes(), "named")
    with zipfile.ZipFile(matches[0]) as yarn, yarn.open("mappings/mappings.tiny") as tiny:
        print(fingerprint(target, named, list(remap(named, tiny))))


if __name__ == "__main__":
    main()
