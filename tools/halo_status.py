"""Summarize matrix runs for the exact selected jars, without running Minecraft."""
import hashlib
import json
import re
import zipfile

import halo
import fml
import halo_report
from halo_report import esc


COLUMNS = {"bare": "Headless", "direct": "关闭缓存", "menu": "Headless + Mod Menu",
           "full": "游戏内配置页", "iris-off": "Iris / Oculus 关光影", "shader": "光影包"}


def binaries(root, targets, candidate=None, sha=None):
    if bool(candidate) != bool(sha):
        raise ValueError("--candidate and --sha are required together")
    if candidate:
        import release
        version = halo.properties(root / "gradle.properties")["mod_version"]
        release.verify(version, sha, candidate)
        receipt = json.loads((candidate / "release.json").read_text(encoding="utf8"))
        return {rec["target"]: {"jar": name, "sha256": rec["sha256"], "binary": "PASS"}
                for name, rec in receipt["files"].items()}

    selected = {}
    for name, target in targets.items():
        path, version = halo.binary_path(root, name, target)
        row = selected[name] = {"jar": path.name, "binary": "MISSING"}
        if path.is_file():
            try:
                halo.inspect_binary(root, path, version, target)
                row.update(binary="PASS", sha256=hashlib.sha256(path.read_bytes()).hexdigest())
            except (OSError, ValueError, TypeError, AttributeError, KeyError, zipfile.BadZipFile) as exc:
                row.update(binary="FAIL", error=str(exc))
    return selected


def images(work, case):
    return {key: halo_report.local_url(case[key], work)
            for key in ("player", "beacon", "backdrop") if case.get(key)}


def record_native(work, selected, results, root, index, case, *, matrix):
    data = case["data"]
    name, mode = data.get("target"), data.get("mode")
    stamp = root.name if matrix else case["name"]
    # Shared batches store the time at the root; standalone FML runs prefix the case name.
    target = re.escape(str(name))
    pattern = target + r"/[0-9]{2,}-" if matrix else r"\d{8}-\d{6}-\d{6}-" + target + "-"
    if (data.get("scope") != "fml" or not isinstance(name, str) or not isinstance(mode, str)
            or mode not in fml.MODES or data.get("runtime") != "isolated"
            or not re.fullmatch(pattern + re.escape(mode), case["name"])):
        return
    expected = selected.get(name)
    if (not expected or expected["binary"] != "PASS" or name.startswith("fabric-")
            or not name.endswith("-" + str(data.get("minecraft")))
            or data.get("jar") != expected["jar"] or data.get("sha256") != expected["sha256"]):
        return
    # Keep each backend/provider combination separate even when MC and Halo are identical.
    pack = str(data.get("shader") or "")
    mods = data.get("mods", [])
    if not isinstance(mods, list) or not all(isinstance(m, str) for m in mods):
        return
    report = root / "report.html"
    url = (halo_report.local_url(report, work) + f"#case-{index}" if report.is_file()
           else halo_report.local_url(root / case["name"] / "case.json", work))
    # Label only the installed Kotlin provider; the game already checked its runtime.
    provider = next((label for prefix, label in (("kotlinlangforge-", "KLF"),
                     ("kotlinforforge-", "KFF"), ("kff-", "KFF"))
                     if any(mod.lower().startswith(prefix) for mod in mods)), "")
    runtime = " · ".join(part for part in ("isolated", provider, mode if mode == "edit" else "") if part)
    key = mode, pack, tuple(sorted(mods))
    previous = results[name].get(key)
    time_width = len("YYYYMMDD-HHMMSS-ffffff")
    if previous and previous["batch"][:time_width] > stamp[:time_width]:
        return
    results[name][key] = dict(
        profile=fml.MODES[mode], pack=pack, result=case["status"], batch=stamp,
        runtime=runtime, url=url, folder=(root / case["name"]).relative_to(work).as_posix(), mods=mods,
        images=images(work, case), shader_sha256=data.get("shader_sha256"))


def latest(work, selected):
    # Batch timestamps, not mtimes: copying an old report must not make it current.
    results = {key: {} for key in selected}
    for batch in sorted((work / "matrix").glob("*")):
        if not re.fullmatch(r"\d{8}-\d{6}-\d{6}", batch.name) or not batch.is_dir():
            continue
        for index, case in enumerate(halo_report.collect(batch, matrix=True)):
            if case["data"].get("scope") == "fml":
                record_native(work, selected, results, batch, index, case, matrix=True)
                continue
            name = case["name"].split("/")[0]
            data, expected = case["data"], selected.get(name)
            if (not expected or expected["binary"] != "PASS" or name != "fabric-" + str(data.get("minecraft"))
                    or data.get("jar") != expected["jar"] or data.get("sha256") != expected["sha256"]):
                continue
            mode = str(data.get("profile"))
            if mode == "vanilla":
                mode = "bare"
            if mode not in COLUMNS:
                continue
            pack = str(data.get("shader") or "") if mode == "shader" else ""
            folder = batch / case["name"]
            status = case["status"]
            if status == "PASS":
                try:
                    installed = (folder / "mods" / expected["jar"]).read_bytes()
                    if (hashlib.sha256(installed).hexdigest() != expected["sha256"]
                            or not (folder / "run.log").stat().st_size or (mode == "shader" and not pack)):
                        status = "REVIEW"
                except OSError:
                    status = "REVIEW"
            # Retain failures and uncertainty; never fall back to an older green result.
            report = batch / "report.html"
            url = (halo_report.local_url(report, work) + f"#case-{index}" if report.is_file()
                   else halo_report.local_url(folder / "case.json", work))
            runtime = str(data.get("runtime") or "unknown")
            results[name][mode, pack, runtime] = dict(
                profile=mode, pack=pack, result=status, batch=batch.name, runtime=runtime,
                url=url, folder=case["name"], images=images(work, case), shader_sha256=data.get("shader_sha256"))
    native = work / "fml"
    if native.is_dir() and any(not n.startswith("fabric-") for n in selected):
        for index, case in enumerate(halo_report.collect(native)):
            record_native(work, selected, results, native, index, case, matrix=False)
    return {name: list(records.values()) for name, records in results.items()}


def summary(root, targets, candidate=None, sha=None, modrinth=None):
    selected = binaries(root, targets, candidate, sha)
    evidence = latest(root / "build/production-test", selected)
    public = None
    if modrinth:
        import halo_coverage
        public = halo_coverage.coverage(halo.properties(root / "gradle.properties"), *modrinth)
    rows = {}
    for name, binary in selected.items():
        t = targets[name]
        rows[name] = dict(**binary, cases=evidence[name], releaseReady=t["releaseReady"],
                          backend=t.get("backend"), family=t["family"])
        if public and t["family"] not in halo.FML:
            rows[name]["missing"] = [role for role, artifact in public.items()
                                     if t["minecraft"] not in artifact["minecraft"]]
    return dict(source="candidate" if candidate else "local", commit=sha, targets=rows, modrinth=public)


def comparison(data):
    """Group the already-selected records. Never substitute an older successful screenshot."""
    groups, packs = {}, set()
    for target, row in data["targets"].items():
        for case in row["cases"]:
            mode = case["profile"]
            if mode not in ("bare", "direct", "iris-off", "shader"):
                continue
            key = mode, case["pack"]
            if mode == "shader":
                packs.add(key)
            group = groups.setdefault((target, case["runtime"]), {})
            group.setdefault(key, []).append(case)
    if not groups:
        return ""

    columns = [(mode, "") for mode in ("bare", "direct", "iris-off")] + sorted(packs)
    titles = "".join(f"<th>{esc(pack or COLUMNS[mode])}</th>" for mode, pack in columns)

    def tile(case):
        pictures = []
        for view, label in (("player", "第三人称"), ("beacon", "信标"), ("backdrop", "灰墙对照")):
            path = case.get("images", {}).get(view)
            if path:
                pictures.append(f'<a class="{view}" href="{esc(path)}"><img loading="lazy" '
                                f'src="{esc(path)}" alt="{label}"></a>')
            else:
                pictures.append(f'<span class="{view}">无{label}图</span>')
        text = esc(case["result"])
        digest = esc(str(case.get("shader_sha256") or "")[:12])
        return (f'<div>{"".join(pictures)}<a class="{text}" href="{esc(case["url"])}">{text} · '
                f'{esc(case["batch"][:15])}</a> <code>{digest}</code></div>')

    rows = []
    for (target, runtime), group in groups.items():
        clean = all(c["result"] == "PASS" for cases in group.values() for c in cases)
        cells = "".join("<td>" + ("".join(map(tile, group.get(key, []))) or "—") + "</td>" for key in columns)
        state = "clean" if clean else "attention"
        rows.append(f'<tr class="{state}"><th>{esc(target)}<br>'
                    f'<small>{esc(runtime)}</small></th>{cells}</tr>')
    return f"""<details class="compare"><summary>渲染对照 · 按版本、环境和光影包并排看原图</summary>
<p>只显示与当前 jar 匹配的最新记录。点图看原图，点状态看证据。— 表示没有该项记录，不算通过。
光影截图旁列出包的 SHA-256 前 12 位。灰墙仅用来排查背景干扰，不改变天空场景的判定。</p>
<input type="radio" name="view" id="player" checked><label for="player">第三人称</label>
<input type="radio" name="view" id="beacon"><label for="beacon">信标</label>
<input type="radio" name="view" id="backdrop"><label for="backdrop">灰墙对照</label>
<input type="checkbox" id="issues"><label for="issues">只看有未通过记录的行</label>
<div class="compare-grid"><table><thead><tr><th>目标 / 环境</th>{titles}</tr></thead>
<tbody>{"".join(rows)}</tbody></table></div></details>"""


def render(data):
    headers = "".join(f"<th>{label}</th>" for label in COLUMNS.values())
    note = ""
    if data.get("modrinth"):
        headers += "<th>Modrinth 覆盖</th>"
        refs = []
        for role, artifact in data["modrinth"].items():
            slug = "kotlinmcui" if role == "core" else "kotlinmcui-backend"
            url = f'https://modrinth.com/mod/{slug}/version/{esc(artifact["id"])}'
            refs.append(f'<a href="{url}">{esc(role)}</a>')
        note = "<p>按文件哈希查询 " + " / ".join(refs) + " 的 Fabric 版本标注，不代表实测、发布授权或 CurseForge 支持。</p>"
    rows = []
    for name, row in data["targets"].items():
        cells = []
        for mode in COLUMNS:
            links = []
            for c in row["cases"]:
                if c["profile"] != mode:
                    continue
                tip = " · ".join([c["batch"], *c.get("mods", [])])
                label = (c["pack"] + " · " if c["pack"] else "") + c["runtime"] + " · " + c["result"]
                links.append(f'<a class="{esc(c["result"])}" href="{esc(c["url"])}" title="{esc(tip)}">{esc(label)}</a>')
            unavailable = (mode == "menu" if row["family"] in halo.FML else
                           (mode == "full" and not row["backend"]) or
                           (mode == "direct" and row["family"] != "fabric-legacy"))
            cells.append("<td>" + ("<br>".join(links) or ("不适用" if unavailable else "—")) + "</td>")
        digest = row.get("sha256", "")
        if data.get("modrinth") and row["family"] in halo.FML:
            cells.append("<td>非 Fabric，未核验</td>")
        elif data.get("modrinth"):
            missing = row["missing"]
            cells.append("<td>" + ("缺 " + esc(", ".join(missing)) if missing else "齐全") + "</td>")
        gate = "可列候选" if row["releaseReady"] else "仅构建"
        rows.append(f'<tr><th>{esc(name)}</th><td title="{esc(row.get("error") or digest)}">'
                    f'{esc(row["binary"])}<br><code>{digest[:12]}</code></td>{"".join(cells)}<td>{gate}</td></tr>')
    source = "候选 " + data["commit"] if data["commit"] else "本地构建目录"
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>Halo · 版本验证</title><style>
body{{font:15px/1.6 system-ui,sans-serif;margin:2rem;color:#233543}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.65rem;border:1px solid #d2dce6}}
th{{background:#eef6fb;white-space:nowrap}}.PASS{{color:#076549}}.FAIL{{color:#a11822}}
.BLOCKED,.REVIEW{{color:#915407}}code{{font-size:12px}}
.compare{{margin:1rem 0}}.compare summary,.compare label{{cursor:pointer}}.compare label{{margin-right:1rem}}
.compare-grid{{overflow:auto;max-height:80vh;margin-top:.6rem}}.compare-grid td{{min-width:250px;vertical-align:top}}
.compare-grid th{{position:sticky;left:0}}.compare-grid thead th{{top:0;left:auto;z-index:1}}
.compare-grid thead th:first-child{{left:0;z-index:2}}.compare img{{width:100%;height:auto;display:block}}
.compare .beacon,.compare .backdrop,#beacon:checked~div .player,#backdrop:checked~div .player,
#issues:checked~div .clean{{display:none}}
#beacon:checked~div .beacon,#backdrop:checked~div .backdrop{{display:block}}
</style><h1>Halo · 版本验证</h1><p>{esc(source)}。按 jar 的 SHA-256 分别汇总各运行环境、测试模式和光影包名的最近一次检查，点击结果查看原报告。
— 表示缺少匹配证据。产物校验不判断源码是否已重新构建；发布资格仅来自审核配置，不表示已经发布。</p>{note}{comparison(data)}
<table><thead><tr><th>目标</th><th>产物校验</th>{headers}<th>发布资格</th></tr></thead>
<tbody>{"".join(rows)}</tbody></table></html>"""


def run(root, targets, args):
    data = summary(root, targets, args.candidate, args.sha, args.modrinth)
    work = root / "build/production-test"
    work.mkdir(parents=True, exist_ok=True)
    stem = "status-" + args.sha if args.sha else "status"
    if args.modrinth:
        stem += "-modrinth"
    (work / (stem + ".json")).write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8")
    path = work / (stem + ".html")
    path.write_text(render(data), encoding="utf8")
    for name, row in data["targets"].items():
        cases = ", ".join(f'{c["pack"] or c["profile"]}@{c["runtime"]}={c["result"]}' for c in row["cases"])
        public = ""
        if args.modrinth and row["family"] in halo.FML:
            public = "MR not checked (non-Fabric)"
        elif args.modrinth:
            public = "MR missing: " + ",".join(row["missing"]) if row["missing"] else "MR covered"
        print(name, row["binary"], "eligible" if row["releaseReady"] else "build-only", cases or "untested", public)
    print(path)
