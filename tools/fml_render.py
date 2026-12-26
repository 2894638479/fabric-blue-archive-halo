"""Private JavaFML component tests. No Halo entry point, UI library or substitute mod IDs."""
import re
import zipfile

import fml
import halo
from halo_production import cached_mod, digest

MODES = ("cached", "direct")
STAGE = f"{halo.PACKAGE}/BeaconStageKt.class"
TEXTURE = "assets/blue-archive-halo/textures/pure_white.png"
ENTRY_POINTS = {f"{halo.PACKAGE}/{c}.class" for c in ("HaloMod", "Client", "GuiEntry")}
REF = re.compile(re.escape(halo.PACKAGE.encode()) + rb"/[a-zA-Z0-9_$/]+")


def ticker(target):
    return "ModernClientKt" if target["family"] in halo.FML_MODERN else "FmlClientKt"


def libraries(cache, root):
    version = halo.properties(root / "gradle.properties")["kotlin_serialization_version"]
    return [cached_mod(cache, "org.jetbrains.kotlinx", f"kotlinx-serialization-{module}-jvm", version)
            for module in ("core", "json")]


def components(jar, target):
    """Start at the renderer registrations, client tick and mixins; keep referenced Halo classes only."""
    names = set(jar.namelist())
    pending = {STAGE, f"{halo.PACKAGE}/{ticker(target)}.class"}
    pending.update(n for n in names if n.startswith(halo.PACKAGE + "/mixin/") and n.endswith(".class"))
    payload = {}
    while pending:
        name = pending.pop()
        body = jar.read(name)
        if (name in ENTRY_POINTS or name.startswith(halo.PACKAGE + "/ui/") or b"kotlinmcui" in body):
            raise ValueError(f"UI or mod entry reached from standalone render code: {name}")
        payload[name] = body
        # JVM internal names in constant-pool strings (including method descriptors).
        for ref in REF.findall(body):
            entry = ref.decode("ascii") + ".class"
            if entry in names and entry not in payload:
                pending.add(entry)

    resources = {fml.MIXINS, fml.AT, TEXTURE}
    if fml.FORGE_PASS in names:
        resources.add(fml.FORGE_PASS)
    if fml.bundles_extras(target):
        # inspect_binary has already checked the exact nested MixinExtras dependency.
        resources.add("META-INF/jarjar/metadata.json")
        resources.update(n for n in names if n.endswith(".jar"))
    payload.update({n: jar.read(n) for n in resources})
    return dict(sorted(payload.items()))


def load(root, target):
    name = target["loader"] + "-" + target["minecraft"]
    path, version = halo.binary_path(root, name, target)
    sha = digest(path)
    halo.inspect_binary(root, path, version, target)
    with zipfile.ZipFile(path) as jar:
        payload = components(jar, target)
    if digest(path) != sha:
        raise ValueError("Local Halo binary changed during component selection")
    return payload, sha
