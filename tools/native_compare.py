"""Offline comparison of native probes. Never combine these with installed-jar evidence."""
from collections import Counter
import json
import re
import zipfile

import fml_render
import fml_smoke as smoke
import halo
import halo_isolated
from halo_report import esc, local_url


MODES = {"dispatch": "原版场景 / 回调", "cached": "光环组件 / 信标缓存", "direct": "光环组件 / 直接绘制"}


def latest(root, names):
    """Select by batch time first, then recheck. A stale or failed result cannot reveal older green."""
    rows = {name: {} for name in names}
    warnings = []
    for path in sorted((root / "batches").glob("*/summary.json")):
        stamp = path.parent.name
        if not re.fullmatch(r"\d{8}-\d{6}-\d{6}", stamp):
            continue
        try:
            data = json.loads(path.read_bytes(), object_pairs_hook=halo.unique)
            if not isinstance(data, dict) or data.get("scope") != "preflight":
                continue
            batch = data.get("results")
            if not isinstance(batch, list) or not all(isinstance(r, dict) for r in batch):
                raise ValueError("invalid batch")
        except (OSError, ValueError):
            warnings.append(stamp)
            continue
        for row in batch:
            name, mode = row.get("target"), row.get("render")
            if not isinstance(name, str) or name not in rows:
                continue
            if mode is None and row.get("dispatch") is True:
                mode = "dispatch"
            elif mode not in fml_render.MODES:
                continue  # Vanilla-only runs do not exercise any Halo code.
            rows[name][mode] = (stamp, row)
    return rows, warnings


def recheck(folder, target, mode, row):
    java = halo_isolated.game_java(target["minecraft"])
    dispatch = mode == "dispatch"
    if (row.get("dispatch") is not dispatch or row.get("java") != java
            or row.get("profile") != smoke.profile_id(target)):
        raise ValueError("预检类型、启动配置或 Java 版本不匹配")
    if dispatch:
        payload = smoke.pass_payload(target)
    else:
        payload, sha = fml_render.load(smoke.ROOT, target)
        if row.get("source_sha256") != sha:
            raise ValueError("渲染组件来源与当前本地 jar 不同")
        config = json.loads((folder / "config" / smoke.CONFIG).read_bytes())
        if config["special"]["clientCache"] is not (mode == "cached"):
            raise ValueError("信标缓存开关不匹配")
    isolated = json.loads((folder / "isolated.json").read_bytes())
    if isolated["mods"] != {"halo-probe.jar": smoke.digest(folder / "mods/halo-probe.jar")}:
        raise ValueError("隔离环境的探针摘要不匹配")
    smoke.verify_preflight(folder, 0, java, payload, after_title=smoke.defer_world(target),
                           render=None if dispatch else mode)
    for shot in ("player", "beacon"):
        data = (folder / "screenshots" / (shot + ".png")).read_bytes()
        if not (data.startswith(b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR")
                and data.endswith(b"\0\0\0\0IEND\xaeB\x60\x82")):
            raise ValueError(f"缺失或不完整的截图：{shot}")


def summarize(root, targets):
    native = {k: t for k, t in targets.items() if smoke.preflight_supported(t)}
    batches, warnings = latest(root, native)
    rows = {}
    for name, target in native.items():
        cells = rows[name] = {}
        for mode in MODES:
            cell = cells[mode] = {"result": "MISSING"}
            if mode not in batches[name]:
                continue
            stamp, row = batches[name][mode]
            folder = root / "batches" / stamp / name
            cell.update(batch=stamp, result=row.get("result"), error=row.get("error"))
            if row.get("source_sha256"):
                cell["source_sha256"] = row["source_sha256"]
            for link, path in (("log", folder / "run.log"), ("report", folder.parent / "report.html")):
                if path.is_file():
                    cell[link] = local_url(path, root)
            if cell["result"] in ("PENDING", "RUNNING", "FAIL"):
                continue
            try:
                if cell["result"] != "PASS" or (warnings and warnings[-1] > stamp):
                    raise ValueError("预检结果不明确或更新的批次无法读取")
                recheck(folder, target, mode, row)
            except (OSError, KeyError, ValueError, TypeError, zipfile.BadZipFile) as exc:
                cell.update(result="REVIEW", error=str(exc))
            else:
                for shot in ("player", "beacon"):
                    cell[shot] = local_url(folder / "screenshots" / (shot + ".png"), root)
    return {"scope": "preflight-comparison", "targets": rows, "unreadable": warnings}


def render(data):
    rows = data["targets"]
    totals = Counter(cell["result"] for cells in rows.values() for cell in cells.values())
    counts = " · ".join(f"{esc(k)} {v}" for k, v in sorted(totals.items()))
    warning = ""
    if data["unreadable"]:
        warning = "<p>无法读取批次：" + esc(", ".join(data["unreadable"])) + "</p>"

    def tile(cell):
        result = cell["result"]
        parts = [f'<b class="{esc(result)}">{esc(result)}</b>']
        for key, label in (("report", "批次"), ("log", "日志")):
            if key in cell:
                parts.append(f'<a href="{esc(cell[key])}">{label}</a>')
        if cell.get("error"):
            parts.append(f'<div>{esc(cell["error"])}</div>')
        for key, label in (("player", "第三人称"), ("beacon", "信标")):
            if key in cell:
                url = esc(cell[key])
                parts.append(f'<a class="{key}" href="{url}"><img loading="lazy" src="{url}" alt="{label}"></a>')
        return '<td title="' + esc(cell.get("batch", "")) + '">' + " ".join(parts) + "</td>"

    body = []
    for name, cells in rows.items():
        state = "ok" if all(c["result"] == "PASS" for c in cells.values()) else "issue"
        links = "".join(tile(cells[m]) for m in MODES)
        body.append(f'<tr class="{state}"><th>{esc(name)}</th>{links}</tr>')
    titles = "".join(f"<th>{label}</th>" for label in MODES.values())
    return f"""<!doctype html><html lang="zh-CN"><meta charset="utf-8">
<title>Halo · 原生预检对照</title><style>
body{{font:15px/1.6 system-ui,sans-serif;margin:2rem;color:#233543}}
table{{border-collapse:collapse;width:100%}}td,th{{padding:.6rem;border:1px solid #d2dce6}}
th{{background:#eef6fb;position:sticky;left:0;white-space:nowrap}}
thead th{{top:0;left:auto;z-index:1}}td{{width:30%;min-width:210px;vertical-align:top;overflow-wrap:anywhere}}
img{{display:block;width:100%;margin-top:.5rem}}label{{cursor:pointer;margin-right:1rem}}
b{{color:#915407}}.PASS{{color:#076549}}.FAIL{{color:#a11822}}
.beacon,#beacon:checked~table .player,#issues:checked~table .ok{{display:none}}
#beacon:checked~table .beacon{{display:block}}
</style><h1>Halo · 原生预检对照</h1>
<p>未安装完整 Halo 和 KotlinMCUI。仅作跨版本排查，不代表实装、光影、配置页或发布验收。</p>
<p>每列取最近一次批次。回调列核对实际使用的代码；两个组件列另核对本地 jar 的 SHA-256 和缓存开关。
REVIEW 表示证据缺失、已过期或不匹配。点击截图查看原图。</p>
<p>{len(rows)} 个目标 · {counts}</p>{warning}
<input type="radio" name="view" id="player" checked><label for="player">第三人称</label>
<input type="radio" name="view" id="beacon"><label for="beacon">信标</label>
<input type="checkbox" id="issues"><label for="issues">只看未全部通过</label>
<table><thead><tr><th>目标</th>{titles}</tr></thead><tbody>{"".join(body)}</tbody></table></html>"""


def run(targets):
    root = smoke.WORK / "preflight"
    data = summarize(root, targets)
    root.mkdir(exist_ok=True, parents=True)
    (root / "compare.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")
    path = root / "compare.html"
    path.write_text(render(data), encoding="utf8")
    for name, cells in data["targets"].items():
        print(name, *(f"{key}={v['result']}" for key, v in cells.items()))
    print(path)
